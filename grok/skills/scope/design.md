# Scope, questions and design: from the idea to the design document

Read by `SKILL.md` (step 2). Sieve adapted from `/office-hours` (garrytan/gstack, MIT), design conversation from
`brainstorming` (obra/superpowers, MIT, Jesse Vincent).

## Level: how many questions

The level comes from `SKILL.md` step 2 (a project idea launched on its own: note it after step 1, same scale).

- **0 trivial and clear**: no round, go to the recap.
- **1 simple**: one round, 1 or 2 questions, only those whose answer changes the result.
- **2 medium**: 2 to 4 rounds, a single "Is this right?" at the end, no document unless asked.
- **3 complex or vague**: sieve if the idea is vague, rounds until you can predict their answers, document and builder's check.

An answer reveals more complexity: go up a level and say so in one line. Never go down without them saying so.

## Hard gate

Nothing gets built before the user approves the description in the chat (short summary and its questions). Building =
product code, scaffolding, a dependency, a new project, an implementation skill or workflow; reading stays allowed.
Exceptions: they choose "Start without questions" (state the structuring choice in one line), or they accept a throwaway
spike (keeping it is a new request).

## How to ask

- Every question through the question tool, never free-form in the chat. Rounds of 1 to 4 questions, each one built on
  the previous answers.
- 2 to 4 truly different options, drawn from what you read (code, notes, landscape) and from your guesses; your best guess
  first with "(Recommended)". Short `header` in the words of the trade, not the code's internal names.
- `multiSelect: true` when several answers fit; a `preview` on each option for a visible choice.
- From level 2 on, the first question carries an option "Start without questions".
- Vague answer or an "Other" that recites the convention ("scalable", "clean"): a sharper follow-up round.

## 1. Context, without asking

Read the repo's instructions, `git log --oneline -30`, the code touched and what exists on the topic. What is written
never becomes a question. Write in one sentence what they probably want, with a confidence in %. Level 1 or 2 that adds
a tool, a service or a dependency: short landscape pass first.

## 2. The sieve (level 3 and vague idea only)

First question: "What are you aiming for with this?": tool for you or your team, client or paid project, learning, fun.

- **Client or paid (demanding).** In rounds, your guess as the recommended option, skip what is answered. No product yet:
  1 to 3; users already: 2, 4, 5; pure tooling: 2 and 4.
  1. The strongest proof that someone would be bothered if this disappeared tomorrow?
  2. What do they do today instead, and what does it cost them?
  3. Who exactly: a named human, their role, what they gain or risk?
  4. The smallest version they would use (or pay for) this week?
  5. Have you watched them do it without helping? What surprised you?
  Take a position on each answer in one line and say which proof would change your mind.
- **Otherwise (builder).** Same rounds, options from what you imagine: the coolest version, the shortest path to
  something usable, the closest thing that exists, the version 10 times better.

Choices that follow convention rather than desire: "If you did not have to justify it to anyone, what would you want?"

**Landscape.** Before proposing an approach: open source with generic words (`gh search repos … --sort stars`,
awesome-selfhosted, PyPI, npm) and known products, paid ones included. Level 3: one fast-tier subagent per source, 10
searches each. Return a table of 6 lines at most (name with the link read, what it does well, what you take or why you
rule it out), then what everyone does and why the obvious could be wrong here.

**Premises.** Right problem? What if nothing is done? Which installed tool already solves part of it? One question per
premise. "As you like" is a delegation, not an agreement: ask again with 2 concrete options.

**Approaches.** 2 or 3 in one question, a minimal one and an ideal one, each `description` with effort S/M/L/XL, risk and
cost. Nothing else before their choice.

## 3. Narrow down the need

Start from a real moment ("In which situation would this serve you?", 2 to 4 guessed scenarios), then only what changes
the result: success criterion, non-goals, edge cases, platforms, out of scope. Early on, one question on the choices they
want to make themselves (platform, language, libraries); what they leave to you gets a sensible default, said plainly.
End of the rounds when you can predict their next three answers.

## 4. The document (level 3)

A decision record a good builder could plan from without coming back to the user: problem, for whom, validated premises,
chosen approach and why not the others, success criterion, first move; goals, non-goals, constraints, what the user
settled, what is left to the builder, open questions. Where: `docs/specs/YYYY-MM-DD-<topic>-design.md`, unless
`settings/scope.md` says otherwise.

Builder's check: a fresh "medium" subagent reads the document as an experienced builder who cannot talk to the author,
and returns only the questions where a wrong guess would matter, ranked. Already answered: put it in the document; minor:
settle it, mark "my choice"; for the user: a single round of questions. Then the short summary in the chat, the choices you
made, and "Do we go with this?".

## 5. After the agreement

Agent `agentkit:planner`, then the path of `agents.md` (worktree, tests, `agentkit:deliver` for 3 files or more). No more
questions until the verified result (`autonomy.md`).
