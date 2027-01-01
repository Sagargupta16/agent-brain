# CLAUDE.md - agent-brain

> Stacks on the workspace root `CLAUDE.md`, which loads by itself. Only what the code does not show.

Public, sanitized export of the personal agent harness (skills, subagents, hooks, rules) plus a shared Markdown brain (`bin/brain.py`) that Claude Code, Codex and Kiro read over CLI or stdio MCP. Installed from GitHub or as a Claude Code plugin.

## Run and check

```
python bin/brain.py --dir /tmp/b recall <words>
python scripts/check.py
python scripts/test_hooks.py      # needs bash, git and jq
./install.sh --host all --seed --dry-run
```

`python scripts/check.py` must report 0 problems before any commit. Run it with `AGENT_BRAIN_LEAKWORDS` pointing at a local, never-committed word list of private names.

## Rules here

- Everything here is public. The source of truth for skills, rules and hooks is `~/.claude/`; this repo holds sanitized copies. Port changes by hand and re-sanitize: no personal names, home paths, private project names, employer details, account IDs or PR numbers from private history.
- `hooks/secret-guard.sh` and `hooks/lib/git-commands.sh` are copies from `plugins/dev-rules/hooks/` in `claude-skills`: change them there first, then copy.
- Python 3.10+ standard library and POSIX shell only; no dependencies.
- Learnings in `brain/learnings/` are one lesson per file, the failure paired with the fix, `visibility: public`. `brain lint` must pass.
- The installer never overwrites files it did not write without `--force`, and never edits a harness JSON config itself: it prints the MCP line (`--register-mcp` runs the hosts' own `mcp add`).

## Gotchas

- `docs/readme/*.svg` are drawn by `python scripts/build_pictures.py` from the repo's files; never edit them by hand. Run it again after a change to the skills, subagents, hooks or `bin/brain.py`.
- `AGENTS.md` is not a copy of this file. `install.sh` writes it into users' Codex and Kiro config as the rules digest.
- A release bumps the version in `bin/brain.py`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and `CHANGELOG.md`; nothing checks that they agree.
