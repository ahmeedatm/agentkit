---
name: debug
description: >-
  Use when you hit a bug, a failing test, a build failure or any unexpected
  behavior while working in the session, before proposing or applying any fix.
  Enforces root cause first - read the error, reproduce, check recent changes,
  trace the bad value back to its source, one hypothesis at a time - then a
  failing test, one fix, real verification, and a stop after 3 failed fixes to
  question the design.
---
# Debugging: the cause before the fix

Inspired by `systematic-debugging` from superpowers (obra/superpowers, MIT, Jesse Vincent). The four
phases and the three-failures rule are kept; the references to the plugin's other skills are
replaced by the user's tooling (`agentkit:implementer`).

Answer in the user's language.

First read `<private>/settings/debug.md` if it exists (`<private>`: `$AGENTKIT_CONFIG`, else `~/.config/agentkit`): it overrides what follows.

## The law

```
NO FIX WITHOUT INVESTIGATING THE CAUSE FIRST
```

Until phase 1 is done, no fix is proposed. This holds above all when you are in a
hurry, when "a small fix" looks obvious, or when a fix has already failed:
guessing costs more than looking.

## Phase 1: the cause

1. Read the whole error: full trace, warnings, line numbers, paths, codes. It
   often gives the answer.
2. Reproduce: the exact steps, every time? Not reproducible → gather more data
   (`journalctl`, `docker logs`, a large log through `ia-locale`), do not guess.
3. What changed: `git log -10 --stat`, `git diff`, dependencies, config, environment difference
   (Mac / CI).
4. Multi-layer system (CI → build → signing, API → service → database, container → volume):
   before any fix, instrument every boundary (what goes in, what comes out, env variables
   propagated, state), run once, and read WHERE it breaks. Then dig into that layer only.
5. Wrong value deep in the stack: walk back up. What calls it, with which value, and who
   passed it that value? Keep going to the original trigger. If you can no longer walk back by
   hand, put a trace just before the dangerous operation (`console.error(new Error().stack)`,
   `traceback.print_stack()`), with the values at play. Fix at the source, not at the symptom.

Restarting a service that comes back up is not a cause.

## Phase 2: the pattern

1. Find a working example in the same repo (or the reference documentation), and read it whole,
   do not skim.
2. List every difference between what works and what breaks, even those that "cannot
   matter".
3. What the code depends on: settings, config, environment, assumptions.

## Phase 3: one hypothesis at a time

1. Write it down: "I think X is the cause because Y".
2. Test it with the smallest possible change, a single variable.
3. Confirmed → phase 4. Disproved → new hypothesis, without stacking a fix on top.
4. If you do not understand: say so ("I don't understand X"), look it up, do not pretend.

## Phase 4: the fix

1. A failing test that reproduces the bug, before fixing (automated test if the repo has them, otherwise
   a small script). Infra: the proof is a real check (service answering, log).
2. A single fix, on the cause. No "while I'm at it", no refactor slipped in.
3. Verify for real: the test passes, the others too, the symptom is gone. Show the output.
4. Remove the debugging traces you added.
5. It does not work: count the attempts. Fewer than 3 → back to phase 1 with what you just learned.
   3 or more → stop (below).

## Three failed fixes: the problem is the design

Signs: each fix reveals a new coupling elsewhere, each fix requires a large
refactor, each fix creates a symptom elsewhere. This is no longer a wrong hypothesis, it is a
wrong architecture. No 4th attempt: write down what was ruled out and why, then put the design
question to the user (`autonomy.md`: an architecture decision is theirs), in 2 options at most.

## Truly no cause

After a full investigation, if it really is the environment, a timeout or an external service: note
what was looked at, handle it cleanly (retry, timeout, clear error message), add something
to observe it with next time. In most cases, "no cause" means an incomplete investigation.

Time-dependent test: wait for a condition (loop that checks the state, with a cap), never an
arbitrary `sleep`.

## Stop signals

These thoughts mean: stop, back to phase 1.
- "Quick fix now, investigate later."
- "I'll try changing X to see." / "I'll change several things and rerun."
- "I'll skip the test, I'll check by hand."
- "It's surely X." / "I don't understand it all but it should work."
- "One more try" when two have already failed.

And from the user, in whatever language they write: "isn't that happening?", "stop guessing", "are we going in circles?" (French: « ça ne se passe pas ? », « arrête de deviner », « on tourne en rond ? ») mean
you assumed without checking.
