---
trigger: always_on
---
# Autonomy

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
