# Scope, questions and design: from the idea to the design document

Read by `SKILL.md` (step 2). Former design skill.

Merge of two sources: `/office-hours` from gstack (garrytan/gstack, MIT) to put a vague idea
through the sieve, and `brainstorming` from superpowers (obra/superpowers, MIT, Jesse Vincent) for the design
conversation. Binaries, telemetry, "YC" profile, visual companion and `docs/superpowers/` paths removed.
Free-form questions replaced by the question tool, and number of questions dosed by the level of the
task.

## Level: how many questions

The level comes from `SKILL.md` step 2. Project idea launched on its own: note it after step 1, with the same
scale: clarity and complexity,
the higher of the two, the lower when in doubt. The more trivial and clear, the fewer questions.

- **0 trivial and clear**: no round. Go to the recap (`SKILL.md` step 3).
- **1 simple**: one round, 1 or 2 questions, only those whose answer changes the result. No
  sieve, no "Is this right?", no document.
- **2 medium**: step 3 in 2 to 4 rounds, a single "Is this right?" at the end. No sieve; no
  document unless the user asks for it.
- **3 complex or vague**: the whole skill. Sieve (step 2) if the idea is vague, rounds until you can
  predict their answers, document and builder's check.

An answer reveals more complexity than expected: go up a level and say so in one line. The user
chooses "Ask me more questions": same thing. Never go down along the way without them saying so.

## Hard gate

Nothing gets built before the user approves the full description, in the chat: a short summary and
its questions. The design document serves the agent; the user does not have to read it. Building = writing product code, scaffolding, installing a
dependency, creating a project, launching an implementation skill or workflow. Reading and exploring remain allowed.

Two exceptions: the user chooses "Start without questions" (the skill stops, state in one line the structuring
choice taken: platform, language), or they accept a spike (step 3).

## How to ask questions (CRITICAL)

Every question goes through the question tool. Never a free-form question written in the chat: the user narrows down
their need by choosing, and keeps the "Other" field to answer in their own words.

- Rounds of 1 to 4 questions. Each round takes the previous answers into account; as many rounds as needed.
- 2 to 4 options per question, truly different (not three shades of the same idea). Your best
  guess first, with "(Recommended)" at the end of the label.
- The options come from what you have read (code, repo, notes, landscape: open source, known products) and from your
  guesses. The `description` of each option says what it implies or costs.
- Short `header` (12 characters max), words of the trade or of the interface, not the internal names of the code.
- Several answers possible (goals, platforms, edge cases): `multiSelect: true`.
- A visible choice (layout, two screen structures, diagram): a `preview` on each option.
- Vague answer, or an "Other" that recites the convention ("scalable", "clean"): a more precise follow-up
  round, once, then once more.

## 1. Context (without asking anything)

- Read the instructions of the repo concerned, `git log --oneline -30`, the code touched, and what already exists on
  the topic (stack folder, open issue, existing note, `docs/specs/`).
  What is written never becomes a question again.
- Write in one sentence what they probably want, with a confidence in % (below 70%, what is missing).
  The rounds serve to raise that figure.
- Everything that matters is already in the request: this is no work for this skill, do it.
- Level 1 or 2 that adds a tool, a service or a dependency: short landscape pass (step 2,
  "The landscape") before step 3, and its table feeds the question options.

Then choose the path by level: 3 and idea still vague (you do not know whether it is worth it,
nor what to do): step 2, then 3; otherwise step 3 directly, with the level's number of rounds.

From level 2 on, the first round contains, in its first question, an option "Start without questions".

## 2. The sieve (level 3 and vague idea only)

First question: "What are you aiming for with this?", options: tool for you or your team, client or paid
project, learning, fun. Client or paid = Demanding mode; the rest = Builder mode.

**Demanding mode.** These questions, in rounds, each time with your guess as the recommended option.
Skip those already answered. No product yet: Q1 to Q3. Already some users: Q2, Q4, Q5.
Pure tooling: Q2 and Q4.
1. What is the strongest proof that someone would be bothered if this disappeared tomorrow?
2. What does the person do today instead, and how much does it cost them?
3. Who exactly? A named human, their role, what they gain or risk.
4. What is the smallest version they would use (or pay for) this week?
5. Have you watched them do it without helping? What surprised you?
6. In 3 years, will it be more indispensable or less?

Take a position on each answer in the chat, in one line, and say which proof would change
your mind. Forbidden: "interesting approach", "you could consider…". If they grow impatient: one
last round with the 2 most critical questions, then what comes next.

**Builder mode.** Same rounds, enthusiastic tone, options drawn from what you imagine: what
does the coolest version look like? the shortest path to something usable? what
is the closest thing that exists? the version 10 times better?

In both modes, if their choices follow convention rather than desire, follow up: "If you did not have
to justify it to anyone, what would you want?", with 2 or 3 sharper options.

**The landscape (state of the art).** See how the problem is already solved elsewhere before proposing
an approach.

- *Depth* (state it in one line when starting): full pass here, at level 3 (~20 min); short
  pass (~5 min, open source only, no subagent) at levels 1 and 2 when the task adds a
  tool, a service or a dependency (step 1).
- *Open source*: with generic words (never the project's name):
  `gh search repos … --sort stars`, awesome-selfhosted, Docker images, PyPI and npm.
- *Known products*, paid ones included: how the apps and services of the field solve the same
  problem (product page, documentation, comparison article). A product you will not adopt
  still gives an idea to take.
- Full pass: one subagent per source (open source, products), launched together, at the "fast" tier,
  10 searches at most each, report of 15 lines at most, each link copied from the page read.
- Return in the chat a short table, one line per solution (6 at most): name with its link (taken
  from the source, never guessed), what it does well, what you take from it or why you rule it out. Then
  3 lines: what everyone does, what is recent, why the obvious could be wrong
  here. A real discovery is written "EUREKA: …".
- Topic with a screen: this table covers the functional side; the interface state of the art is added at
  "Show rather than describe".

**The premises.** Is this the right problem? What happens if nothing is done? Which tool already
installed (services in place, skills) solves part of it? One question per premise (rounds of 4 at most),
options "Agreed (Recommended)", "Disagree", and a corrected variant if you see one.
Loop back as long as they disagree. "As you like" in "Other" is a delegation, not an
agreement: ask the question again with 2 concrete options.

**The approaches.** 2 or 3, including a "minimal" one (adopt as is) and an "ideal" one. Ask them in one
question: one option per approach, the `description` gives effort S/M/L/XL, risk, what it takes from the
landscape and what it costs; the recommended one first. Nothing else before their choice.

Approach chosen. If the infra repo's factory can do it alone: write the document (step 5, "Decision"
part only) and propose a `ronde` issue (the round's robot codes it; `veille` = simple note), without creating it. Otherwise, step 3 on the
chosen approach.

## 3. Narrow down the need

Start from a real moment: "In which situation would this serve you?", with as options 2 to 4 scenarios
you guess. Then rounds on the ground to cover, without reciting it as a list (skip what
step 2 already settled): what it is, what success looks like, goals, non-goals,
anti-goals (what would be a failure even if it works), what they have seen elsewhere, the details they
care about. For a coding task: for whom, which screen or which command, which gesture or which
input; edge cases (empty, error, offline or unreachable service, very large volume, first
launch); target platforms (Mac, Windows, mobile, server, browser); what is out of scope;
how the user will know it succeeded. At levels 1 and 2, only what changes the result.

- How it is made: early on, a question with options on the choices they want to make themselves (platform,
  language, libraries) and those they leave to you. What they leave to you: a sensible default, said plainly,
  noted as your choice. Existing project: start from what it already uses.
- Product layers: when a round is about needs, strategy, conceptual model or
  user journey, read the sub-guides of the `product` skill if it is installed; the questions and the
  document stay here.
- Scouting: when looking would help (code, files, web), propose it as an option ("Go look at <what you
  are looking for> (Recommended)" / "No need").
- Think wide in private: several ideas, throw out the weak ones and those that contradict their why;
  only the good ones become options.

Show rather than describe, when it helps: `preview` on options for a small visual;
variants to choose from for an interface, a diagram or a journey in the chat, then the question with options on what they saw.

Spike: a throwaway trial is often the cheapest way to learn what they want. Propose it as an
option when it helps. No tests or almost none, no plan, no review; it stays marked as throwaway,
and keeping it is a new request that goes back through the hard gate.

**Replay as you go** (level 3; at level 2, only once at the end). As soon as a part is
understood, describe it again as trees: a note in `docs/specs/` with one mermaid diagram per part (what the thing contains, each journey or process), each
leaf fine enough to be verified (where the brick comes from, what it does). Same colors, same
legend and same `init` as the trees already written (start black, step white, choice blue,
new purple, merge orange, end green, stop yellow, non-compliant red, loop dotted grey),
"my guess" on what you are guessing. Check the rendering (`npx -y @mermaid-js/mermaid-cli@11.4.2`),
commit, give the path of the note, and say in the chat only what moved. Then the question tool: "Is this right?",
options "Yes, that's it (Recommended)" and "No, let me correct" (or the two shakiest guesses
as options). A correction relaunches a round on the corrected point only.

End of the rounds when you can predict their next three answers; if several rounds do not get
there, say so.

## 4. End of the rounds

- Levels 1 and 2: go to the recap and the go (`SKILL.md` step 3).
- Level 3: document written (step 5), then a plan.

If it grows along the way: stop, say so, go up a level. Several independent projects: say
so, have them choose the order through options, design them one by one.

## 5. The document

A single document, that a good builder of the field could plan from without coming back to the user. A
decision record, not a transcript.
- **Decision** (if step 2 took place): problem, status quo, for whom, validated premises, approach
  chosen and why not the others, success criterion, the first move (a verifiable action).
- **Design**: intent and why; goals, non-goals, anti-goals; constraints; the
  parts of the how that the user settled, as they settled them; what is left to the
  builder; out of scope; open questions.

Where: in a repo, `docs/specs/YYYY-MM-DD-<topic>-design.md`, committed on the working branch;
without a repo, in `docs/specs/` of the current folder.

Builder's check (Design part present): before showing it, launch a fresh subagent
("medium" tier) with this brief:

```
You are an experienced <trade, e.g. "software engineer">. You are handed a design document to
draw a build plan from it. You will not be able to talk to its author.
Read <path of the document>.
Return only the questions you would still need to plan well: the places where you
would have to guess and where a wrong guess would matter. For each, the question and how the
answer changes the plan, ranked by importance. Ignore what the document leaves to the builder,
what you can settle yourself and the form. If nothing important is left, answer
"nothing important".
```

Warn the user that a reviewer reads the document first and that you may come back once.
Sort its questions into three piles:
- already answered (conversation, project): put the answer in the document;
- minor (a sensible builder would settle it without changing the result): settle it, mark "my choice";
- for the user (only they can answer and it changes the result): a single round of questions (question tool), the most
  important first.

Update the document, then give its short summary in the chat, with the list of choices you made, and one
last question: "Do we go with this?", options "Yes, go ahead (Recommended)" and "No, let me correct".
That is the only round of questions the check produces.

## 6. After the agreement

Design approved: the plan. Agent `agentkit:planner` (step-by-step plan, files, risks, tests), then the path
of `agents.md`: worktree, tests, `agentkit:deliver` workflow for 3 files or more. No more questions until the
verified result (`autonomy.md`).

## Light ideas (optional, never a mandatory step)

- Cut what is not requested before proposing (YAGNI).
- Level 3: show the design in short blocks and ask "Is this right?" block by block, rather than one
  final document all at once.
- Before the builder's check: reread the document quickly (empty zones, contradictions between
  sections, ambiguous requirement).
- A goal covering two independent topics: propose splitting it into two designs.

## Warning signs

| Thought | Reality |
|--------|---------|
| "I'll just ask the question in the chat" | Every question goes through the question tool. |
| "I'll put generic options" | The options come from what you read and guessed; otherwise they cannot decide. |
| "I'll fill in with sensible defaults" | Fine, but say them. A default never heard cannot be refused. |
| "I'll explain the method first" | Launch the round. The method shows by itself. |
| "They said \"ok\"" | A delegation is not an agreement, and the agreement covers only what was shown. |
| "The spike works, I'll build on it" | Keeping it is a new request. Back to the hard gate. |
