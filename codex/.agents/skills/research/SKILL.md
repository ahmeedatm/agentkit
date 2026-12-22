---
name: research
description: >-
  Use for a deep multi-source research ("research X", "do a research on", « fais
  une recherche sur », compare libs, tech watch, what science says for working
  with AI). Plan approved first, parallel searchers (papers, GitHub, forums,
  blogs), verified citations, note saved to docs/research/.
---
# Research: papers, GitHub, forums and blogs, sourced and filed

Adapted from `deep-research`. Same idea: a coordinator, parallel researchers, a
synthesis. In addition: one researcher per source type, an approved plan, a citation checker,
filing as a note.

You are the coordinator: you plan, you synthesize, you file. You do not search yourself.
Researchers and checker: agent `agentkit:researcher` (fast tier), never `general-purpose`.

Answer and write the note in the user's language.

## 0. What exists

First read `<private>/settings/research.md` if it exists (`<private>`: `$AGENTKIT_CONFIG`, else `~/.config/agentkit`): it overrides the locations below.

```bash
grep -ril "<keyword of the topic>" docs/research/ 2>/dev/null
```

A close note exists: read it, tell the user, start from it (only look for what is missing or has
aged). Folder absent: create it when filing.

## 1. Plan (nothing is searched before the yes)

1. Restate the question in one sentence. An ambiguity that changes the research: ask about it.
2. 3 to 6 independent sub-questions.
3. Per sub-question: the sources targeted. Researchers: 3 to 4 for a medium size, one per useful type.

| Source | Guide | What for |
|---|---|---|
| papers | `sources/papers.md` | what research establishes |
| GitHub | `sources/github.md` | existing tools, real usage, issues |
| forums | `sources/forums.md` | usage feedback, disagreements |
| blogs | `sources/blogs.md` | engineering measurements, state of the art |

4. State the cost: N fast-tier researchers + 1 checker + the session's synthesis, estimated duration.
5. Ask the question (question tool): "Do we launch?" with "Yes" and "I'll correct it". The plan is shown as text just before.

No `yes`: nothing is launched.

## 2. Researchers in parallel

A single message, one `Agent` call per source (`subagent_type: agentkit:researcher`). Wait for all the returns before the synthesis.
Each brief contains, copied not summarized:

- the sub-question(s) of this source, the context and the bounds (period, language);
- the content of the `sources/<source>.md` guide (read it and include it: the agent does not read it on its own);
- the return format: per fact, URL read + word-for-word excerpt + date.

A researcher returns "unreachable source": note it for the synthesis, do not relaunch in a loop.
A critical gap: one single extra wave of researchers, not two.

## 3. Synthesis (you, not a subagent)

You already have the returns: passing them to another agent would lose detail. Write:

- one section per sub-question, each claim followed by its link `[short name](url)` taken from a fact received;
- the disagreements between sources, stated clearly (who says what, with which proof);
- the strength of the evidence: published measurement, preprint, forum opinion;
- what is missing: sub-questions with no fact, unreachable sources.

No claim without a fact behind it. No guessed link.

## 4. Verification (fresh agent)

A new `Agent` call (`agentkit:researcher`), without the research history. Brief: `sources/verifier.md`
plus the draft and the list of facts. On its answer:

- `not found`: the fact is removed, or re-sourced with a page that was read;
- `no source`: the claim is sourced or removed;
- the report keeps two lists: sources cited, sources read.

## 5. Filing

File `docs/research/YYYY-MM-DD-<topic>.md`, unless another location is set in `<private>/settings/research.md`.

```markdown
---
date: YYYY-MM-DD
tags: [research, <topic>, <sources used>]
status: active
description: "<one line: the question and the key answer>"
---

# <Title of the research>

## Question
<the question in one sentence, bounds>

## Short answer
<3 to 5 lines, what to remember>

## <sub-question 1>
<claims with links>

## Disagreements
## Missing sources
<unreachable ones, sub-questions with no fact>

## Sources read
## Sources cited
```

Show the user the path and the "Short answer". Research abandoned before verification: no note written.

## 6. Working with an agent: experiment

The topic is about how to work with an agent (rules, prompts, config, agents): propose
1 to 3 experiments drawn from the sourced principles and follow `experiment.md`. Nothing is applied without the
user's vote. Other topics (choice of library, tech watch): no experiment.

## Guard rails

- Nothing is searched before the `yes` on the plan.
- No paid key (Tavily, Exa, Firecrawl), no real call to a paid API.
- A blocked source is stated in one line; do not work around it.
- Before handing back: stop (task stop tool) every agent still alive.
