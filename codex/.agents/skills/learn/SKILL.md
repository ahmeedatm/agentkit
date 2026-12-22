---
name: learn
description: >-
  Single entry point to learn from mistakes, by folding the lesson into the
  existing rules instead of stacking it. CORRECTION: the user corrects a
  behavior ("next time…", "don't do that again…", "rule for this agent…", or in
  French « la prochaine fois… », « ne refais plus… », « règle pour tel agent… »)
  → the targeted rule is rewritten, merged or deleted, a line added only if
  nothing covers it. SESSION: retro of a session, the current one or a past one
  ("do a retro", "what could we improve", "why did you fail", "I had to correct
  you", "you waste time searching", « fais une retro », « j'ai dû te corriger »)
  → environment fixes (rules, skills, hooks, workflows) ranked by severity,
  applied only after agreement. JOURNAL: review of the skills friction journal
  ("reread the journal", « relis le journal », weekly review): proposals only,
  Markdown report. TIDY: a rules file is too long or contradicts itself ("clean
  up my rules", « fais le ménage dans mes règles ») → a merge and deletion pass.
---
# /agentkit:learn: learning from mistakes without stacking

Choose the scope from the request. With no hint: CORRECTION if the user has just corrected you,
otherwise SESSION.

Answer in the user's language.

## Where to write a lesson

First read `<private>/settings/learn.md` if it exists (`<private>`: `$AGENTKIT_CONFIG`, else `~/.config/agentkit`): it overrides the locations below.

- **General behavior** → the rule in `~/.local/share/agentkit/rules/*/*.md` that covers the topic (agentkit
  syncs it to the other machines). None fits: `corrections.md` if it exists.
- **Durable fact** (device, project, path) → the documentation of the repo concerned, per its `CLAUDE.md`.
- **Mechanical error** (fixed pattern, forbidden command, path) → hook or script, not a lesson.
- Never in the automatic memory (`~/.claude/projects/*/memory`, `MEMORY.md`).

## Fold in, don't stack (CRITICAL)

Before writing, read the targeted file in full and put each close rule in one of these cases:

1. **Same idea** → rewrite that rule so it also covers the new case. No 2nd line.
2. **Contradicted** by the correction → replace it. The most recent correction wins.
3. **Stale** (tool removed, path gone, instruction replaced, already enforced by a hook) →
   delete it.
4. **More general** than the new lesson and already covers it → add nothing; if it was
   broken, make it more precise or move it up.

Add a line only if no case applies. One rule = imperative, ≤ 140 characters,
with its short "Why" if the file carries them. Written in the file's language. Never a secret.
The file should end up shorter or the same length as often as possible: `rules/*/*.md`
is loaded on every message.

## CORRECTION

1. Identify the target (1 question only if really ambiguous).
2. Apply "Fold in, don't stack".
3. Report: file touched, and for each line `before → after` (or `deleted`, `added`).
   No prior approval: the user's correction is the agreement.

## SESSION

Full method (where to look, candidate families, guard rails): `~/.local/share/agentkit/skills/learn/session.md`.

1. Session: the one designated (id, date, topic), otherwise the current one = the most recent `.jsonl` of
   `~/.claude/projects/<project-folder>/`. Past session: `ls -t ~/.claude/projects/*/*.jsonl`,
   confirm by quoting its first message.
2. Dispatch the agent `agentkit:session-analyst` on the transcript.
3. Present the candidates by severity (CRITICAL, HIGH, MEDIUM), 3 lines each: what
   happened (quote), exact fix (line to rewrite, delete or add), cost in context.
   End with what yielded nothing.
4. Apply candidate by candidate after agreement, with "Fold in, don't stack".

## TIDY

1. Designated file, otherwise `~/.local/share/agentkit/rules/*/*.md` from longest to shortest.
2. Spot duplicates, contradictions and stale rules (check that a cited tool, path or skill
   still exists with `ls` or `grep`).
3. Propose the merges and deletions, `before → after`, then apply after agreement.

## JOURNAL

End of a skill run: an action was repeated or got stuck → `skill-journal "<skill>" "<friction>"` (one line, no secret).
Journal: `${XDG_STATE_HOME:-~/.local/state}/agentkit/journal-skills.md`, lines `- date | skill | friction`.

1. Read the lines given by the instruction (otherwise the whole journal), group by skill and by recurring friction.
2. Per group: exact fix (rule or skill to rewrite, `before → after`, "Fold in, don't stack"), or "nothing to do".
3. Markdown report only, ranked by severity. No rule changed without agreement (`review-journal.sh` launches this scope).
