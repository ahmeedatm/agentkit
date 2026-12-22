# Milestone 0 (throwaway trial of 2026-12-13)

| Point | Verdict | Consequence |
|---|---|---|
| rulesync 46 produces a complete Claude plugin | partial: the `claudecode-plugin` target writes `agents/`, `skills/`, `hooks/hooks.json`, `workflows/`, `.mcp.json`. No `plugin.json`, output style or rules. It loses `tools:` and `color:` of the agents (an agent's read-only restriction is lost) and rejects two agents with unquoted YAML. | `claude/` = faithful copy made by `tools/generate.py`; rulesync serves agy, OpenCode, Codex |
| `${CLAUDE_PLUGIN_ROOT}` expanded | agents: yes (verified, `claude -p`); skills, hooks: yes (doc); workflows: NO (a workflow's agent receives the raw text) | workflows and callers outside Claude: `~/.local/share/agentkit`; rules: `context.py` replaces the variable |
| automatic update of a marketplace | `autoUpdate` key on the `extraKnownMarketplaces` entry (Claude Code doc, disabled by default). Not verified for real. | `dotfiles` also runs `claude plugin marketplace update agentkit` on every pass (fallback) |
