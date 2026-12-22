"""Decision ledger: one JSON line per decision, never any text (message, task, command, result)."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from . import files


def _write(path: Path, line: dict, clock: Callable[[], float]) -> None:
    ts = datetime.fromtimestamp(clock(), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        files.append(path, json.dumps({"ts": ts, **line}, ensure_ascii=False))
    except OSError:
        pass  # the ledger must never get in Claude's way


def record(path: Path, hook: str, choice: str, p: Optional[float], ms: int, applied: bool,
           tokens: int, session: str, clock: Callable[[], float] = time.time) -> None:
    _write(path, {"hook": hook, "choice": choice, "p": None if p is None else round(p, 3), "ms": ms,
                  "applied": applied, "tokens": tokens, "session": session}, clock)


def record_error(path: Path, hook: str, error: str, ms: int, session: str,
                 clock: Callable[[], float] = time.time) -> None:
    _write(path, {"hook": hook, "choice": "error", "error": error, "p": None, "ms": ms,
                  "applied": False, "tokens": 0, "session": session}, clock)
