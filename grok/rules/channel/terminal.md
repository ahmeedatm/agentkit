# Terminal channel

No IDE detected: bare terminal, cron or another tool.

| Verb | Command |
|---|---|
| session | `bin/ide session` creates the worktree with git, returns its path and code 3: open a session inside it |
| open | `bin/ide open <url>` (`open` on Mac, `xdg-open` elsewhere) |
| drive | no built-in browser: Playwright only if the task asks for it |
| wait | `scripts/wait-until.sh` |
| card state | no card: `bin/ide state` says so, code 0 |
| tidy | `bin/ide clean <path>` (deferred deletion, never the current worktree) |

## Pitfalls

- Code 3 from `ide session`: the worktree exists, this is not a creation failure.
- The default browser opens here: that is normal outside an IDE.
