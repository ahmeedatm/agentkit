---
on-demand: Before writing or running tests, or fixing a bug: red test first, affected tests
---
# Tests

Measurement status: not measured. Inspired by pstack: [tdd skill](https://github.com/cursor/plugins/blob/main/pstack/skills/tdd/SKILL.md),
[sequence-verifiable-units principle](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-sequence-verifiable-units/SKILL.md).

## Bug

- A cheap local test can reproduce the bug: write that test first, see it fail for the right
  reason, commit it before the fix, then fix.
- Expensive, vague or too integrated test (real browser, network, several services): say so, and take the
  executable check closest to the bug (a real command, a test lower in the stack).

## Feature

- No imposed TDD. The proof is the strongest executable check: one test per requested
  behavior, or the real command when it proves better. Never a forced test when a real command
  proves better. No coverage target.
- A new test fails if its behavior breaks: when in doubt, break the code for a second and check
  that it turns red.

## During development

- Only the affected tests (`pytest --testmon`, `vitest related`, the module's test), in parallel
  (`pytest -n auto`), without the slow tests. Full suite, slow ones included, only once before delivering.
- Slow test (real browser, network, real waiting): marked `slow`. Project without that tooling:
  add it on the first pass.
- Integration for what talks to an API, a database or another service. End to end only for a
  critical path of an app with an interface.
- Never "green" without the real output of the command run.
