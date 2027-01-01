# agent-brain

My agent setup, packaged so you can use it: 15 skills, 7 subagents, safety hooks and always-on rules. With it comes a **brain**: a folder of Markdown files where Claude Code, Codex and Kiro keep what they learn, so that one agent finds what another one saved.

<p>
<picture>
  <source media="(max-width: 1011px) and (prefers-color-scheme: dark)" srcset="docs/readme/install-dark-phone.svg">
  <source media="(max-width: 1011px)" srcset="docs/readme/install-light-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/install-dark.svg">
  <img src="docs/readme/install-light.svg" width="880" alt="In a terminal, claude plugin install agent-brain --marketplace Sagargupta16/agent-brain adds 15 skills, 7 subagents and 4 hooks, such as save-session, code-reviewer and block-dangerous, and the brain command. Later someone asks Claude Code: force-push my fix to main. The block-dangerous hook runs before git push --force origin main and answers: blocked: force-push to main/master. Push to a feature branch or get explicit permission.">
</picture>
</p>

```bash
claude plugin install agent-brain --marketplace Sagargupta16/agent-brain
```

Every Claude Code session you start from then on has it: a skill loads when your request fits it, and the hooks look at each Bash or PowerShell command before it runs. Codex and Kiro have [their own steps](#install).

**[How it works](#how-it-works) | [What's inside](#whats-inside) | [Install for your agent](#install) | [The brain](#the-brain) | [Where things are kept](#where-things-are-kept) | [Remove it](#remove-it)**

It encodes one opinionated workflow (DevOps and full-stack work across 60+ repos on GitHub, mostly on Windows with Git Bash). Take the parts that fit, skip the rest.

## How it works

<p>
<picture>
  <source media="(max-width: 1011px) and (prefers-color-scheme: dark)" srcset="docs/readme/how-it-works-dark-phone.svg">
  <source media="(max-width: 1011px)" srcset="docs/readme/how-it-works-light-phone.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/readme/how-it-works-dark.svg">
  <img src="docs/readme/how-it-works-light.svg" width="880" alt="Three steps. 1, one agent learns it: Claude Code is told, that fixed npm ci, remember this, and runs brain remember npm-matches-node with a description, a source and the fact. 2, one plain file per fact: in ~/.agent-brain the page npm-matches-node.md now holds the description, the source, status active, visibility private and the fact, and INDEX.md has one line that points at it. 3, another agent finds it: days later Codex is asked, npm ci fails on the lockfile, what fixed it? It calls recall over MCP and answers: Node 22 ships npm 10; write the lockfile with npx -y npm@10. Source: lockfile failed npm ci on 2026-10-06.">
</picture>
</p>

1. **Remember.** You say "remember this", and the agent saves one fact as one Markdown file, together with where it came from. The fact in the picture is an example.
2. **Keep.** The file sits in `~/.agent-brain` on your machine, private unless you mark it public. `INDEX.md` lists every active fact in one line.
3. **Recall.** A later session, in the same agent or another one, searches that folder and answers with the fact and its source.
4. **Correct.** A wrong fact is replaced and a stale one withdrawn. Neither is found again, and both stay on disk as history.

<details>
<summary><b>The whole setup in one diagram</b></summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/architecture-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/diagrams/architecture-light.svg">
  <img width="880" src="docs/diagrams/architecture-light.svg" alt="agent-brain architecture. On your machine, three agent hosts (Claude Code, Codex and Kiro) connect over stdio MCP to brain mcp, which serves recall, remember, correct and forget. brain mcp reads and writes the fact pages in ~/.agent-brain, one markdown file per fact with its source, and rebuilds INDEX.md, one line per active fact. Claude Code also loads the Claude Code plugin: safety hooks for shell commands, Write/Edit and PreCompact, 15 skills and 7 subagents. Codex and Kiro get the skills and the rules digest from the installer. Sharing is by hand: public pages are exported and sent as a pull request to the GitHub repo, where CI runs scripts/check.py and the pages merge into brain/learnings at 0 problems; install.sh --seed copies the 27 public lessons back into a brain.">
</picture>

The spec behind the picture is [`docs/diagrams/architecture.yaml`](docs/diagrams/architecture.yaml), rendered with [orrery](https://github.com/Sagargupta16/orrery).

</details>

## What's inside

| Part | What it is | Where |
| --- | --- | --- |
| Brain | One fact per markdown file, with its source. Keyword recall (BM25), an `INDEX.md`, and a stdio MCP server. Python standard library only | [`bin/brain.py`](bin/brain.py) |
| Skills | 15 ways of working, [listed below](#the-skills) | [`skills/`](skills/) |
| Subagents | code-reviewer, debugger, dependency-updater, git-assistant, pr-analyzer, refactorer, test-runner | [`agents/`](agents/) |
| Hooks | Four checks that run by themselves, [listed below](#the-hooks) | [`hooks/`](hooks/) |
| Learnings | 27 public lessons from real failures (lockfile drift, PR checks that stall, SonarCloud gates, Windows shell traps), each failure paired with the fix that worked | [`brain/learnings/`](brain/learnings/README.md) |
| Playbooks | Debugging, review bar, git workflow, refactor rules, session patterns, stack decisions | [`brain/playbooks/`](brain/playbooks/README.md) |
| Rules | Always-on rules (git safety, secrets, proof before "done", delivery order), plus Python, JS and IaC rules and an example prompt vocabulary | [`rules/`](rules/) |
| Digest | The rules in about 2 KB, for any agent that reads `AGENTS.md` | [`AGENTS.md`](AGENTS.md) |

### The skills

A skill loads when your words fit it. The last column is one example of many.

| Skill | What it does | You say |
| --- | --- | --- |
| [`save-session`](skills/save-session/SKILL.md) | Saves what this session taught (decisions, corrections, gotchas) before you compact or clear it | "save all learning" |
| [`memory-router`](skills/memory-router/SKILL.md) | Decides where one fact belongs (rules, brain, project memory, a status file, a doc) and in which format | "add this to memory" |
| [`ship`](skills/ship/SKILL.md) | Lands the work on one of your own repos: commit, push, one pull request, merge when every check is green | "ship it" |
| [`prod-check`](skills/prod-check/SKILL.md) | Checks a deployment from end to end, read-only: state, logs, live URL, health | "is it deployed in prod" |
| [`fix-all`](skills/fix-all/SKILL.md) | Lists and counts every open finding first, then fixes them and reports N of N | "fix a to z" |
| [`sonar-sweep`](skills/sonar-sweep/SKILL.md) | Does the same for SonarCloud findings, without changing behavior | "fix all sonarcloud findings" |
| [`gh-actions`](skills/gh-actions/SKILL.md) | Reads the log of a failed GitHub Actions run, fixes the cause and watches the re-run; also writes workflows | "why did this workflow fail, see and fix" |
| [`repo-audit`](skills/repo-audit/SKILL.md) | Goes through a whole repo and ends in a ranked report. Changes nothing until you say "fix" | "analyse this repo in detail" |
| [`harness-audit`](skills/harness-audit/SKILL.md) | Compares what your Claude Code setup has installed with what it uses. Read-only by default | "which skills we use" |
| [`parallel`](skills/parallel/SKILL.md) | Splits the work over several agents, each with its own files | "one agent for each page" |
| [`ideate`](skills/ideate/SKILL.md) | Ranked ideas for a repo or a new project, after a look at what exists. Builds nothing | "any more suggestions?" |
| [`docs-fresh`](skills/docs-fresh/SKILL.md) | Checks what the docs of a repo claim against its code, then fixes the docs | "update all docs md files as well" |
| [`aws-ops`](skills/aws-ops/SKILL.md) | AWS help that reads first: access keys, S3 bills, least-privilege IAM, Bedrock models and quotas | "from where to delete access keys?" |
| [`db-ops`](skills/db-ops/SKILL.md) | Looks at schema and data read-only; writes migrations when asked and tests them on a copy | "give me the complete schema list" |
| [`oss`](skills/oss/SKILL.md) | Your work on other people's repos: PR status, what is worth contributing, preparing a PR | "status of my open source" |

In Claude Code you can also call one by name: `/agent-brain:ship`.

### The hooks

| Hook | Runs | What it does |
| --- | --- | --- |
| [`block-dangerous.sh`](hooks/block-dangerous.sh) | before every Bash or PowerShell command | Blocks `rm` on a drive root or the home directory, `--no-verify` and `commit -n`, force-push to or deleting main in any flag order, quoting or refspec form, reading secret files (`.env`, SSH keys) through the shell, and em or en dashes in commit and PR text |
| [`secret-guard.sh`](hooks/secret-guard.sh) | before every `git commit`, from Bash or PowerShell | Blocks the commit when a file it would take in holds something that looks like a key or token: what is staged, what a `git add` in the same command adds, tracked changes with `-a`, and files the commit names. Placeholders such as `password = "${DB_PASSWORD}"` pass. It names the file, never the value. A file that the same command writes is not seen |
| [`check-dashes.sh`](hooks/check-dashes.sh) | before every file write or edit | Blocks new em and en dashes |
| [`precompact-save-reminder.sh`](hooks/precompact-save-reminder.sh) | before the session is compacted | Reminds you to run `save-session` |

They need `bash` and `jq`. **Without `jq` they let everything through**, so check that `jq --version` answers.

## Install

<details open>
<summary><b>Claude Code</b></summary>

```bash
claude plugin install agent-brain --marketplace Sagargupta16/agent-brain
```

This needs Claude Code 2.1.292 or later. Inside a session, or in an older version, these two do the same:

```
/plugin marketplace add Sagargupta16/agent-brain
/plugin install agent-brain@agent-brain
```

You get the skills, the subagents, the hooks and the `brain` command, which a plugin [puts on the path of Claude's shell](https://code.claude.com/docs/en/plugins-reference). To let Claude search the brain by itself, as a tool, clone the repo and add the MCP server:

```bash
git clone https://github.com/Sagargupta16/agent-brain ~/agent-brain
```

```bash
claude mcp add --scope user agent-brain -- python3 ~/agent-brain/bin/brain.py mcp
```

On Windows write `python` and the full path to `brain.py`. A plugin cannot carry rules: copy the ones you want from [`rules/`](rules/) to `~/.claude/rules/`.

</details>

<details>
<summary><b>Codex</b></summary>

```bash
git clone https://github.com/Sagargupta16/agent-brain ~/agent-brain
```

```bash
~/agent-brain/install.sh --host codex --register-mcp --dry-run
```

Drop `--dry-run` once the plan looks right. It copies the skills to `~/.codex/skills/`, writes the rules digest into a marked block of `~/.codex/AGENTS.md`, and runs `codex mcp add` for the brain. Call a skill by name with `$ship`. The subagents and the hooks are for Claude Code only.

Checked with Codex 0.169.1: it lists all the skills, reads the digest and starts the server. Codex's own docs name [`~/.agents/skills/`](https://learn.chatgpt.com/docs/build-skills) as the folder for your skills; it reads both.

Only the memory, without skills and rules ([Codex docs on MCP](https://learn.chatgpt.com/docs/extend/mcp)):

```bash
codex mcp add agent-brain -- python3 ~/agent-brain/bin/brain.py mcp
```

On Windows write `python` instead of `python3`.

</details>

<details>
<summary><b>Kiro</b></summary>

```bash
git clone https://github.com/Sagargupta16/agent-brain ~/agent-brain
```

```bash
~/agent-brain/install.sh --host kiro --dry-run
```

Drop `--dry-run` once the plan looks right. It copies the skills to [`~/.kiro/skills/`](https://kiro.dev/docs/skills/) and the rules digest to [`~/.kiro/steering/agent-brain.md`](https://kiro.dev/docs/steering/). The MCP server you add yourself, to [`~/.kiro/settings/mcp.json`](https://kiro.dev/docs/mcp/configuration/). The installer prints the entry with your paths; it looks like this:

```json
{
  "mcpServers": {
    "agent-brain": {
      "command": "python3",
      "args": ["/full/path/to/agent-brain/bin/brain.py", "mcp"]
    }
  }
}
```

In Git Bash the printed paths start with `/c/`; write `C:/` instead, and `python` where there is no `python3`. The subagents and the hooks are for Claude Code only. Kiro CLI 3.14.0 accepts this entry; the folders are from Kiro's docs, and a full Kiro session was not part of the check.

</details>

<details>
<summary><b>All three at once, with the public lessons</b></summary>

```bash
git clone https://github.com/Sagargupta16/agent-brain ~/agent-brain
```

```bash
~/agent-brain/install.sh --host all --seed --dry-run
```

| Option | What it does |
| --- | --- |
| `--host` | `claude` (the default), `codex`, `kiro` or `all`. For Claude Code it copies skills, subagents and rules; the hooks come only with the plugin |
| `--seed` | Copies the public learnings into your brain |
| `--brain DIR` | Another folder than `~/.agent-brain` |
| `--register-mcp` | Runs `claude mcp add` and `codex mcp add` for you. Without it, the installer prints the line for each host |
| `--force` | Replaces skills, subagents and rules that are already there. Without it, the installer never overwrites a file it did not write. With `--seed` it also puts the public lessons back over pages of the same name, your edits and corrections included |
| `--dry-run` | Shows the plan and changes nothing |

With the plugin installed, run it with `--host codex` and with `--host kiro` instead. `all` and the default include Claude Code, which would then have each skill twice.

On Windows, Claude Code and Codex find their config through your user profile, not `$HOME`, so a test install with a fake `HOME` still edits your real config if it registers MCP. Set `CLAUDE_CONFIG_DIR` and `CODEX_HOME` to an empty folder as well.

</details>

<details>
<summary><b>Another agent</b></summary>

**The memory** works in any client that starts stdio MCP servers. Start `python3` (on Windows `python`) with the arguments `/full/path/to/agent-brain/bin/brain.py` and `mcp`; the client's own docs say in which file. Then paste [`AGENTS.md`](AGENTS.md) into the rules of that agent, so that it looks before it answers.

**The skills** can be copied on their own:

```bash
npx skills add Sagargupta16/agent-brain
```

That brings no hooks, subagents, rules or memory. Most of the skills look things up with the `brain` command, so [put it on your path](#the-brain) as well.

</details>

## The brain

The plugin gives Claude the `brain` command. For your own terminal, and for other agents, put the `bin` folder of the clone on your path. It needs Python 3.10 or later and nothing else.

```bash
export PATH="$HOME/agent-brain/bin:$PATH"
```

```bash
brain remember npm-matches-node -d "Match npm major to the CI Node version" -s "lockfile failed npm ci on 2026-10-06" -b "Node 22 ships npm 10; write the lockfile with npx -y npm@10."
brain recall lockfile npm ci
brain correct npm-matches-node npm-major-per-node -d "..." -b "..." -s "re-checked"
brain forget npm-major-per-node -r "CI moved to Node 24"
brain lint
brain export ./share   # copies only pages marked --public
```

- **Sources.** Every page has a `source`, so an agent can say where a fact came from.
- **Corrections keep history.** `correct` writes a new page and marks the old one
  `corrected` with a pointer. `forget` marks a page `withdrawn` with a reason. Neither
  is recalled again, and neither is deleted. `brain recall --all` shows them too.
- **Private by default.** Pages are `visibility: private` unless saved with
  `--public`, and `brain` refuses text that looks like a token, key or JWT.
- **Every agent, one memory.** `brain mcp` serves `recall`, `remember`, `correct` and
  `forget` over stdio, so any MCP client sees the same facts.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/fact-lifecycle-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/diagrams/fact-lifecycle-light.svg">
  <img width="880" src="docs/diagrams/fact-lifecycle-light.svg" alt="State diagram of a fact page. remember creates an Active page when the name is new and the text holds no secrets; an active page is recalled, listed in INDEX.md and exported if public. correct moves it to Corrected, where superseded_by names the new page, which starts Active. forget moves an Active or a Corrected page to Withdrawn, which keeps the reason and the date. There is no end state: corrected and withdrawn pages stay on disk as history.">
</picture>

The spec behind the picture is [`docs/diagrams/fact-lifecycle.yaml`](docs/diagrams/fact-lifecycle.yaml), rendered with [orrery](https://github.com/Sagargupta16/orrery).

## Where things are kept

| What | Where |
| --- | --- |
| Your facts | `~/.agent-brain/`, one `<name>.md` per fact and `INDEX.md`. `brain where` prints the folder |
| Another folder | `--dir`, else `$AGENT_BRAIN_DIR`, else `~/.agent-brain`. Point it at an existing Claude Code memory folder and `recall` works on it as is |
| Claude Code | The plugin is in `~/.claude/plugins/`. `install.sh` writes to `~/.claude/skills/`, `agents/` and `rules/` |
| Codex | `~/.codex/skills/`, a marked block in `~/.codex/AGENTS.md`, `[mcp_servers.agent-brain]` in `~/.codex/config.toml` |
| Kiro | `~/.kiro/skills/`, `~/.kiro/steering/agent-brain.md`, your entry in `~/.kiro/settings/mcp.json` |

## Remove it

Claude Code:

```bash
claude plugin uninstall agent-brain@agent-brain
claude plugin marketplace remove agent-brain
claude mcp remove --scope user agent-brain   # only if you added the MCP server
```

Codex:

```bash
codex mcp remove agent-brain
```

What `install.sh` copied you delete by hand, from the folders in the table above: the skills and subagents by their names, the rules `always-on.md`, `python.md`, `js.md` and `infra.md`, and in `~/.codex/AGENTS.md` and `~/.kiro/steering/agent-brain.md` the block between `<!-- agent-brain:begin -->` and `<!-- agent-brain:end -->`. Your facts stay in `~/.agent-brain` until you delete that folder yourself.

## Share what your agents learned

1. Save lessons with `--public` when they hold no private detail.
2. `brain export ./share`, then open a PR adding the pages to `brain/learnings/`.
3. `python scripts/check.py` must pass: no dashes, no secrets, no home paths,
   valid frontmatter, no broken links. Set `AGENT_BRAIN_LEAKWORDS` to a local file of
   private words (project names, employer) to block those too.

## Checks

```bash
python scripts/check.py
```

```bash
python scripts/test_hooks.py
```

Both run in CI with `skillcheck` on every push to `main` and every pull request to it.

## Credits

Ideas, not code, from three projects worth reading:

- [garrytan/gbrain](https://github.com/garrytan/gbrain): memory with provenance,
  correction and withdrawal, one brain for every agent over MCP, start keyless.
- [garrytan/gstack](https://github.com/garrytan/gstack): one installer across agent
  hosts, and a short rules digest for any agent that reads `AGENTS.md`.
- [pbakaus/impeccable](https://github.com/pbakaus/impeccable): deterministic checks
  that run with no LLM, as the gate in front of the judgment calls.

## License

MIT
