<div align="center">

<img src=".github/icon.svg" alt="agentkit logo" width="96">

# agentkit

**A working method for coding agents.**
Skills, subagents, hooks and rules, packaged once and shipped to
**Claude Code**, **pi**, **Antigravity (agy)**, **OpenCode** and **Codex**.

[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-D97757)
![Targets](https://img.shields.io/badge/targets-Claude%20%7C%20agy%20%7C%20OpenCode%20%7C%20Codex-444)

</div>

---

Most agent setups are a pile of prompts. agentkit is a **method**: how an agent should frame a task, debug,
review, test, deliver and learn from its mistakes, enforced by hooks instead of left to good intentions.
It is the daily driver of its author, extracted and published as a single installable plugin.

```
 request ──► scope  ──► plan ──► implement ──► review ──► deliver
              │           │          │            │          │
          size the     planner  implementer   4-angle     worktree,
          task, ask    agent     + tests      verified    PR-ready
          few, good                           findings
              ▲                                              │
              └──────────  learn (retro, fixes)  ◄──────────┘
```

## What is inside

agentkit detects where the session runs (T3 Code, Orca or a bare terminal) and injects the matching channel rule;
`bin/ide` turns one set of verbs (session, open, state, clean) into that IDE's commands.

| | Count | Highlights |
|---|---|---|
| **Skills** | 6 | `scope` (size a task or an idea, ask only what matters, design document when it is big), `autopilot` (one question batch, then silence until a tested and proven delivery), `debug` (root cause before any fix), `research` (multi-source research with verified citations), `learn` (turn a correction or a session retro into rules, without piling up), `go` (hand a task to a new session in its own worktree) |
| **Subagents** | 7 | `planner`, `implementer` (code and its tests), `debugger`, `code-reviewer`, `code-scout`, `researcher`, `session-analyst` |
| **Hooks** | guards + router | guards refuse weakened tests, unbounded wait loops, mechanical shell mistakes, and the deletion of a file that exists nowhere else until the user says yes; a router nudges the right skill at the right moment; rules are injected at session start; a Stop hook refuses to end a session while its native task list has open tasks, that list is created only for a large task, from its implementation plan, a reminder fires when it is left without an update, and the `[k/N]` counter is shown on the Orca card; a side panel (`/task-panel`) shows the task list with sub-steps, active time and tokens per task |
| **Rules** | 14 | 6 loaded at session start (communication style, autonomy, corrections, subagents, worktree isolation, task list) and 8 read on demand from a one-line index (subagent contract, tests, repo reconnaissance, waiting, browser, cleanup) |
| **Output styles** | 1 | `agentkit:ELI5`: short, complete sentences, the answer first then why; it leaves the choice of drawing to a `Visual First` rule when one is loaded; same shape across models. Enable it with `"outputStyle": "agentkit:ELI5"` in Claude Code's `settings.json` (pi reads the same setting) |

Friction journal: skills log repeated or stuck actions with `skill-journal`. `scripts/review-journal.sh` reviews new
lines with `claude -p` (proposals only, report in `~/.local/state/agentkit/reviews/`). Nothing is scheduled for you; to run it
weekly, add a cron line such as `0 9 * * 1 /path/to/agentkit/scripts/review-journal.sh`.

## Companion plugins

- **[videokit](https://github.com/ahmeedatm/videokit)** (optional): HTML video for coding agents with HyperFrames (compose, add media, narrate, render).
- **Private config folder** (optional, `~/.config/agentkit`): your own rules, settings and routes, read on top of the public ones; optional
  `bin/before-write` and `bin/after-write` scripts run around every file edit (e.g. pull before, push after).

## Measured, not assumed

[`evals/`](evals/) holds the bench behind this plugin: 72 to 396 sessions per measurement, pre-registered, paired, with
noise and sabotage controls, results published as they came.

| Question | Result |
|---|---|
| Does it pass more tasks than bare Claude Code? | 55% → 62% on 62 tasks, p = 0.30: **not shown** |
| Would the bench see a real effect? | yes: a planted gain (+32 points) and a planted loss (-45 points) are both detected |
| What does it cost? | 3 to 5 times more per short task |
| Were rules removed because of it? | yes: dropping the general coding rules stayed within the margin set in advance, and cost less |
| Did it find bugs? | yes: with no user present, the plugin handed work off instead of doing it |

`python3 evals/run.py --tasks red-test` replays one task with your own Claude Code.

## Principles

- **Evidence over assertion.** "Done" needs a real command output. A new test must fail if its behavior breaks.
- **Root cause before fix.** Reproduce, trace, one hypothesis at a time; stop after three failed fixes and question the design.
- **Specialized agents only.** No generalist subagent: each role has a model, a tool list and a return contract.
- **Cheap by default.** Search with a small model, write with a mid one, never inherit the session's most expensive model silently.
- **One source, many CLIs.** Write once in `.rulesync/`; a generator produces every target and a pre-commit hook refuses drift.
- **Public means clean.** An anti-leak test and gitleaks gate every commit; anything personal stays outside this repository.

## Install

### Claude Code (auto-updating)

```
/plugin marketplace add ahmeedatm/agentkit
/plugin install agentkit@agentkit
```

To keep it current on its own, enable auto-update for the `agentkit` marketplace in `/plugin`, or declare it:

```json
{
  "extraKnownMarketplaces": {
    "agentkit": { "source": { "source": "github", "repo": "ahmeedatm/agentkit" }, "autoUpdate": true }
  },
  "enabledPlugins": { "agentkit@agentkit": true }
}
```

### agy, OpenCode, Codex

```
git clone https://github.com/ahmeedatm/agentkit && cd agentkit && ./install.sh
```

Requires Python 3.9+ and [rulesync](https://github.com/dyoshikawa/rulesync). The installer sets a stable path
(`~/.local/share/agentkit`) and installs the generated output of every CLI it finds. `generation-report.md`
lists what a given CLI cannot receive (output styles are Claude Code only); nothing is blocking.

Codex (tried with codex-cli 0.180): rules in a marked block of `~/.codex/AGENTS.md`, skills in `~/.agents/skills`,
agents in `~/.codex/agents`, and the hooks bridge in `~/.codex/config.toml`, written through `codex app-server`. The
installer approves its own hooks with the hash Codex computes (a hook Codex has not approved does not run), leaves
`~/.codex/hooks.json` and the skills of other tools alone, and turns on `update_plan`, Codex's task list.

### pi

`claude/pi/` is a [pi](https://pi.dev) package shipped inside the plugin. It reads your existing Claude Code setup (enabled plugins,
hooks, MCP servers, skills, agents, output style) and gives pi the same tool names and the same task list, so the hooks run unchanged.
The installer adds it to `~/.pi/agent/settings.json` when pi is installed. Partly based on pi-code (MIT): see `claude/pi/AMONT.md`.
To turn hooks off in pi only, name them in `~/.config/agentkit/pi.json`: `{"skipHooks": ["require-tasks.py", "jev branch"]}`.

## Repository layout

| Path | Role |
|---|---|
| `.rulesync/` | the only hand-written source: skills, subagents, rules, hooks, extras |
| `claude/` | complete Claude Code plugin (generated, committed) |
| `grok/` | Grok Build plugin (`.claude-plugin/` format), generated, **untried**: written from Grok's public code, never run with `grok` |
| `agy/` `opencode/` `codex/` | generated output for the other CLIs |
| `tools/generate.py` | generator; `--check` verifies outputs are up to date |
| `tests/` | pytest, node and bats suites, plus the anti-leak check |

## Contributing and development

```
./install.sh                          # enables the commit hook (.githooks)
$EDITOR .rulesync/...                 # never edit claude/, grok/, agy/, opencode/, codex/ by hand
python3 tools/generate.py && git add -A && git commit
tests/run.sh                          # pytest, node, bats
```

The commit hook refuses outputs that differ from the generation, personal details, and secrets.

## A note on language

The method was written for a French-speaking workflow and then translated: prompts, rules and messages are in English,
and the words typed by a user are recognized in French as well as in English. The agents work on code in any language.

## License

[Apache-2.0](LICENSE) © Ahmed Atmane
