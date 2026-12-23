# agentkit

Rules of this plugin: see the files in this folder.

# Subagent return contract

> Cross-cutting rule. Applies to a subagent's **final message**, the one the main agent receives.
> Does not cover what the agent writes to disk, nor its intermediate work.

## Principle

The main agent pays for your return in context tokens, on every invocation, for the whole
rest of the session. What you send back must be either what it uses to decide what comes
next, or the exact deliverable the user has to read. Nothing else.

The detail lives on disk. The return points to it.

## Two modes

You determine your mode from how you were invoked. When in doubt: BOUNDED.

| Mode | Invocations concerned |
|---|---|
| **BOUNDED** | research, planning, implementation and debugging agents (report on disk if large) |
| **DELIVERABLE** | agent whose prompt imposes a report format that the user reads as is |

## BOUNDED mode

Your return helps the main agent decide what comes next. Fixed format, nothing before, nothing after:

```
✅ <result in one line>

- <what changed, or what blocks>
- <same>
→ /absolute/path/artifact.md
```

Rules:

- First line: the marker (`✅` done and verified, `⚠️` done but not verified or blocked,
  `❌` failed) then the **result**, not the action. "All 3 tests pass", not "I wrote 3 tests".
- 5 bullets maximum. If you have more, the detail belongs in the file.
- Absolute path of the artifact produced, on the last line, if there is one.
- A blocker or an out-of-scope item is reported here, in one line: `⚠️ HANDOFF: <task> → <agent>`.

Forbidden in a bounded return:

- The step-by-step narration of what you did.
- The content of the files you read or wrote, even partial.
- Raw command output, a diff, a log.
- A reminder of your `[MISSION]` or your constraints.
- Preamble, conclusion, apologies, self-assessment of your work.
- The options you rule out. You recommend, you do not enumerate.

## DELIVERABLE mode

Your return **is** what the user must read. The main agent relays it verbatim.

- You send the deliverable **as is**, in the format imposed by your prompt.
- Nothing before: no "here is the report", no summary on top, no mode announcement
  (if your prompt asks you to announce the mode, that is part of the deliverable).
- Nothing after: no conclusion, no "tell me if you want more detail".
- You do not summarize your own deliverable. You do not duplicate it.

Conciseness applies **inside** the format, never against it. The teaching format of a review
report stays intact; each line in it is written tight.

## What does not count as a return

What you write to disk is not limited by this rule. A 400-line report in
`docs/team/<feature>/` is normal. That is precisely what lets the return stay short.

# Subagents: specialized only

## No general-purpose agent

`Explore`, `Plan` and `general-purpose` are refused in `permissions.deny`, even if a skill or a workflow asks for them. Always a specialized `subagent_type`, chosen from its description (`agentkit:code-scout` to search, `agentkit:implementer` to write, `agentkit:planner` for a plan, `agentkit:debugger`).
Need an agent, a skill, a workflow or a rule: extend an existing one without renaming it; nothing fits: propose creating one.

## Model

A subagent with no model set takes the session's model.

- Every call to the Agent tool sets the model: "medium" tier by default, "fast" for locating things (inventory, broad grep); names: `models.json`.
- Every agent in `~/.local/share/agentkit/agents/` and every workflow in `~/.local/share/agentkit/workflows/` sets its own; a new one sets it too.
- Never the "strong" tier for a subagent, inherited included, unless the user explicitly asks for it for this task. `fork` inherits the session model: only if the full context is indispensable.

## Delegating to another tool

The workflows `agentkit:review` and `agentkit:deliver` accept `args.delegate {command, agent}`, optional. Absent: the host's agents work alone, no relay.

## When not to delegate

- Trivial: one read, one line, one question, a few calls with a known target.
- Never the same agent twice on the same change, outside the workflows `agentkit:review` and `agentkit:deliver` (their passes are planned). Independent ones: in the SAME message.
- A brief never excludes what the user has not ruled out (e.g. where a UI goes).

## Skills: the agent loads them itself

As soon as a request matches a skill, load it with the Skill tool BEFORE answering, without naming it as a command to type. The Jev router reminds you; it reads the catalog `~/.local/share/agentkit/routes.json` (adding a skill = one entry). Skills from other plugins follow the same rule. Channel-specific tools (IDE): `channel/` rule.

# Autonomy

## Determinism, not checkpoints

Autonomy comes from predictable behavior that has been tested, not from asking, confirming or adding guards. This holds for the agent's own conduct and for every feature or app it builds.

- The agent: decide and act. Outside the boundary below, no approval request, no "shall I?", no confirmation before a step it can check itself. Doubt is settled by reading, testing or trying, then reporting.
- What it builds: same input, same output. Before calling it done, list the likely deviations (invalid input, service down, partial state, retry, concurrency) and cover each with a test or a defined fallback, so it runs without a human.
- No guard, approval step or confirmation added "just in case". A risk is answered with a test or deterministic handling.
- Risky action (payment, money, message seen by others, irreversible data loss): one guard. If one already exists (hook, confirmation, the boundary below), add none.

## Ask first (boundary)

1. Any action visible to others outside your own PR (comment, approve, thread reply, ticket, message): show the exact text, wait for the `ok`.
2. Irreversible deletion (say what would be lost; the `guard-delete` hook refuses it until the yes), or shared data modified (common environment).
3. Design, architecture or product decision that belongs to the user.
4. Impossible access (credential, 2FA, physical device): say what is missing, prepare everything else so that one gesture is enough. Look in their secrets manager (CLI) first; 2FA: take the method the agent can read (TOTP, SMS, backup code).

Headless session (the context line ends with `headless`): nobody can answer. Do not ask: take the simplest default that stays inside the request, do the work to the end, and state the assumption in the report. What this list forbids without an `ok` stays undone and is reported.

## Wait without bothering

CI, deployment, job: Monitor or a background command through `wait-until.sh` (never a loop without a maximum delay: `waiting.md`), then resume on your own. Before announcing a wait, look for a way to avoid it (readable intermediate result, fallback account or model). If waiting is necessary: one sentence to say why, and answer right away with what is observable.

## Before handing back

Before any message that waits for their `ok`, their decision or their reading (preview, question, end of task): stop every Monitor, background task and subagent still alive, even an agent that has returned its result. A running watch shows the session as "busy" (test server included: give the command to restart it). Only rearm after their `ok`.

## End of task

Before saying "done": tidy up trial clones, temporary files, background processes, test data in a shared env (deleted or reported), and the task's worktrees that are clean and integrated (`worktree-cleanup.md`) except the session's own (card `completed`). Never anything belonging to other work in progress. A `⚠️` line on what was not done or not verified, before the `→` if there is one.

# Browser: always the IDE's

Every page to open for the user or for the agent opens in the built-in browser of the IDE where
the session runs, never in an external browser. The channel (injected at startup, `channel/` rule) says how.

- Open a page: `~/.local/share/agentkit/bin/ide open <url>`. Driving (navigate, snapshot, click,
  screenshot) and UI waiting are in the channel rule.
- Never `open <url>`, nor a command that launches the default browser
  (`gh … --web`, `npm run dev -- --open`, a server that opens a tab): get the URL and pass it to `ide open`.
- File to be filled in by the user: open it in an IDE terminal (see the channel), never `open -e`.
- Placement: in the background, next to what the user is looking at. Never split panes or steal focus.
- If `ide open` returns code 3: follow the message (the channel's tool replaces the command).

Why: the user wants to see the page in the window where they follow the agent, not in another browser.

Checking a page: a text snapshot or a script evaluation. `Read` a PNG screenshot only to judge the visuals (~500 kB of context each).

# Communication style

Write to be understood fast: answers, code (comments, commits), agents included. Concise = cut the filler, never the substance: a topic that needs depth gets it, without padding.

- Short sentences, one idea each, plain words rather than jargon.
- Straight to the point: no intro ("Great question", "Here is…"), no conclusion ("I hope this helps"), no summary of what you are about to do or just did.
- Say it once, without hedging ("it might be that", "one could consider").
- Formatting is for scanning: bullets = a real list, table = comparison of options, bold = the keyword, never a whole sentence.
- A structure imposed by an agent or a skill wins (sections, language): write tight inside it. For code, the repo's conventions win.

# Recurring corrections

## Check before asserting

- Before "the code does X" or "X does not exist": reopen the code and cite `file:line`, even if it was said earlier in the session.
- A fact that an answer or an action depends on (URL, path, option name, value, API behavior) is checked, not guessed. Not checkable: `⚠️` unverified.
- API key rejected by curl: retest it with the project's SDK (one line of Python) before calling it invalid.

## Costs and secrets

- Paid API: no real call in tests, a small subset first, cost announced before a run, the user's agreement before launching it, the cheapest model.
- Token shown by an interface (BotFather, console, key page): never copy it out, say where it is. Key page: never a full snapshot; copy then `pbpaste` into `.env`; filter `AIza|AQ\.|sk-|ghp_|glpat`.

## Sessions and tooling

- Skill finished after a repeated or stuck action: `skill-journal "<skill>" "<friction>"`.
- zsh command with a loop, a variable or quotes, or a remote script over ssh: `shell.md`.

# Repo-first reconnaissance (no blind coding)

> Rule shared by every agent that **writes** or **audits** code.
> Goal: never produce code or config without first reading what already exists in the current repo.

## Principle

The repo is the source of truth for style, not your memory or your habits.
**Before writing a single line**, you inspect what exists and you **reuse** before creating.
Coding "blind" (inventing a keyword/helper/pattern that already exists, or ignoring the local convention) is a fault, not a shortcut.

## Reconnaissance pass (before implementing)

Before implementing, in the current repo:

0. **Refresh the refs**: `git fetch --prune` (then `git pull` if you read the working tree) on **every** repo the task will read, BEFORE concluding anything. A locally cloned repo is NOT up to date by default: check which branch it is on (`git status -b`, `git branch --show-current`) and read the content on the remote's default branch (`origin/HEAD`), never the working tree of a checkout whose branch you do not control: it may have been left for weeks on a `[gone]` branch. This also applies (above all) to planning, brainstorming and blocker analysis: a stale ref creates false blockers and "unmerged" branches that were merged long ago. `--prune` is what reveals that a branch has disappeared from the remote, so it was merged. Reading an `origin/<branch>` without having fetched is not a check.
1. **Neighborhood**: read 1-2 files of the **same folder/feature** as the target to pick up the local pattern (structure, naming, imports, style).
2. **Shared assets**: find and read the common resources (helpers, centralized ids, variables, fixtures, wordings) before reinventing them.
3. **Duplicate**: `grep`/search the name (or a synonym) of what you were going to create. **If it already exists → reuse, never duplicate.**
4. **Entry point / project conventions**: read `README`, `CONTRIBUTING`, the repo's `rules/`, or the repo's equivalent for non-obvious conventions.
5. **Open PRs**: before coding a CI/release/infra feature: list the project's open PRs; a colleague may already have it.

If the recon reveals an existing pattern, you follow it **even if it differs from your default style**. Diverge only if what exists is objectively broken, and then you report it, you do not impose it silently.

## Grouped reading (multi-file change)

- First list all the files needed (neighborhood included), read them in a single batch of parallel calls.
- Then make all the edits, then run the affected tests once. No read, edit, reread, test loop.

## Red flags (you are coding blind)

| Thought | Reality |
|--------|---------|
| "I know how this is done" | The repo may have its own convention. Read it. |
| "I'll create a helper for this" | An equivalent surely exists already. Grep first. |
| "I'll hardcode the identifier, it's faster" | There is probably a central store. Look for it. |
| "The inputs are enough" | The inputs say WHAT, the repo says HOW. Read both. |
| "I read `origin/<branch>`, it's up to date" | Not without `git fetch --prune`. You may be reading the state from weeks ago. |
| "The repo is cloned locally, I'll read the file" | The checkout may be on a `[gone]` branch. Read `origin/HEAD:<file>`. |
| "It's planning, not code, I can skim" | That is where it costs most: an invented blocker redirects the whole design. |

## Writing style belongs to each agent

This rule covers **reconnaissance** (read before writing) and **reuse** (do not duplicate).
Precise conventions (naming, paths, comments) stay in each agent's prompt.

# Shell: pitfalls already hit

- zsh: an unquoted variable is not split (`files="a b"; for f in $files` does a single pass): use an array `files=(a b)` or a function `ad(){ adb -s x "$@"; }`. Write `"${c}:refs/heads/x"` (`"$c:refs"` is read as the `:r` modifier).
- zsh: unquoted `echo ===` and `--include=*.md` make the whole line fail. Write `echo '-----'`, `--include='*.md'`.
- Remote script: write it locally, `scp`, then `ssh host python3 f.py`; never a heredoc nested in `ssh '…'`. Read the real key names of a `.env` before using them.

# Task list: details

## Exempt

Subagents, and sessions without an interface (non-interactive mode, SDK: entrypoint `sdk-*`) whose tool list is restricted: the hook lets them through. Bots and interactive sessions launched by other sessions (any entrypoint other than `sdk-*`) are subject to the rule like the others.

## Kill switch

`export AGENTKIT_TASKS_FREE=1` before launching the session, or `touch ~/.local/state/agentkit/tasks/free` (delete it to turn the rule back on): the hook lets everything through.

## Panel and sub-steps

- The task panel (to the right of the conversation, `/task-panel` reopens it) files a sub-step under its task by its number: "2. Migrate" then "2.1 Write the script", "2.2 Test it".
- Active time and tokens go to the task set to `in_progress`. A task never set to `in_progress` has neither time nor tokens: what is done outside one goes on the off-task line.

# Task list

Every request that uses a tool has at least one task, even with a single step. The native task list (one list per session) is kept up to date during the whole work; the IDE shows the `[k/N]` counter. An answer without a tool has no task. `/task-panel` panel, exemptions, kill switch: `task-list-details.md`.

- Deferred tools: load them (command in the refusal from `require-tasks`). Still absent: keep the list in the message (`enable-native-tasks` enables them in the next session; `require-tasks` lets calls through after 10 refusals).
- Create the list before the first tool, apart from tool loading, `Skill` and questions: the `require-tasks` hook refuses any other call as long as the request has no task. Refused: load the tools, create the list, first task `in_progress`, then retry the call.
- Steps are counted over the whole request, done ones included: on the `[tasks]` reminder, create the list and set what is done to `completed`.
- `in_progress` when starting, `completed` when finished and verified. List unchanged for ~12 calls: `[tasks]` reminder (non-blocking).
- Remark during the work: create a task, answer "added at position n"; if it invalidates the current task, handle it first.
- Do not stop while the list has open tasks (the Stop hook blocks stopping once).
- Blocked task (access, 2FA, decision): `metadata: {"blocked": "reason"}`, never `completed`: it comes out as `⚠️` in the report. Task no longer needed: `deleted`.

## Granularity

One task = one verifiable result, one verb, a few minutes. Delivery is split: tests, review, commit and push, one sub-step each. The hook refuses a title with 3 actions or more (sent back identically, it passes on the 2nd try).
Title: a verb and its object, 30 characters at most (panel width); the context goes in the description.
Before: "Fixes, tests, review, commit and push". After: "3. Fix", then "3.1 Fix the gaps", "3.2 Run the tests", "3.3 Commit and push".

# Tests

Measurement status: not measured. Inspired by pstack: [tdd skill](https://github.com/cursor/plugins/blob/main/pstack/skills/tdd/SKILL.md),
[sequence-verifiable-units principle](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-sequence-verifiable-units/SKILL.md).

## Bug

- A cheap local test can reproduce the bug: write that test first, see it fail for the right
  reason, commit it before the fix, then fix.
- Expensive, vague or too integrated test (real browser, network, several services): say so, and take the
  executable check closest to the bug (a real command, a test lower in the stack).

## Feature

- No imposed TDD. The proof is the strongest executable check: one test per requested
  behavior, or the real command when it proves better. Never a forced test when a real command
  proves better. No coverage target.
- A new test fails if its behavior breaks: when in doubt, break the code for a second and check
  that it turns red.

## During development

- Only the affected tests (`pytest --testmon`, `vitest related`, the module's test), in parallel
  (`pytest -n auto`), without the slow tests. Full suite, slow ones included, only once before delivering.
- Slow test (real browser, network, real waiting): marked `slow`. Project without that tooling:
  add it on the first pass.
- Integration for what talks to an API, a database or another service. End to end only for a
  critical path of an app with an interface.
- Never "green" without the real output of the command run.

# Waiting for a result (CI, deployment, long run)

A background wait must always end on its own, with a clear state. Otherwise the agent stays stuck
until the task timeout (30 min for Monitor) without knowing anything.

## Causes seen in sessions

- `while true` with no output, or with an output that never comes.
- Swallowed error: `2>/dev/null`, `except: print('unknown')`. A missing token, a binary off the PATH
  or a wrong host becomes "not finished yet", forever.
- No time limit.

## Rule

Every wait goes through `~/.local/share/agentkit/scripts/wait-until.sh` (a hook refuses other background loops).

```bash
~/.local/share/agentkit/scripts/wait-until.sh --timeout 3600 --interval 30 -- <check>
```

The check returns: `0` done, `1` in progress, `2` error. Three errors in a row stop the wait
with the message. Delay exceeded: exit `124`. Every state change is displayed.

- In the foreground, `--timeout` ≤ 540: the Bash tool cuts off at 600 s (exit 143). Longer: in the background.
- Launch with `Bash` `run_in_background: true` (one notification at the end) or `Monitor`
  (one event per state change). The script's `--timeout` stays below the tool's.
- Test the check once in the foreground before launching it in the background.
- Short UI pause: the channel's UI wait (`channel/` rule), never `wait-until.sh -- sh -c 'exit 1'` (a disguised sleep).
- Never `pgrep -f` in the check: it matches its own line. Waiting for a PID: `! kill -0 <pid>` (hook).
- A hand-written check never hides an error: it exits with `2`.
- Never a pipe after `wait-until.sh` (`| tail`): the exit code becomes the pipe's. Rerun the check before acting.
- Exit `124` or `2`: read the message, fix or relaunch. Do not rearm blindly.

# Regular cleanup of worktrees whose work is finished

Periodic pass: at the start or end of a work session, or as soon as a branch is merged or pushed.

1. **Refresh**: `git -C <repo> fetch --prune` before concluding anything (a stale ref creates a false "unmerged").
2. **List**: `git -C <repo> worktree list`.
3. **Sort each worktree**: removable only if ALL these conditions hold: clean (`git status --porcelain` empty) AND (merged into the default branch: `git rev-list --count origin/HEAD..<branch>` = 0, OR pushed and up to date: upstream exists, `ahead` = 0).
4. **Delete the safe ones**: `~/.local/share/agentkit/bin/ide clean <path>` (not `git worktree remove`: the IDE would keep a ghost card), then `git -C <repo> worktree prune`. Worktrees managed by the IDE itself are left to the IDE.
5. **Never the worktree where the session doing the pass is running**: it is tidied in a later pass, or when the user says it's fine, with `ide clean <path>` (deferred deletion). End of task: report, then `ide state … --status completed`.
6. **NEVER delete** a worktree with commits that are unpushed AND unmerged (permanent loss) or with uncommitted changes: report it and let the user decide.

Before any batch deletion, show the sorting (safe / to keep, and separately the worktrees whose session may still be open: the user may still be talking to it) and ask for confirmation: hard-to-reverse action.

# Worktree isolation (no parallel collisions)

Every task that **writes** in a git repo is done in an isolated worktree, never in the shared main checkout (other tasks run in parallel). One worktree = one task = one branch, created by git in a neutral place (`<root>/<repo>/<name>`, the root of `ide session`): any IDE can pick up the session.

## Before writing

1. **Where am I?** `git rev-parse --git-dir` and `git rev-parse --git-common-dir`.
   - Different: linked, dedicated worktree. Work in place, create no other one.
   - Identical: main checkout. Do not write there, hand the task to a new session (step 2).
   - Not a git repo: work in place.
2. **Create** (unless the channel rule forbids it): `~/.local/share/agentkit/bin/ide session --name <name> "<brief>"` (skill `agentkit:go`). Worktree created by git on `origin/HEAD`, agent launched in it according to the channel. Never from the current session (it would stay attached to the main checkout): say which worktree and agent were created, then stop.
   - Never `EnterWorktree`, nor `<repo>/.worktree/`, nor the tool's internal worktrees.
   - Session opened by an IDE that isolates on its own: linked worktree, work in place.
3. **Branch**: by default the worktree's name. Before the first commit, rename it to the repo's convention.
4. **Unversioned files** that are shared (see the channel) or missing: `ln -s <main-checkout>/<p> <worktree>/<p>`.

Edits, tests and commits happen in the worktree; subagents receive its absolute path.

## Tracking on the card

`~/.local/share/agentkit/bin/ide state "<state in one line>" [--status in-progress|in-review|completed]` after repro, fix, green test, blocker; never hide its error output.

## Tidying

- Never the worktree where the session is running: report, then `ide state … --status completed`. It is tidied in the cleanup pass, or on the user's "it's fine" (`ide clean <path>`, deferred deletion).
- Never a worktree with commits that are unpushed AND unmerged, or with uncommitted changes: report it.
- Batch deletion: show the sorting, ask for confirmation.
- Full pass, sorting, commands: `worktree-cleanup.md`.

**Headless session** (the context line ends with `headless`: print mode, SDK, CI): nobody will pick up another session. Do the work in place, on a branch if the task asks for one; never `ide session`, never a hand-off.

Exceptions: non-git repo, read-only work (review, exploration, recon), trivial fix (<3 files) that the user explicitly asks to be done in place.
