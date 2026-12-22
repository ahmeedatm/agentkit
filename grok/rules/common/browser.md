---
on-demand: Before opening a page, a file to fill in or a screenshot (never open, --web)
---
# Browser: always the IDE's

Every page to open for the user or for the agent opens in the built-in browser of the IDE where
the session runs, never in an external browser. The channel (injected at startup, `channel/` rule) says how.

- Open a page: `${CLAUDE_PLUGIN_ROOT}/bin/ide open <url>`. Driving (navigate, snapshot, click,
  screenshot) and UI waiting are in the channel rule.
- Never `open <url>`, nor a command that launches the default browser
  (`gh … --web`, `npm run dev -- --open`, a server that opens a tab): get the URL and pass it to `ide open`.
- File to be filled in by the user: open it in an IDE terminal (see the channel), never `open -e`.
- Placement: in the background, next to what the user is looking at. Never split panes or steal focus.
- If `ide open` returns code 3: follow the message (the channel's tool replaces the command).

Why: the user wants to see the page in the window where they follow the agent, not in another browser.

Checking a page: a text snapshot or a script evaluation. `Read` a PNG screenshot only to judge the visuals (~500 kB of context each).
