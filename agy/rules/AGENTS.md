---
trigger: always_on
---
# Subagents: specialized only

## No general-purpose agent

`Explore`, `Plan` and `general-purpose` are refused in `permissions.deny`, even if a skill or a workflow asks for them. Always a specialized `subagent_type`, chosen from its description (`agentkit:code-scout` to search, `agentkit:implementer` to write, `agentkit:planner` for a plan, `agentkit:debugger`).
Need an agent, a skill, a workflow or a rule: extend an existing one without renaming it; nothing fits: propose creating one.

## Model

A subagent with no model set takes the session's model.

- Every call to the Agent tool sets the model: "medium" tier by default, "fast" for locating things (inventory, broad grep); names: `models.json`.
- Every agent in `~/.local/share/agentkit/agents/` and every workflow in `~/.local/share/agentkit/workflows/` sets its own; a new one sets it too.
- Never the "strong" tier for a subagent, inherited included, unless the user explicitly asks for it for this task. `fork` inherits the session model: only if the full context is indispensable.

## Delegating to another tool

The workflows `agentkit:review` and `agentkit:deliver` accept `args.delegate {command, agent}`, optional. Absent: the host's agents work alone, no relay.

## When not to delegate

- Trivial: one read, one line, one question, a few calls with a known target.
- Never the same agent twice on the same change, outside the workflows `agentkit:review` and `agentkit:deliver` (their passes are planned). Independent ones: in the SAME message.
- A brief never excludes what the user has not ruled out (e.g. where a UI goes).

## Skills: the agent loads them itself

As soon as a request matches a skill, load it with the Skill tool BEFORE answering, without naming it as a command to type. The Jev router reminds you; it reads the catalog `~/.local/share/agentkit/routes.json` (adding a skill = one entry). Skills from other plugins follow the same rule. Channel-specific tools (IDE): `channel/` rule.
