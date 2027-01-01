# Changelog

## 0.1.6 (2027-01-01)

### Added

- `hooks/secret-guard.sh` stops a `git commit` that would take in a key or token: in what is staged, in what a `git add` in the same command adds, with `-a`, or in a file the commit names, also when `git init` runs in the same command. Placeholders such as `password = "${DB_PASSWORD}"` pass. It names the file and never the value. The same hook ships in the `dev-rules` plugin of `claude-skills`. `scripts/test_hooks.py` has 40 cases for it.

### Fixed

- A line break in the description, source or reason of a fact could end the page's header early. What followed was read as its own keys, so a private page could come out of `brain export` as a public one. `brain` now writes each of these on one line.
- `remember`, `correct` and `forget` refuse a token, key or JWT in the source and the reason too, not only in the description and the text.
- `hooks/block-dangerous.sh` did not see a quoted branch name: `git push --force origin "main"` went through. It now reads a command's words with their quotes, and looks inside `bash -c '...'` as well.
- `hooks/block-dangerous.sh` no longer stops a search for the text `--no-verify`, such as `git log -S "--no-verify"`. It looks for the flag only in the git commands that take it.
- No hook looked at Claude Code's PowerShell tool, which Claude can use in place of Bash on Windows. `block-dangerous.sh` now runs for it and knows PowerShell's own words, such as `Remove-Item -Recurse` on a drive root and `Get-Content .env`.

## 0.1.5 (2026-12-29)

### Fixed

- On Windows, `hooks/block-dangerous.sh` checked only the last line of a command that spans several lines. jq ends each line with CR LF there, so `git push --force origin main` followed by any other line went through, and so did `--no-verify`, deleting main on the remote and `cat .env`. The hook now drops the CR first. `scripts/test_hooks.py` has cases for it that also fail on Linux without the fix.
- A command continued on the next line with a backslash went through on every system: `git push --force origin \` and then `main`. The hook now joins such lines before it reads them.

## 0.1.4 (2026-11-02)

### Fixed

- `brain --version` and the MCP server's `serverInfo.version` report the plugin version. `VERSION` in `bin/brain.py` had stayed at 0.1.0 through the 0.1.1 to 0.1.3 bumps.

## 0.1.3 (2026-10-23)

### Changed

- Redrew the architecture diagram with orrery 0.12.0, which draws icons at 64 px instead of 48 px. The spec is unchanged; the fact lifecycle diagram has no icons and renders the same.

## 0.1.2 (2026-10-21)

### Added

- An architecture diagram at the top of the README: Claude Code, Codex and Kiro share one brain through `brain mcp` over stdio, the Claude Code plugin's hooks, skills and subagents, and the path a public lesson takes into `brain/learnings/` and back out with `install.sh --seed`.
- A state diagram of a fact page (active, corrected, withdrawn, never deleted) in the brain section of the README.
- Both are orrery specs in `docs/diagrams/` (`architecture.yaml`, `fact-lifecycle.yaml`), rendered to light and dark SVGs. Their `evidence:` entries point at the file and line each part comes from, so `orrery verify` can check them.

## 0.1.1 (2026-10-18)

### Fixed

- `hooks/block-dangerous.sh` let a force-push to main through when the flag came after the branch (`git push origin main --force`), and missed `--force-with-lease`, `+main` and `HEAD:main` refspecs. The hook now splits the command into words, so flag order and refspec form no longer matter. It also blocks deleting main on the remote and a force-push that names no branch.
- The same hook no longer blocks a commit whose message only mentions `--no-verify`; quoted text is ignored when checking flags.

### Added

- `hooks/block-dangerous.sh` blocks `git commit -n`, `rm` on a drive root or the home directory however it is spelled, and reading secret files (`.env`, SSH keys, `.netrc`, cloud credentials) through the shell. `.env.example` and public keys stay readable.
- `scripts/test_hooks.py` covers 46 shell commands, blocked and allowed.

## 0.1.0 (2026-10-07)

- First release: brain, learnings, playbooks, 15 skills, 7 subagents, hooks and rules.
