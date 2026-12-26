---
on-demand: Before waiting for a CI, a deployment, a long run: wait-until.sh, Monitor, exit codes
---
# Waiting for a result (CI, deployment, long run)

A background wait must always end on its own, with a clear state. Otherwise the agent stays stuck
until the task timeout (30 min for Monitor) without knowing anything.

## Causes seen in sessions

- `while true` with no output, or with an output that never comes.
- Swallowed error: `2>/dev/null`, `except: print('unknown')`. A missing token, a binary off the PATH
  or a wrong host becomes "not finished yet", forever.
- No time limit.
- Fixed pause (`sleep 598; tail log`): it lasts the full time even when the result came after 1 minute.

## Rule

Every wait goes through `${CLAUDE_PLUGIN_ROOT}/scripts/wait-until.sh` (a hook refuses other background loops, and
a pause of 60 s or more on the command line itself). The hook does not look for a pause inside a loop, a subshell,
a container or another shell (`sh -c`, `ssh`): the rule holds there too.

```bash
${CLAUDE_PLUGIN_ROOT}/scripts/wait-until.sh --timeout 3600 --interval 30 -- <check>
```

The check returns: `0` done, `1` in progress, `2` error. Three errors in a row stop the wait
with the message. Delay exceeded: exit `124`. Every state change is displayed.

- In the foreground, `--timeout` ≤ 540: the Bash tool cuts off at 600 s (exit 143). Longer: in the background.
- Launch with `Bash` `run_in_background: true` (one notification at the end) or `Monitor`
  (one event per state change). The script's `--timeout` stays below the tool's.
- Test the check once in the foreground before launching it in the background.
- Short UI pause: the channel's UI wait (`channel/` rule), never `wait-until.sh -- sh -c 'exit 1'` (a disguised sleep).
- Never `pgrep -f` in the check: it matches its own line. Waiting for a PID: `! kill -0 <pid>` (hook).
- A hand-written check never hides an error: it exits with `2`.
- Never a pipe after `wait-until.sh` (`| tail`): the exit code becomes the pipe's. Rerun the check before acting.
- Exit `124` or `2`: read the message, fix or relaunch. Do not rearm blindly.
