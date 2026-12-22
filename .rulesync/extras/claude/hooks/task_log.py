"""Neutral task log: a session's task list, the same for every tool.

File `<state>/agentkit/tasks/<session>.json` (folder of `native_list.state()`), written under a lock (`.lock`) and
replaced in one block: {"v": 1, "calls": n, "updated": date, "tasks": [{"id", "subject", "status", "blocked"?}]}.
Statuses: pending, in_progress, completed, cancelled. `blocked`: the reason, absent if the task is not blocked.

    apply_event(session, entry)  normalized entry (host.read) of a task tool call -> log updated
    load(session)                tasks from the log ([] if it is missing or unreadable)
    read(session)                the session's tasks: the host's native list if it exists (it stays the source), else the log
    last_change, is_open, counter: like `native_list`, on either shape of task

Two call shapes, chosen by the adapter's `journal.mode`:
- "call" (default if the adapter has a `title` entry): one task per call. Creation: `subject`; update:
  `taskId` + `status` ("deleted" removes), `subject`, `metadata.blocked` (empty: unblocks).
- "task_list": a list in `entry["tasks"]`. Merge rule of Grok's `todo_write`: `merge` is `journal.default_merge`
  (true by default) when the call does not say; merge = update by id (missing field: kept, unknown id: added);
  otherwise the list replaces everything; a non-merge send where every item has a known id and no title is promoted to
  a merge. A call that repeats an id is ignored (Grok rejects it). The log only sees the calls that reach it: it
  resynchronizes on the next send that replaces the list.
Title "[blocked: reason]" (anywhere): the task gets `blocked` = reason, the title loses the marker.
Fails open: `apply_event` returns False without raising.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import native_list  # noqa: E402

try:
    import host
except ImportError:  # isolated copy of this file: default mode
    host = None

STATUSES = ("pending", "in_progress", "completed", "cancelled")
CLOSED = ("completed", "cancelled")
STATE_TO_STATUS = {"to_do": "pending", "active_now": "in_progress", "done": "completed", "cancelled": "cancelled"}
# The French forms are user input (marker typed in a task title).
MARKER = re.compile(r"\[\s*(?:blocked|bloqu[ée]e?)\s*:\s*([^\]]+?)\s*\]", re.I)


def parse_title(title) -> tuple[str, str]:
    """(title without the "[blocked: reason]" marker, reason); empty reason without a marker."""
    title = title if isinstance(title, str) else ""
    m = MARKER.search(title)
    if not m:
        return title.strip(), ""
    return re.sub(r"\s{2,}", " ", MARKER.sub(" ", title)).strip(), m.group(1).strip()


def file(session) -> Path | None:
    ident = native_list.identifier(session)
    return native_list.state() / f"{ident}.json" if ident else None


def _empty() -> dict:
    return {"v": 1, "calls": 0, "updated": 0.0, "tasks": []}


def _read(path: Path | None) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8")) if path else None
    except (OSError, ValueError):
        d = None
    if not isinstance(d, dict) or not isinstance(d.get("tasks"), list):
        return _empty()
    d["tasks"] = [t for t in d["tasks"] if isinstance(t, dict)]
    return {**_empty(), **d}


def load(session="") -> list[dict]:
    return _read(file(session))["tasks"]


def read(session="") -> list[dict]:
    """The host's native list if it has tasks (it stays the source), else the log."""
    return native_list.load(session) or load(session)


def last_change(session="") -> float:
    """Last creation or change: the latest of the log and the native list; 0 with neither."""
    path = file(session)
    try:
        journal = path.stat().st_mtime if path else 0.0
    except OSError:
        journal = 0.0
    return max(journal, native_list.last_change(session))


def is_blocked(t: dict) -> bool:
    return bool(t.get("blocked") or (t.get("metadata") or {}).get("blocked"))


def is_open(t: dict) -> bool:
    """To do or in progress, and not blocked."""
    return t.get("status") not in CLOSED and not is_blocked(t)


def counter(tasks: list[dict]) -> str:
    """"[k/N] subject" for the 1st open task, "[k/N] blocked: subject" if only blocked ones remain,
    "[N/N] done", or "" if the list is empty."""
    n = len(tasks)
    if not n:
        return ""
    k = next((i for i, t in enumerate(tasks, 1) if is_open(t)), None)
    if k is None:
        b = next((i for i, t in enumerate(tasks, 1) if is_blocked(t) and t.get("status") not in CLOSED), None)
        if b is not None:
            return f"[{b}/{n}] blocked: {tasks[b - 1].get('subject', '')}"
        return f"[{n}/{n}] done"
    return f"[{k}/{n}] {tasks[k - 1].get('subject', '')}"


def _successor(tasks: list[dict]) -> str:
    ids = []
    for t in tasks:
        try:
            ids.append(int(str(t.get("id"))))
        except ValueError:
            continue
    return str(max(ids, default=0) + 1)


def _set_title(t: dict, title: str) -> None:
    subject, reason = parse_title(title)
    t["subject"] = subject
    if reason:
        t["blocked"] = reason
    else:
        t.pop("blocked", None)


def _new_task(tasks: list[dict], ident: str, title: str, status: str | None) -> dict:
    t = {"id": ident or _successor(tasks), "subject": "", "status": status if status in STATUSES else "pending"}
    _set_title(t, title or t["id"])
    return t


def _apply_list(state: dict, entry: dict, default_merge: bool) -> bool:
    updated = [u for u in entry.get("tasks") or [] if isinstance(u, dict)]
    ids = [u.get("id") for u in updated if u.get("id")]
    if len(ids) != len(set(ids)):
        return False
    tasks = state["tasks"]
    merge = entry.get("merge")
    merge = default_merge if merge is None else bool(merge)
    known_ones = {str(t.get("id")) for t in tasks}
    if not merge and tasks and updated and all(not u.get("title") and u.get("id") in known_ones for u in updated):
        merge = True
    if not merge:
        state["tasks"] = []
        for u in updated:
            state["tasks"].append(_new_task(state["tasks"], u.get("id") or "", u.get("title") or "",
                                            STATE_TO_STATUS.get(u.get("state") or "")))
        return True
    for u in updated:
        status = STATE_TO_STATUS.get(u.get("state") or "")
        title = u.get("title") or ""
        t = next((x for x in tasks if u.get("id") and str(x.get("id")) == u["id"]), None)
        if t is None and not u.get("id") and title:
            t = next((x for x in tasks if x.get("subject") == parse_title(title)[0]), None)
        if t is None:
            tasks.append(_new_task(tasks, u.get("id") or "", title, status))
            continue
        if title:
            _set_title(t, title)
        if status:
            t["status"] = status
    return True


def _metadata(t: dict, meta) -> None:
    if isinstance(meta, dict) and "blocked" in meta:
        if meta["blocked"]:
            t["blocked"] = str(meta["blocked"])
        else:
            t.pop("blocked", None)


def _response_identifier(response) -> str:
    if isinstance(response, dict):
        for source in (response, response.get("task"), response.get("tool_response")):
            if isinstance(source, dict) and source.get("id") not in (None, ""):
                return str(source["id"])
        response = json.dumps(response, ensure_ascii=False)
    m = re.search(r"#(\d+)", response) if isinstance(response, str) else None
    return m.group(1) if m else ""


def _call(state: dict, entry: dict) -> bool:
    args = entry.get("args") if isinstance(entry.get("args"), dict) else {}
    tasks = state["tasks"]
    ident = str(args.get("taskId") or "")
    title = args.get("subject") if isinstance(args.get("subject"), str) else ""
    if not ident:
        if not title:
            return False
        t = _new_task(tasks, _response_identifier(entry.get("response")), title, None)
        if any(str(x.get("id")) == t["id"] for x in tasks):
            t["id"] = _successor(tasks)
        _metadata(t, args.get("metadata"))
        tasks.append(t)
        return True
    status = args.get("status")
    if status == "deleted":
        state["tasks"] = [x for x in tasks if str(x.get("id")) != ident]
        return True
    t = next((x for x in tasks if str(x.get("id")) == ident), None)
    if t is None:   # task created before the log: placeholder, filled with what is known
        t = _new_task(tasks, ident, title or f"task {ident}", None)
        tasks.append(t)
    elif title:
        _set_title(t, title)
    if status in STATUSES:
        t["status"] = status
    _metadata(t, args.get("metadata"))
    return True


@contextlib.contextmanager
def _lock(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(".lock"), "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def apply_event(session, entry: dict) -> bool:
    """Applies the task tool call `entry` (normalized entry) to the log of `session`. True if the log changed."""
    try:
        path = file(session)
        if path is None:
            return False
        a = (host.adapter(entry.get("host")) if host else {}) or {}
        cfg = a.get("journal") or {}
        mode = cfg.get("mode") or ("call" if (a.get("entry") or {}).get("title") else "task_list")
        with _lock(path):
            state = _read(path)
            if mode == "call":
                done = _call(state, entry)
            else:
                done = _apply_list(state, entry, cfg.get("default_merge", True))
            if not done:
                return False
            state["calls"] += 1
            state["updated"] = time.time()
            tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, path)
        return True
    except Exception:
        return False
