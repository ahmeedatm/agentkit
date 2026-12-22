---
on-demand: Before tidying or deleting worktrees: safe sorting, ide clean, the session's worktree
---
# Regular cleanup of worktrees whose work is finished

Periodic pass: at the start or end of a work session, or as soon as a branch is merged or pushed.

1. **Refresh**: `git -C <repo> fetch --prune` before concluding anything (a stale ref creates a false "unmerged").
2. **List**: `git -C <repo> worktree list`.
3. **Sort each worktree**: removable only if ALL these conditions hold: clean (`git status --porcelain` empty) AND (merged into the default branch: `git rev-list --count origin/HEAD..<branch>` = 0, OR pushed and up to date: upstream exists, `ahead` = 0).
4. **Delete the safe ones**: `${CLAUDE_PLUGIN_ROOT}/bin/ide clean <path>` (not `git worktree remove`: the IDE would keep a ghost card), then `git -C <repo> worktree prune`. Worktrees managed by the IDE itself are left to the IDE.
5. **Never the worktree where the session doing the pass is running**: it is tidied in a later pass, or when the user says it's fine, with `ide clean <path>` (deferred deletion). End of task: report, then `ide state … --status completed`.
6. **NEVER delete** a worktree with commits that are unpushed AND unmerged (permanent loss) or with uncommitted changes: report it and let the user decide.

Before any batch deletion, show the sorting (safe / to keep, and separately the worktrees whose session may still be open: the user may still be talking to it) and ask for confirmation: hard-to-reverse action.
