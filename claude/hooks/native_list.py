"""Reading of Claude Code's native task list (TaskCreate and TaskUpdate tools).

A task = one <id>.json file in <CLAUDE_CONFIG_DIR or ~/.claude>/tasks/<list>/.
<list> = $CLAUDE_CODE_TASK_LIST_ID (set by the IDE), else the session id; characters outside [A-Za-z0-9_-] become "-".
Blocked task: metadata.blocked = "reason" (there is no native status for that).
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import host
except ImportError:  # isolated copy of this file: default session variable
    host = None

UNRESTRICTED = "AGENTKIT_TASKS_FREE"


def state() -> Path:
    """State folder of the task hooks (counters, request landmark, `free` kill switch)."""
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "agentkit" / "tasks"


def identifier(session_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", str(session_id or ""))


def headless(env=None, host_name=None) -> bool:
    """Nobody answers: `claude -p` and SDK (entrypoint sdk-cli, sdk-ts, sdk-py)."""
    env = os.environ if env is None else env
    var = ((host.adapter(host_name, env).get("session_variables") or {}).get("headless") if host else None) or "CLAUDE_CODE_ENTRYPOINT"
    return str(env.get(var) or "").startswith("sdk")


def exempt(entry: dict) -> bool:
    """`entry`: normalized entry (host.read) or native Claude payload.
    Subagent, headless session, or kill switch
    (variable AGENTKIT_TASKS_FREE=1, or `free` file in the state folder)."""
    return bool(entry.get("subagent") or entry.get("agent_id")
                or headless(host_name=entry.get("host"))
                or os.environ.get(UNRESTRICTED) == "1"
                or (state() / "free").exists())


def last_change(session_id: str = "") -> float:
    """Date of the last creation or change of a task (deleted ones excluded); 0 without a list."""
    d = folder(session_id)
    if d is None or not d.is_dir():
        return 0.0
    dates = []
    for f in d.glob("*.json"):
        try:
            dates.append(f.stat().st_mtime)
        except OSError:
            continue
    return max(dates, default=0.0)


def folder(session_id: str = "") -> Path | None:
    task_list = (os.environ.get("CLAUDE_CODE_TASK_LIST_ID") or "").strip() or str(session_id or "").strip()
    if not task_list:
        return None
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return base / "tasks" / re.sub(r"[^A-Za-z0-9_-]", "-", task_list)


def load(session_id: str = "") -> list[dict]:
    """Tasks sorted by id; empty list if the folder is missing or unreadable."""
    d = folder(session_id)
    tasks = []
    if d is None or not d.is_dir():
        return tasks
    for f in d.glob("*.json"):
        try:
            t = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(t, dict) and t.get("status") != "deleted":
            tasks.append(t)
    def key(t: dict) -> tuple:
        try:
            return (0, int(str(t.get("id"))), "")
        except ValueError:
            return (1, 0, str(t.get("id")))
    return sorted(tasks, key=key)


def is_blocked(t: dict) -> bool:
    return bool((t.get("metadata") or {}).get("blocked"))


def is_open(t: dict) -> bool:
    """To do or in progress, and not blocked."""
    return t.get("status") != "completed" and not is_blocked(t)


def counter(tasks: list[dict]) -> str:
    """"[k/N] subject" for the 1st open task, "[k/N] blocked: subject" if only blocked ones remain,
    "[N/N] done", or "" if the list is empty."""
    n = len(tasks)
    k = next((i for i, t in enumerate(tasks, 1) if is_open(t)), None)
    if not n:
        return ""
    if k is None:
        b = next((i for i, t in enumerate(tasks, 1) if is_blocked(t) and t.get("status") != "completed"), None)
        if b is not None:
            return f"[{b}/{n}] blocked: {tasks[b - 1].get('subject', '')}"
        return f"[{n}/{n}] done"
    return f"[{k}/{n}] {tasks[k - 1].get('subject', '')}"
