---
trigger: always_on
---
# Task list

Every request that uses a tool has at least one task, even with a single step. The native task list (one list per session) is kept up to date during the whole work; the IDE shows the `[k/N]` counter. An answer without a tool has no task. `/task-panel` panel, exemptions, kill switch: `task-list-details.md`.

- Deferred tools: load them (command in the refusal from `require-tasks`). Still absent: keep the list in the message (`enable-native-tasks` enables them in the next session; `require-tasks` lets calls through after 10 refusals).
- Create the list before the first tool, apart from tool loading, `Skill` and questions: the `require-tasks` hook refuses any other call as long as the request has no task. Refused: load the tools, create the list, first task `in_progress`, then retry the call.
- Steps are counted over the whole request, done ones included: on the `[tasks]` reminder, create the list and set what is done to `completed`.
- `in_progress` when starting, `completed` when finished and verified. Send the update in the same message as the next call: alone, it costs a full turn. List unchanged for ~12 calls: `[tasks]` reminder (non-blocking).
- Remark during the work: create a task, answer "added at position n"; if it invalidates the current task, handle it first.
- Do not stop while the list has open tasks (the Stop hook blocks stopping once).
- Blocked task (access, 2FA, decision): `metadata: {"blocked": "reason"}`, never `completed`: it comes out as `⚠️` in the report. Task no longer needed: `deleted`.

## Granularity

One task = one verifiable result, one verb, a few minutes. Delivery is split: tests, review, commit and push, one sub-step each. The hook refuses a title with 3 actions or more (sent back identically, it passes on the 2nd try).
Title: a verb and its object, 30 characters at most (panel width); the context goes in the description.
Before: "Fixes, tests, review, commit and push". After: "3. Fix", then "3.1 Fix the gaps", "3.2 Run the tests", "3.3 Commit and push".
