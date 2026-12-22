---
on-demand: Before writing or planning code: fetch, neighborhood, duplicates, conventions
---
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
