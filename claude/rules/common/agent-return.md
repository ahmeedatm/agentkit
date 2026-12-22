---
on-demand: You are a subagent or you write a brief: final message contract (BOUNDED or DELIVERABLE)
---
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
