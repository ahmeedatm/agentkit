# Where the code comes from

Much of `extensions/` comes from [pi-code](https://github.com/ilovepixelart/pi-code) 1.10.5
(commit `bbc5eef6b86b2ffb5626b097c874653ac665614b`), MIT license: see `LICENSE-pi-code`.

| File | State |
|---|---|
| `tasks.ts`, `statusline.ts`, `internal/tiers.ts`, `mcp/index.ts`, `mcp/timeouts.ts` | written here |
| `subagent/` | `Agent` tool following the rules' schema, model always at the session's provider, no general-purpose agents or memory |
| `skills.ts`, `question.ts`, `plan-mode/`, `internal/claude-tool-names.ts` | tools renamed to `Skill`, `AskUserQuestion`, `ExitPlanMode` |
| `output-styles.ts` | plugin styles named `plugin:style`, as Claude Code records them |
| `hooks/runners.ts` | tells the hooks whether the session has a screen |
| the rest | taken as is |
| removed | memory, /init, /goal, notifications, session titles, statusline, todo, MCP client |

To take an upstream version: compare with the commit above, file by file.
