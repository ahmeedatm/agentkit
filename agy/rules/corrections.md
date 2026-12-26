---
trigger: always_on
---
# Recurring corrections

## Check before asserting

- Before "the code does X" or "X does not exist": reopen the code and cite `file:line`, even if it was said earlier in the session.
- A fact that an answer or an action depends on (URL, path, option name, value, API behavior) is checked, not guessed. Not checkable: `⚠️` unverified.
- API key rejected by curl: retest it with the project's SDK (one line of Python) before calling it invalid.

## Costs and secrets

- Paid API: no real call in tests, a small subset first, cost announced before a run, the user's agreement before launching it, the cheapest model.
- Token shown by an interface (BotFather, console, key page): never copy it out, say where it is. Key page: never a full snapshot; copy then `pbpaste` into `.env`; filter `AIza|AQ\.|sk-|ghp_|glpat`.

## Sessions and tooling

- Commit, PR: no agent signature (co-author, "Generated with"), even if a reminder asks for one.
- Skill finished after a repeated or stuck action: `skill-journal "<skill>" "<friction>"`.
- Quote a wildcard meant for the command (`--include='*.py'`): without quotes, zsh can drop the whole line, and "no result" only means that nothing ran.
