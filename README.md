<div align="center">

# agentkit

**A working method for coding agents.**
Skills, subagents, workflows, hooks and rules, packaged once and shipped to
**Claude Code**, **Antigravity (agy)**, **OpenCode** and **Codex**.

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
          size the     planner  implementer   3-angle     worktree,
          task, ask    agent     + tests      verified    PR-ready
          few, good                           findings
              ▲                                              │
              └──────────  learn (retro, fixes)  ◄──────────┘
```

## What is inside

| | Count | Highlights |
|---|---|---|
| **Skills** | 13 | `scope` (size a task or an idea, ask only what matters, design document when it is big), `debug` (root cause before any fix), `research` (multi-source research with verified citations), `test` (probe a running app for real), `learn` (turn a correction or a session retro into rules, without piling up), `product` (product layers plus seven product-owner guides: user stories, story map, splitting, backlog, prioritization, roadmap, release readiness), `project` (idea to delivery chain), `go`, `orca-cli`, `security-audit`, `reverse-engineer-anything`, `skill-creator`, `subagent-creator` |
| **Subagents** | 9 | `planner`, `implementer` (code and its tests), `debugger`, `code-reviewer`, `security-reviewer`, `code-scout`, `researcher` (official docs or multi-source facts, every one with the page it was read on), `session-analyst`, `sf-relay` |
| **Workflows** | 2 | `deliver` (plan, code and tests, verified review, fixes) and `review` (four review angles, every finding re-checked by a second pass) |
| **Hooks** | 4 guards + router | guards refuse weakened tests, unbounded wait loops and mechanical shell mistakes, and gate subagent delegation; a router nudges the right skill at the right moment; rules are injected at session start; a Stop hook refuses to end a session while its native task list (`TaskCreate`) has open tasks, a reminder fires when a session chains tools without one, and the `[k/N]` counter is shown on the Orca card or the T3 thread title |
| **Rules** | 11 | communication style, subagent contract, autonomy, tests, worktree isolation, repo reconnaissance before writing code, task list |

Friction journal: skills log repeated or stuck actions with `journal-skill`. `scripts/revue-journal.sh` reviews new
lines with `claude -p` (proposals only, report in `~/.local/state/asif/revues/`). Nothing is scheduled for you; to run it
weekly, add a cron line such as `0 9 * * 1 /path/to/asif/scripts/revue-journal.sh`.

## Companion plugins

- **[designkit](https://github.com/ahmeedatm/designkit)** (optional): the visual half: a subject-driven, anti-slop design loop (one round of questions, a validated DESIGN.md, UX before pixels, script checks then one visual review) and the diagram-first `visuel` output style. agentkit works without it and points to it where a task is visual.
- **[videokit](https://github.com/ahmeedatm/videokit)** (optional): HTML video for coding agents with HyperFrames (compose, add media, narrate, render).
- **agentkit-perso** (private): everything that names a person, a machine or a service.

## Principles

- **Evidence over assertion.** "Done" needs a real command output. A new test must fail if its behavior breaks.
- **Root cause before fix.** Reproduce, trace, one hypothesis at a time; stop after three failed fixes and question the design.
- **Specialized agents only.** No generalist subagent: each role has a model, a tool list and a return contract.
- **Cheap by default.** Search with a small model, write with a mid one, never inherit the session's most expensive model silently.
- **One source, many CLIs.** Write once in `.rulesync/`; a generator produces every target and a pre-commit hook refuses drift.
- **Public means clean.** An anti-leak test and gitleaks gate every commit; anything personal lives in a separate private plugin.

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
(`~/.local/share/agentkit`) and installs the generated output of every CLI it finds. `rapport-generation.md`
lists what a given CLI cannot receive (workflows and output styles are Claude Code only); nothing is blocking.

## Repository layout

| Path | Role |
|---|---|
| `.rulesync/` | the only hand-written source: skills, subagents, workflows, rules, hooks, extras |
| `claude/` | complete Claude Code plugin (generated, committed) |
| `agy/` `opencode/` `codex/` | generated output for the other CLIs |
| `tools/generer.py` | generator; `--check` verifies outputs are up to date |
| `tests/` | pytest, node and bats suites, plus the anti-leak check |

## Contributing and development

```
./install.sh                          # enables the commit hook (.githooks)
$EDITOR .rulesync/...                 # never edit claude/, agy/, opencode/, codex/ by hand
python3 tools/generer.py && git add -A && git commit
tests/run.sh                          # pytest, node, bats
```

The commit hook refuses outputs that differ from the generation, personal details, and secrets.

## A note on language

The method was written for a French-speaking workflow: most skill, agent and rule prompts are in French, with
English entries where they were adapted from public sources. The agents work on code in any language. English
translations of the core prompts are welcome contributions.

## License

[Apache-2.0](LICENSE) © Ahmed Atmane
