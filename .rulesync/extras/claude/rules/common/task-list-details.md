---
on-demand: Task panel (/task-panel), time and tokens per task, exemptions, kill switch of the task hooks
---
# Task list: details

## Exempt

Subagents and sessions without an interface (non-interactive mode, SDK: entrypoint `sdk-*`): no title check, no update reminder. Bots and interactive sessions launched by other sessions (any entrypoint other than `sdk-*`) are subject to the rule like the others.

## Kill switch

`export AGENTKIT_TASKS_FREE=1` before launching the session, or `touch ~/.local/state/agentkit/tasks/free` (delete it to turn them back on): no title check, no update reminder. The Stop hook stays active when a list has open tasks.

## Panel and sub-steps

- The task panel (to the right of the conversation, `/task-panel` reopens it) files a sub-step under its task by its number: "2. Migrate" then "2.1 Write the script", "2.2 Test it".
- Active time and tokens go to the task set to `in_progress`. A task never set to `in_progress` has neither time nor tokens: what is done outside one goes on the off-task line.
