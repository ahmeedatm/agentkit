# agentkit-tasks

Orca plugin: the task list of the agent in the displayed workspace, in the right sidebar, whatever the agent (OpenCode, Grok or another).

- Source: agentkit's neutral log, `~/.local/state/agentkit/tasks/<session>.json` (`$XDG_STATE_HOME` respected). The plugin never writes it.
- Choice of log: `agents.list` gives the sessions of the displayed workspace; the most recently modified log among them. No session with a log: "No tasks" (never another workspace's log).
- Refresh: worker timer (3 s); the `agent.tool.after` hook on top.
- Panel: tasks ordered by number ("2." then "2.1"), status, blocked task highlighted, k/N counter. No tokens (the log carries none).
- Heartbeat: the worker writes `~/.local/state/agentkit/agentkit-tasks-active` (`{pid, ts}`, every minute). The agent's built-in panel no longer opens by itself under Orca while this file is less than 10 minutes old; `/task-panel` still opens it.
- Access requested: `workspace:read`, `agent:read`, `trusted-worker` execution (Node process with the user's rights: reads the log and writes the heartbeat).

```sh
orca plugin validate . && orca plugin test . && orca plugin check .
```
