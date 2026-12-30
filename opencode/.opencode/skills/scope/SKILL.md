---
name: scope
description: >-
  Use at the start of every concrete task in any project (feature, change, bug
  to fix, e.g. "add…", "I want…", "fix…", "make it so that…", « ajoute… », « je
  veux que… », « corrige… », « fais en sorte que… »), and when the user arrives
  with a product or project idea ("I'd like a…", "it would be nice to have…",
  "I'm thinking of installing…", « j'aimerais un… », « ce serait bien d'avoir…
  », « je pense installer… ») or a task needs a real design before anything is
  built. Reads the code first, rates the task from level 0 (trivial and clear)
  to 3 (complex or vague), then asks questions dosed by level, all through the
  question tool: none at level 0, a full design at level 3 (vague idea
  challenged first, one design document checked by a fresh subagent). Ends with
  a 3-5 line recap and "Shall I go with this?" (at level 3, a short summary of
  the design document, validated through questions). After the go, no more
  questions until the result.
---
# /agentkit:scope: frame a task or an idea before doing it

If the user asked for one question batch and silence until a proven delivery (`agentkit:autopilot`), stop and follow that skill. Do not run these rounds.

Taken from the "Framing" step of an autonomy rule, generalized to all projects. The questions, dosed by
level, follow `design.md` (in this folder): former design skill, merged here on 2026-12-15.
Project idea launched on its own: step 1, then the level, then `design.md` directly.

Ask the questions, the recap and the design document in the user's language.

First read `<private>/settings/scope.md` if it exists (`<private>`: `$AGENTKIT_CONFIG`, else `~/.config/agentkit`): it overrides the locations of this skill and of `design.md`.

## Hard gate

Headless session (the context line ends with `headless`): no question and no gate. Read, pick the simplest defaults, do the work, list the assumptions in the report.

No code, no plan, no file modified before the user's "go" on the recap. Reading, searching and
running read-only commands remains allowed.

## 1. Read before asking (without asking anything)

- repo instructions (the agent's instructions file), `git log --oneline -15`, the code and tests the task touches, the documentation of the topic.
- What already exists: helper, screen, route, open issue or PR, open source project.
- Anything the code or the docs already settle never becomes a question.

## 2. Note the level, then follow `design.md`

Two measures: **clarity** (what is still missing to know what to build) and **complexity** (files
and systems touched, architecture choices, hard-to-undo action). The level follows the higher
of the two.

| Level | Example | Questions |
|--------|---------|-----------|
| 0 trivial and clear | rename a label, change a value, bug with an obvious cause | none, only the recap |
| 1 simple | small addition in 1-2 files, one open choice | 1 round, 1 or 2 questions |
| 2 medium | several files or screens, edge cases to settle, several open choices | 2 to 4 rounds, one "Is this right?" |
| 3 complex or vague | new project, architecture, several systems, idea still vague | `design.md` in full: sieve if vague, design document |

In doubt between two levels, take the lower one: go up a level if an answer reveals more
complexity.

Then read `~/.local/share/agentkit/skills/scope/design.md` and ask the questions according to the level, all through
the question tool.

## 3. Recap and green light

Levels 0 to 2: once the rounds of `design.md` are over, last question, still through the question tool:
the recap in 3 to 5 lines, then "Shall I go with this?".

- what will be done;
- what is out of scope;
- how to test it (gesture, command, screen);
- a structuring choice taken by default, if there is one;
- the level retained, so the user can correct it.

Options: "Yes, go ahead (Recommended)", "No, let me correct" and "Ask me more questions" (goes up a
level, new round of `design.md` on what remains vague). A correction relaunches a short round on the
corrected point only, then a new recap.

Level 3: the recap is the short summary of the design document, and its "Do we go with this?" counts as the go.

## 4. After the go

- No more questions until the verified result (`autonomy.md`). An unforeseen choice along the way: the simplest
  default, written in the PR description or in the report.
- Stop only for an unauthorized irreversible action or an impossible access.
- Routing per `agents.md` and the delivery rule: worktree, tests, review before merging; level 3: agent `agentkit:planner` first, then the task list copied from its plan (`task-list.md`).
- User feedback on the result: handle it on the same branch without asking again. New round
  only if the feedback changes the need.
