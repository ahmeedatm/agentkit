---
name: debug
description: >-
  Use when you hit a bug, a failing test, a build failure or any unexpected
  behavior while working in the session, before proposing or applying any fix.
  Root cause first, a failing test, one fix, real verification, and a stop after
  3 failed fixes to question the design.
---
# Debugging: the cause before the fix

Answer in the user's language. First read `<private>/settings/debug.md` if it exists (`<private>`: `$AGENTKIT_CONFIG`, else `~/.config/agentkit`): it overrides what follows.

No fix is proposed before the cause is found and shown (line, value, output). Restarting a service that comes back up is not a cause. Then a failing test (or the closest real check) before the fix, a single fix on the cause, and the real output shown. Long or many-layer investigation: hand it to `agentkit:debugger`.

## Three failed fixes: the problem is the design

Count the attempts. After 3 failed fixes (each one reveals a new coupling, needs a large refactor, or moves the symptom), make no 4th attempt: write down what was ruled out and why, then put the design question to the user (`autonomy.md`: an architecture decision is theirs), in 2 options at most.

## Truly no cause

Environment, timeout or external service, after a full investigation: note what was looked at, handle it cleanly (retry, timeout, clear error), and add something to observe it next time.

## Stop signals

From the user, in whatever language: "isn't that happening?", "stop guessing", "are we going in circles?" (French: « ça ne se passe pas ? », « arrête de deviner », « on tourne en rond ? ») mean you assumed without checking: back to the cause.
