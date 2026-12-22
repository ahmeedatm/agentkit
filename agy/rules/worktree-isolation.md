---
trigger: always_on
---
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
