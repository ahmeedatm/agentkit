---
on-demand: Before writing or planning code: fetch, neighborhood, duplicates, conventions
---
# Repo-first reconnaissance

Shared by every agent that writes or audits code: read what exists and reuse it before creating.

1. **Refresh the refs first**: `git fetch --prune` on every repo the task reads, before concluding anything, planning
   included. A local checkout may sit for weeks on a `[gone]` branch: check the branch (`git status -b`) and read the
   remote's default branch (`origin/HEAD:<file>`), never the working tree of a checkout whose branch you do not control.
   `--prune` is what shows that a branch was merged. Reading `origin/<branch>` without a fetch is not a check.
2. **Neighborhood and duplicates**: 1 or 2 files of the same folder for the local pattern; grep the name (or a synonym)
   of what you were going to create, and reuse it. An existing pattern is followed even if it differs from your style;
   if it is broken, report it.
3. **Open PRs** before a CI, release or infra feature: a colleague may already have it.
4. **Grouped reading** for a multi-file change: list the files, read them in one batch of parallel calls, then edit, then
   run the affected tests once.
