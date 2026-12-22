"""Per-session (and per-subagent) state: call counter and last 4 actions, as fingerprints.
Nothing raw is written there (no command, no result, no path)."""
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Optional

from . import files

RECENT_COUNT = 4
AGE_MAX_S = 2 * 24 * 3600
EMPTY = {"calls": 0, "replanned": False, "latest": []}


def _name(text: str) -> str:
    return re.sub(r"[^\w-]", "_", text)[:64] or "no-session"


def path(folder: Path, session: str, agent_id: Optional[str] = None) -> Path:
    rest = f"--{_name(agent_id)}" if agent_id else ""
    return Path(folder) / f"{_name(session)}{rest}.json"


def read(file: Path) -> dict:
    try:
        content = json.loads(Path(file).read_text())
    except (OSError, ValueError):
        return {**EMPTY, "latest": []}
    return content if isinstance(content, dict) and "calls" in content else {**EMPTY, "latest": []}


def write(file: Path, content: dict) -> None:
    files.write(Path(file), json.dumps(content))


def _serialize(value) -> str:
    return value if isinstance(value, str) else json.dumps(value, sort_keys=True, default=str)


def fingerprint(value) -> str:
    return hashlib.sha256(_serialize(value).encode()).hexdigest()[:8]


def record(before: dict, tool: str, args, response) -> dict:
    """New state after a tool call; `before` is not modified."""
    action = {"tool": tool, "args_fingerprint": fingerprint(args), "result_size": len(_serialize(response)),
              "result_fingerprint": fingerprint(response)}
    return {**before, "calls": before.get("calls", 0) + 1,
            "latest": [*before.get("latest", []), action][-RECENT_COUNT:]}


def reset(folder: Path, session: str) -> None:
    """New user message: the counter of the session (and of its subagents) restarts from zero."""
    base = _name(session)
    try:
        for file in Path(folder).iterdir():
            if file.name == f"{base}.json" or file.name.startswith(f"{base}--"):
                file.unlink(missing_ok=True)
    except OSError:
        pass


def clean(folder: Path, now: Optional[float] = None) -> None:
    limit = (time.time() if now is None else now) - AGE_MAX_S
    try:
        for file in Path(folder).iterdir():
            if file.is_file() and file.stat().st_mtime < limit:
                file.unlink(missing_ok=True)
    except OSError:
        pass
