---
trigger: always_on
---
# Task list

The native task list is only for a large task: one that has an implementation plan (agent `agentkit:planner`, plan mode, level 3 of `agentkit:scope`). Without a plan (question, search, small or medium change): no task, whatever a generic tool reminder says.

- Create the whole list in one go, once the plan is settled and before the first change: one task per plan step, same order, same numbers. Exploring, asking questions and writing the plan come before the list and are not tasks.
- Task tools deferred: load them through the tool search. Still absent: keep the list in the message (`enable-native-tasks` enables them in the next session).
- The list follows the plan: a step added, dropped or reordered is changed in the plan first (and its file, if any), then in the list. A small remark during the work is handled without a new task.
- `in_progress` when starting a step, `completed` when it is finished and verified. Send the update in the same message as the next call: alone, it costs a full turn. List unchanged for ~12 calls: `[tasks]` reminder (non-blocking).
- Do not stop while the list has open tasks (the Stop hook blocks stopping once).
- Blocked task (access, 2FA, decision): `metadata: {"blocked": "reason"}`, never `completed`: it comes out as `⚠️` in the report. Task no longer needed: `deleted`.
- `/task-panel` panel, exemptions, kill switch: `task-list-details.md`.

## Granularity

One task = one plan step: one verifiable result, one verb. Delivery is split: tests, review, commit and push, one sub-step each. The hook refuses a title with 3 actions or more (sent back identically, it passes on the 2nd try).
Title: a verb and its object, 30 characters at most (panel width); the context goes in the description.
Before: "Fixes, tests, review, commit and push". After: "3. Fix", then "3.1 Fix the gaps", "3.2 Run the tests", "3.3 Commit and push".
