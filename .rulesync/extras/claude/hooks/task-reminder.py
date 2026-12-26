#!/usr/bin/env python3
"""UserPromptSubmit and PostToolUse hooks of the native task list (the host's task tools).

- User message: sets the dated landmark of the request (read by require-tasks.py); without an open task,
  START_REMINDER before the first tool.
- After a task tool call (family `task`): records it in the task log (task_log), then, if it changes the [k/N] counter: displays it. Orca: comment on the worktree card
  (`bin/ide state`).
- Upkeep: list open with no task tool call for THRESHOLD tool calls, then every STEP_INTERVAL: non-blocking
  reminder (the denial of a call without a task is in require-tasks.py).
Subagents, headless sessions and kill switch ignored (native_list.exempt). Fails open: any error
→ silent exit 0.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402
from task_log import apply_event, counter, read, is_open  # noqa: E402
from native_list import state, exempt, identifier  # noqa: E402

THRESHOLD = 12
STEP_INTERVAL = 20
REMINDER = ("[tasks] {n} tool calls without a list update. Update it with {updated}, in the same message as the next call: "
            "completed for what is finished and verified, in_progress for the current step, {create} for what "
            "gets added (rule task-list). If the current task holds several actions, split it into numbered "
            "sub-steps (\"3. Fix\", then \"3.1 …\", \"3.2 …\").")
START_REMINDER = ("[tasks] Before the first tool: create at least one task with {create}{load}. "
                  "Every request that uses a tool has at least one task, even for a single "
                  "step; without a tool, no task (rule task-list). A tool run without a task is denied.")


def words(entry: dict) -> dict:
    """Instructions of the host's adapter; the create and update tool names without backticks."""
    c = host.adapter(entry["host"]).get("instructions") or {}
    bare = {k: str(v).replace("`", "") for k, v in c.items()}
    return {"create": bare.get("create_tasks", ""), "updated": bare.get("tasks_update", ""),
            "load": " (deferred tools: %s)" % c["load_tasks"] if c.get("load_tasks") else ""}


def should_remind(calls: int) -> bool:
    return calls >= THRESHOLD and (calls - THRESHOLD) % STEP_INTERVAL == 0


def note(text: str, entry: dict, event: str = "after_tool") -> None:
    host.emit({"note": text, "event": event}, entry, ensure_ascii=False)


def orca_card(line: str) -> None:
    """`ide state` recognizes Orca (ORCA_* variable) and does nothing elsewhere. Error: on stderr, never blocking."""
    ide = Path(__file__).resolve().parent.parent / "bin" / "ide"
    try:
        r = subprocess.run([sys.executable, str(ide), "state", line], capture_output=True, text=True, timeout=15)
        if r.returncode != 0:
            print(f"orca: failed ({r.returncode}) {(r.stderr or r.stdout).strip()}", file=sys.stderr)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"orca: {e}", file=sys.stderr)


def main() -> int:
    try:
        entry = host.read(sys.stdin)
        if exempt(entry) or host.adapter(entry["host"]).get("tasks") is False:
            return 0
        sid = entry["session"]
        if entry["family"] == "task" and entry["event"] != "prompt":
            apply_event(sid, entry)   # the log mirrors the call; the native list, when it exists, stays the source
        tasks = read(sid)
        ident = identifier(sid)
        if entry["event"] == "prompt":
            if ident:
                landmark = state() / f"{ident}.landmark"
                landmark.parent.mkdir(parents=True, exist_ok=True)
                landmark.write_text(repr(time.time()), encoding="utf-8")
            if not any(is_open(t) for t in tasks):
                note(START_REMINDER.format(**words(entry)), entry, "prompt")
            return 0
        if entry["family"] == "task":
            if ident:
                (state() / f"{ident}.reminder").unlink(missing_ok=True)
            line = counter(tasks)
            dernier = state() / f"{ident or 'default'}.counter"
            try:
                unchanged = dernier.read_text(encoding="utf-8") == line
            except OSError:
                unchanged = line == ""  # nothing announced and nothing to announce
            if unchanged:
                return 0
            dernier.parent.mkdir(parents=True, exist_ok=True)
            dernier.write_text(line, encoding="utf-8")
            orca_card(line)
            return 0
        if not ident:
            return 0
        file = state() / f"{ident}.reminder"
        if not any(is_open(t) for t in tasks):
            file.unlink(missing_ok=True)
            return 0
        try:
            calls = int(file.read_text(encoding="utf-8")) + 1
        except (OSError, ValueError):
            calls = 1
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(str(calls), encoding="utf-8")
        if should_remind(calls):
            note(REMINDER.format(n=calls, **words(entry)), entry)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
