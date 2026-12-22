#!/usr/bin/env python3
"""PreToolUse hook: denies the tool call while the current request has no task (rule task-list).

"The request has a task" = an open task exists, OR a task was created or changed since the user's last
message (dated landmark set by task-reminder.py at UserPromptSubmit).
List read: the host's native list if it exists, else the task log (task_log.read). Adapter without a task
tool (`"tasks": false`): nothing is denied. Never denied: the tools in the `never_denied` list of the host's adapter (task tools, questions, skill).
Exempt: subagents, headless sessions (entrypoint sdk*), kill switch (native_list.exempt).
Granularity: a new or changed title (absent from the list) is denied when it holds 3 actions or more (`chunks`);
the "[blocked: reason]" marker is not counted. A title resent unchanged passes on the 2nd try (false positive: one action on several objects).
Fails open: any error lets through. Cap: CAP denials per request (a batch of parallel calls uses up
several), then lets through (creation tool absent from the session: never loop).
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402
from task_log import parse_title, last_change, read, is_open  # noqa: E402
from native_list import state, exempt, identifier  # noqa: E402

CHUNK_THRESHOLD = 3
CAP = 10
EXCLUDED = re.compile(r"\([^)]*\)|«[^»]*»|\"[^\"]*\"|`[^`]*`")
# The French connectors are user input (task titles may be written in French).
SEP = re.compile(r"\s*(?:[,;]|\s\+\s|\s&\s|→|\bthen\b|\band\b|\bas well as\b|\bpuis\b|\bet\b|\bainsi que\b)\s*", re.I)


def message(instructions: dict) -> str:
    """Steps to follow, in the tool's words (adapter instructions); the loading step is omitted if empty."""
    steps = [e for e in (instructions.get("load_tasks"),
                          "%s (one task per verifiable step)" % instructions.get("create_tasks", ""),
                          "%s the first one to in_progress" % instructions.get("tasks_update", ""),
                          "retry the denied call") if e]
    return ("[tasks] Denied: this request has no task. Every request that uses a tool has at least one "
            "task, even for a single step (rule task-list). Steps: "
            + "; ".join("%d. %s" % (i, e) for i, e in enumerate(steps, 1)) + ".")


def chunks(title: str) -> list[str]:
    """Actions of a title: split on , ; + & → "then" "and" "as well as", outside parentheses, quotes, code
    and the leading number."""
    t = re.sub(r"^\d+(\.\d+)*[.)]?\s+", "", EXCLUDED.sub(" ", title))
    return [m.strip() for m in SEP.split(t) if m.strip()]


def title_message(pieces: list[str]) -> str:
    return ("[tasks] Denied: this title holds {n} actions ({task_list}). One task = one verifiable result, one "
            "verb. Split it: a parent task \"3. Fix the Watch page\", then \"3.1 Fix the gaps\", "
            "\"3.2 Run the tests\", \"3.3 Capture the after state\", \"3.4 Commit and push\" (rule task-list). "
            "A single action on several objects (\"Delete the caches, cookies and settings\"): resend the same "
            "title unchanged, it will pass on the 2nd try.").format(
                n=len(pieces), task_list="; ".join(f'"{p}"' for p in pieces))


def title_rejected(entry: dict, ident: str, existing_items=()) -> str:
    """Denial message if a sent task title holds 3 actions or more and has not been denied before, else "".
    A title already in the list (`existing_items`, subjects) is not checked: the tool resends it with every send."""
    for t in entry["tasks"]:
        subject = parse_title(t["title"])[0]
        if subject in existing_items:
            continue
        reason = _title_rejected(subject, ident)
        if reason:
            return reason
    return ""


def _title_rejected(subject: str, ident: str) -> str:
    pieces = chunks(subject)
    if len(pieces) < CHUNK_THRESHOLD:
        return ""
    import fcntl
    file = state() / f"{ident}.titles"
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        seen = f.read().split("\n")
        key = json.dumps(subject, ensure_ascii=False)
        if key in seen:
            return ""
        f.write(key + "\n")
    return title_message(pieces)


def denial_exceeded(ident: str, landmark: float) -> bool:
    """Counts a denial for this request (landmark); true when the cap is exceeded. Lock: parallel calls."""
    import fcntl
    file = state() / f"{ident}.denials"
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        try:
            seen, n = f.read().split()
            n = int(n) if seen == repr(landmark) else 0
        except ValueError:
            n = 0
        n += 1
        f.seek(0)
        f.truncate()
        f.write(f"{landmark!r} {n}")
    return n > CAP


def main() -> int:
    try:
        entry = host.read(sys.stdin)
        adapter = host.adapter(entry["host"])
        if not adapter or adapter.get("tasks") is False or exempt(entry):  # adapter not found: no way to know what to let through
            return 0
        sid = entry["session"]
        ident = identifier(sid)
        if not ident:
            return 0
        if entry["family"] == "task":
            reason = title_rejected(entry, ident, {t.get("subject") for t in read(sid)})
            if reason:
                host.emit({"decision": "deny", "reason": reason}, entry, ensure_ascii=False)
                return 0
        if entry["tool"] in (adapter.get("never_denied") or []):
            return 0
        if any(is_open(t) for t in read(sid)):
            return 0
        try:
            landmark = float((state() / f"{ident}.landmark").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            landmark = 0.0
        if last_change(sid) > landmark:
            return 0
        if denial_exceeded(ident, landmark):
            return 0
        host.emit({"decision": "deny", "reason": message(adapter.get("instructions") or {})}, entry,
                     ensure_ascii=False)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
