---
name: autopilot
description: 'Enters a one-batch autonomy mode, then stays silent until a finished, tested and proven delivery. Use only when the user asks for it: "autonomy mode", "ask every question at once", "zero interruption until it is done", "do not ask me again", or in French « mode autonomie », « pose toutes les questions », « zéro interruption », « livre sans me redemander ». Not for an ordinary task: that stays with agentkit:scope, which doses questions across rounds. Invoke with /agentkit:autopilot and the request, if any.'
argument-hint: "[request]"
---

# /agentkit:autopilot: one question batch, then silence until proof

The request is `$ARGUMENTS`. Empty means the request already in the conversation.

Answer in the user's language. Every question goes through the question tool, never as free text in the chat.

This skill replaces the question rounds of `agentkit:scope` for this task. Do not load those rounds. Do not ask "Shall I go?" after the batch. The batch is the go.

## Hard gate

Headless session (the context line ends with `headless`): no question. Read, pick the simplest defaults, do the work, list the assumptions in the report.

Nothing is built before the batch is answered, except reading. A slot already settled by the request or the code is dropped, not asked again. If every slot is settled, no question: one line of defaults, then start.

## 1. Read first

Same pass as `agentkit:scope` step 1: repo instructions, recent log, the code and tests the task touches, what already exists. What is already written never becomes a question.

Note, for yourself, the open choices that would change the result. If there are none, the fuzzy slot is dropped.

## 2. One batch

One call of the question tool, 1 to 4 questions, in that same call. If the tool accepts only one question per call, still send every question in the same message. Never a later round.

Build the options from what you read. Recommended option first, with "(Recommended)" at the end of the label. 2 to 4 options, truly different. The option text says what it costs. Short header, 12 characters max.

Slots, in this order. Drop a settled one.

1. **Frame.** What "done" is, and what is out. Options guessed from the request and the code. Last option: "Stop, I want to correct". If they pick it, one new batch on the correction only, then silence. That second batch is the only exception.
2. **Fuzzy zones.** The open choices that change the result, packed into one question. Several independent choices: allow several answers. Do not invent a fuzzy zone.
3. **Authorization.** What this session may do without asking again. Options:
   - Usual delivery for this session. Nothing visible to others, no shared-data delete, no spend, no message in their name (Recommended).
   - Also merge and deploy, if the session's delivery rule allows it.
   - Also the visible or irreversible step this task needs. Name that step in the label. Never the recommended option.
   - Ask again before anything visible or irreversible. Picking this keeps those stops. Everything else stays silent.
   Asked unless the request already granted it, or the task cannot cross a boundary (read-only, no delivery).
4. **Proof.** How they will know it works. Options from the repo: its test command, a running check (service, screen, command), or both. Recommended: the check that would fail if the behavior broke.

Money, a message in their name, and a shared-data delete are never inside the recommended option. They happen only if an option names them and they pick it.

## 3. Silence

After the answers, no question until the report.

- An unforeseen choice: the simplest default, written in the report. Never a new question.
- Stop only for an access you cannot get (credential, second factor, physical device), or for an irreversible or visible action they did not authorize in the batch.
- A look or a layout they left to you: decide it, and note it. Do not wait for a before and after.
- Do not load `agentkit:scope`. Do not ask for a go.

## 4. Carry it to proof

Follow the session's routing, inside the silence.

- Work in the task's worktree. Already in a fresh one: work in place.
- A large or vague shape: agent `agentkit:planner` first, no question.
- Three files or more: code in the worktree (agent `agentkit:implementer` per step), then agent `agentkit:code-reviewer`, unless the delivery rule says otherwise.
- Tests before "done": a new behavior has a check that fails if it breaks. Read the tests rule when writing or running tests.
- Review before merge. A critical or high finding is fixed before "done". A medium one is fixed when it is simple.
- Delivery follows the authorization answer and the session's delivery rule. Do not invent a second path.

Proven means all three:

- The behavior named in the frame was checked by a real command, test, or probe, and the output is cited.
- If code changed, a review ran, and critical or high findings are fixed.
- Delivery matches what they authorized. Not authorized: say so, do not do it.

## 5. Report

What works, the proof (command and result), the defaults you took, and what was not checked. One line marked not checked for each gap. No question in the report.
