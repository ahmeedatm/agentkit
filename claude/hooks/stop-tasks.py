#!/usr/bin/env python3
"""Stop hook: blocks the stop once if open tasks remain in the session's list (the host's native list, else the task log).

Blocked (metadata.blocked) or done: does not hold. Fails open: any error, list missing or empty,
stop already in progress, subagent or session end (not an end of turn) → silent exit 0.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402
from task_log import read, is_open  # noqa: E402


def main() -> int:
    try:
        entry = host.read(sys.stdin)
        if entry["stop_in_progress"] or entry["subagent"] or not entry["end_of_turn"]:
            return 0
        if host.adapter(entry["host"]).get("tasks") is False:
            return 0
        open_tasks = [t for t in read(entry["session"]) if is_open(t)]
        if not open_tasks:
            return 0
        task_list = "\n".join(f"#{t.get('id')} {t.get('subject', '')}" for t in open_tasks)
        block = (host.adapter(entry["host"]).get("instructions") or {}).get("tasks_block", "")
        reason = (f"The task list still has {len(open_tasks)} open task(s). Keep going, or mark them "
                  f"blocked ({block}):\n{task_list}")
        host.emit({"decision": "block_stop", "reason": reason}, entry, ensure_ascii=False)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
