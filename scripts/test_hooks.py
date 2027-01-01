"""Pipe synthetic hook payloads through each hook script and check the exit codes. Needs bash, git and jq."""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HOOKS = pathlib.Path(__file__).resolve().parent.parent / "hooks"
# On Windows prefer Git Bash; System32 bash is WSL and cannot see this checkout.
GIT_BASH = (
    pathlib.Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    / "Git"
    / "bin"
    / "bash.exe"
)
BASH = os.environ.get("HOOK_BASH") or (str(GIT_BASH) if GIT_BASH.exists() else "bash")
ENV = {
    **os.environ,
    "PATH": os.pathsep.join(
        [str(pathlib.Path.home() / "bin"), os.environ.get("PATH", "")]
    ),
}
DASH = chr(0x2014)
NO_VERIFY = "--no" + "-verify"

# block-dangerous.sh: (command, expected exit code). 2 = blocked, 0 = allowed.
BASH_CASES = [
    # Force-push to main or master, in every flag position and refspec form.
    ("git push --force origin main", 2),
    ("git push origin main --force", 2),
    ("git push -f origin master", 2),
    ("git push origin master -f", 2),
    ("git push --force-with-lease origin main", 2),
    ("git push origin main --force-with-lease", 2),
    ("git push --force-if-includes origin main", 2),
    ("git push origin +main", 2),
    ("git push origin +HEAD:main", 2),
    ("git push --force origin HEAD:refs/heads/main", 2),
    ("git push --mirror origin main", 2),
    ("git -C repo push --force origin main", 2),
    ("cd repo && git push origin main --force", 2),
    ("git push --force", 2),
    ("git push -f origin", 2),
    # Deleting main on the remote.
    ("git push origin --delete main", 2),
    ("git push origin :main", 2),
    # Quotes, a shell inside the shell, and git by its full path.
    ('git push --force origin "main"', 2),
    ("git push origin +'main'", 2),
    ("bash -c 'git push --force origin main'", 2),
    ("/usr/bin/git push --force origin main", 2),
    # Pushes that are fine.
    ("git push origin main", 0),
    ("git push origin feat/hooks", 0),
    ("git push --force-with-lease origin feat/hooks", 0),
    ("git push origin +feat/hooks", 0),
    ('git commit -m "never git push origin main --force"', 0),
    # Hook bypass.
    (f"git commit {NO_VERIFY} -m x", 2),
    (f"git push {NO_VERIFY} origin feat/hooks", 2),
    ("git commit -n -m x", 2),
    ("git commit -am x", 0),
    (f'git commit -m "explain why {NO_VERIFY} is banned"', 0),
    (f"git merge {NO_VERIFY} feat/hooks", 2),
    (f'git grep -n -e "{NO_VERIFY}"', 0),
    (f'git log -S "{NO_VERIFY}"', 0),
    # A $ at the end of a string or a word stands for itself.
    ('git log | grep -v "^$"; git push --force origin main', 2),
    ("echo $; git push --force origin main", 2),
    # rm on a drive root or the home directory.
    ("rm -rf /", 2),
    ("rm -rf /*", 2),
    ("rm -rf ~", 2),
    ("rm -r ~/projects", 2),
    ('rm -rf "$HOME"', 2),
    (f'rm -rf "{pathlib.Path.home().as_posix()}"', 2),
    ("rm -rf build", 0),
    ("rm ~/notes.txt", 0),
    # Secret files read through Bash.
    ("cat .env", 2),
    ("cat ~/.ssh/id_ed25519", 2),
    ("cp .env backup.txt", 2),
    ("cat .env.example", 0),
    ('grep -rn ".env" src', 0),
    ("cat ~/.ssh/id_ed25519.pub", 0),
    # jq on Windows writes CR LF, so every line of a longer command ends in CR.
    ("git push --force origin main\r\necho done", 2),
    (f"git commit -m x {NO_VERIFY}\r\necho done", 2),
    ("git push origin --delete main\r\necho done", 2),
    ("cat .env\r\necho done", 2),
    ("git status\r\ngit push origin feat/hooks", 0),
    # A backslash at the end of a line continues the command.
    ("git push --force origin \\\nmain", 2),
    ("git commit \\\n  " + NO_VERIFY + " -m x", 2),
    ("cat \\\n  .env", 2),
    ("git status \\\n  --short", 0),
    # Warned, not blocked.
    ("git reset --hard", 0),
    # Dashes in outbound text.
    (f'git commit -m "a {DASH} b"', 2),
    (f'gh pr create --title "a {DASH} b"', 2),
    (f"echo 'a {DASH} b'", 0),
    ("git status", 0),
]

# The same rules in the words of PowerShell.
POWERSHELL_CASES = [
    ("git push --force origin 'main'", 2),
    ("git push `\n  --force origin main", 2),
    ("if ($?) { git push --force origin main }", 2),
    ('& "C:\\Program Files\\Git\\cmd\\git.exe" push -f origin main', 2),
    (f"git commit {NO_VERIFY} -m 'it''s x'", 2),
    (f"git commit -m @'\nwhy {NO_VERIFY} is banned\n'@", 0),
    ("$out = git push --force origin main 2>&1", 2),
    ("$null = & git push --force origin main", 2),
    ("$out = git push --force origin feat/hooks", 0),
    ("git push --force-with-lease origin 'feat/hooks'", 0),
    ("Remove-Item -Recurse -Force C:\\", 2),
    ("Remove-Item -Recurse -Force ~", 2),
    ("rm -r -fo $HOME", 2),
    ("ri $env:USERPROFILE -Recurse", 2),
    ("Remove-Item -Recurse -Force .\\build", 0),
    ("Remove-Item ~\\notes.txt -Force", 0),
    ("Get-Content .env", 2),
    ("$key = get-content -Path .\\app\\.env -Raw", 2),
    ("type ~\\.ssh\\id_ed25519", 2),
    ("Select-String -Path .env -Pattern KEY", 2),
    ("Copy-Item .env backup.txt", 2),
    ("Get-Content .env.example", 0),
    ("Select-String '.env' README.md", 0),
    (f"git commit -m 'a {DASH} b'", 2),
    ("git status", 0),
]

CASES = [
    ("block-dangerous.sh", {"tool_name": tool, "tool_input": {"command": cmd}}, want)
    for tool, cases in (("Bash", BASH_CASES), ("PowerShell", POWERSHELL_CASES))
    for cmd, want in cases
] + [
    ("check-dashes.sh", {"tool_input": {"content": f"a {DASH} b"}}, 2),
    (
        "check-dashes.sh",
        {"tool_input": {"old_string": f"x {DASH}", "new_string": f"y {DASH}"}},
        0,
    ),
    ("check-dashes.sh", {"tool_input": {"content": "a -- b"}}, 0),
    ("precompact-save-reminder.sh", {"trigger": "auto"}, 0),
]

# secret-guard.sh: (tool, command, file the reason names or None when the commit may pass).
# They run in a repo where nothing is staged: leak.py, "my keys.txt" and sub/deep.py are new,
# tracked.txt is changed, clean.txt is new and harmless, ignored.txt is ignored. All but
# clean.txt hold a key.
COMMIT_CASES = [
    # `git add` in the same command.
    ("Bash", "git add leak.py; git commit -m x", "leak.py"),
    ("Bash", "git add leak.py\ngit commit -m x", "leak.py"),
    ("Bash", "git add leak.py && git commit -m x", "leak.py"),
    ("Bash", "git add . && git commit -m x", "leak.py"),
    ("Bash", "git add -A; git commit -m x", "sub/deep.py"),
    ("Bash", 'git add "my keys.txt"; git commit -m x', "my keys.txt"),
    ("Bash", "cd sub && git add deep.py && git commit -m x", "sub/deep.py"),
    ("Bash", "git add -f ignored.txt; git commit -m x", "ignored.txt"),
    ("Bash", 'for f in *.py; do git add "$f"; done; git commit -m x', "leak.py"),
    ("Bash", 'git diff --name-only | grep -E "\\.py$"; git add leak.py; git commit -m x', "leak.py"),
    # Files that the commit stages by itself.
    ("Bash", "git commit -a -m x", "tracked.txt"),
    ("Bash", "git commit -S -am x", "tracked.txt"),
    ("Bash", "git commit tracked.txt -m x", "tracked.txt"),
    ("Bash", "git commit -m x -- tracked.txt", "tracked.txt"),
    # Another repo, in a folder with a space.
    ("Bash", 'git -C "../two words" commit -m x', "leak.py"),
    ("Bash", 'R="../two words"; cd "$R"; git commit -m x', "leak.py"),
    # PowerShell.
    ("PowerShell", "git add leak.py; git commit -m x", "leak.py"),
    ("PowerShell", "git add '.\\my keys.txt'; git commit -m 'it''s; x'", "my keys.txt"),
    ("PowerShell", "git add clean.txt, leak.py; if ($?) { git commit -m x }", "leak.py"),
    ("PowerShell", "git add `\n  leak.py\n& git commit -m @'\nx\n'@", "leak.py"),
    ("PowerShell", '$r = "..\\two words"; git -C $r commit -m x', "leak.py"),
    ("PowerShell", "git commit -am x", "tracked.txt"),
    ("PowerShell", "$out = git commit -am x", "tracked.txt"),
    ("PowerShell", "$files = @('leak.py'); git add $files; git commit -m x", "leak.py"),
    # The key is not part of this commit.
    ("Bash", "git add clean.txt; git commit -m x", None),
    ("Bash", 'git add clean.txt; git commit -m "git add . -a"', None),
    (
        "Bash",
        "git add clean.txt; git commit -m \"$(cat <<'EOF'\nsay \"git add .\"; it's\ngit commit -am x\nEOF\n)\"",
        None,
    ),
    ("Bash", "git commit -m x; git add leak.py", None),
    ("Bash", "git add leak.py; git status", None),
    ("Bash", 'grep -rn "git commit -am" .', None),
    ("PowerShell", "git add .\\clean.txt; git commit -m 'git add .'", None),
]
# In a folder with a leak.py that is no repo yet, and files of placeholders and of a real key among them.
NEW_REPO_CASES = [
    ("Bash", 'git init; git add .; git commit -m "init"', "leak.py"),
    ("PowerShell", 'git init; git add .; git commit -m "init"', "leak.py"),
    ("Bash", "git init; git add examples.env; git commit -m init", None),
    ("Bash", "git init; git add mixed.env; git commit -m init", "mixed.env"),
]
# The same repo once leak.py and a file with a hostile name are staged.
EVIL = "$(touch pwned); touch pwned `touch pwned` .py"
STAGED_CASES = [
    ("Bash", "git commit -m x", "leak.py"),
    ("Bash", "git commit -m x", EVIL),
    ("PowerShell", "git commit -m x", "leak.py"),
    ("Bash", f"git add '{EVIL}'; git commit -m x", EVIL),
    ("Bash", "git commit clean.txt -m x", None),
]


def git(repo: pathlib.Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def scratch_repo(repo: pathlib.Path, key: str) -> pathlib.Path:
    (repo / "sub").mkdir(parents=True)
    git(repo, "init", "-b", "main")
    for name, value in (
        ("user.name", "hook tests"),
        ("user.email", "hooks@example.invalid"),
        ("commit.gpgsign", "false"),
        ("core.hooksPath", "/dev/null"),
        ("core.autocrlf", "false"),
    ):
        git(repo, "config", name, value)
    (repo / "tracked.txt").write_text("tracked\n", encoding="utf-8")
    git(repo, "add", "tracked.txt")
    git(repo, "commit", "-m", "chore: initial commit")
    (repo / ".git/info/exclude").write_text("ignored.txt\n", encoding="utf-8")
    (repo / "clean.txt").write_text("clean\n", encoding="utf-8")
    for name in ("leak.py", "my keys.txt", "sub/deep.py", "ignored.txt", "tracked.txt"):
        (repo / name).write_text(f'KEY = "{key}"\n', encoding="utf-8")
    return repo


def run(script: str, payload: dict, want: int, cwd: pathlib.Path, needle: str = "", never: str = DASH) -> bool:
    r = subprocess.run(
        [BASH, (HOOKS / script).as_posix()],
        cwd=cwd,
        env=ENV,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    ok = r.returncode == want and needle in r.stderr and never not in r.stderr
    said = " ".join((r.stderr or r.stdout).split())
    print(f"{'ok  ' if ok else 'FAIL'} {script} rc={r.returncode} want={want} {said[:120]}")
    return ok


for tool in ("jq", "git"):
    if not shutil.which(tool, path=ENV["PATH"]):
        sys.exit(f"{tool} not found; the hooks need it")
results = [run(script, payload, want, HOOKS) for script, payload, want in CASES]

with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    key = "sk" + "-ant-api03-" + "d" * 32  # split, so that no file here holds a key
    repo = scratch_repo(pathlib.Path(tmp) / "repo", key)
    git(scratch_repo(pathlib.Path(tmp) / "two words", key), "add", "leak.py")

    def commit(tool: str, command: str, names: str | None, cwd: pathlib.Path = repo) -> bool:
        payload = {
            "hook_event_name": "PreToolUse",
            "tool_name": tool,
            "tool_input": {"command": command},
        }
        # The reason names the file and never the key.
        return run("secret-guard.sh", payload, 2 if names else 0, cwd, names or "", key)

    results += [commit(*case) for case in COMMIT_CASES]
    plain = pathlib.Path(tmp) / "plain"
    plain.mkdir()
    aws = "AK" + "IA"  # split, like the words below
    examples = "\n".join(
        [
            "url=postgres" + "://postgres:postgres@localhost:5432/app",
            "url=postgres" + "://${USER}:${PASS}@host/db",
            "pass" + 'word = "${var.db_password}"',
            f"key={aws}IOSFODNN7EXAMPLE",
        ]
    )
    (plain / "leak.py").write_text(f'KEY = "{key}"\n', encoding="utf-8")
    (plain / "examples.env").write_text(f"{examples}\n", encoding="utf-8")
    (plain / "mixed.env").write_text(f"{examples} example {aws}{'7' * 16}\n", encoding="utf-8")
    results += [commit(*case, cwd=plain) for case in NEW_REPO_CASES]
    git(repo, "add", "clean.txt")
    git(repo, "commit", "-m", "chore: add clean.txt")
    (repo / EVIL).write_text(f'KEY = "{key}"\n', encoding="utf-8")
    git(repo, "add", "leak.py", EVIL)
    (repo / "clean.txt").write_text("changed\n", encoding="utf-8")
    results += [commit(*case) for case in STAGED_CASES]
    if (repo / "pwned").exists():
        print("FAIL secret-guard.sh ran a file name as a command")
        results.append(False)

print(f"{len(results)} cases, {results.count(False)} failed")
sys.exit(0 if all(results) else 1)
