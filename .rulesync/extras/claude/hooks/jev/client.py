"""The only door to Jev (TypeSafe System One). Every failure becomes a `Result` without answers:
the caller then behaves as before Jev. After a failure, no more calls for PAUSE_S (circuit breaker)."""
import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from . import files

JEV_URL = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-latest"
TIMEOUT_S = 1.5       # TOTAL time limit of a call (connect, send, read)
PAUSE_S = 600       # circuit breaker: 10 minutes without calls after a failure
AGENT = "claude-jev-hooks/1"


@dataclass(frozen=True)
class Result:
    responses: Optional[dict] = None
    tokens: int = 0
    ms: int = 0
    error: Optional[str] = None


def _validated(payload, questions: dict) -> Optional[dict]:
    """The answers, only if every question has one of the expected shape."""
    responses = payload.get("answers") if isinstance(payload, dict) else None
    if not isinstance(responses, dict):
        return None
    for name, question in questions.items():
        response = responses.get(name)
        if not isinstance(response, dict):
            return None
        if question["type"] == "noul" and not isinstance(response.get("noul"), (int, float)):
            return None
        if question["type"] in ("choice", "score") and not isinstance(response.get("probabilities"), dict):
            return None
    return responses


def _tokens(payload: dict) -> int:
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        return 0
    return sum(v for v in (usage.get("input_tokens"), usage.get("output_tokens")) if isinstance(v, int))


class Jev:
    def __init__(self, key_path: Path, state_dir: Path, open_url: Optional[Callable] = None,
                 clock: Callable[[], float] = time.time) -> None:
        self._key_path, self._breaker = Path(key_path), Path(state_dir) / "circuit_breaker"
        self._open, self._clock = open_url, clock

    def _key(self) -> Optional[str]:
        try:
            return self._key_path.read_text().strip() or None
        except OSError:
            return None

    def _is_open(self) -> bool:
        try:
            return self._clock() - float(self._breaker.read_text()) < PAUSE_S
        except (OSError, ValueError):
            return False

    def _call(self, key: str, body: dict, timeout: float) -> tuple:
        """(JSON payload, None) or (None, error type); a separate thread enforces the total time limit."""
        mailbox: dict = {}

        def work() -> None:
            try:
                import urllib.request as ur
                request = ur.Request(JEV_URL, data=json.dumps(body).encode(), method="POST", headers={
                    "Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": AGENT})
                with (self._open or ur.urlopen)(request, timeout=timeout) as response:
                    mailbox["payload"] = json.loads(response.read())
            except Exception as err:
                mailbox["error"] = type(err).__name__

        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        thread.join(timeout)
        if thread.is_alive():
            return None, "timeout"
        return mailbox.get("payload"), mailbox.get("error")

    def ask(self, state, questions: dict, timeout: float = TIMEOUT_S) -> Result:
        key = self._key()
        if key is None:
            return Result(error="missing_key")
        if self._is_open():
            return Result(error="circuit_breaker")
        start = time.monotonic()
        payload, error = self._call(key, {"model": MODEL, "state": state, "questions": questions}, timeout)
        responses = _validated(payload, questions) if error is None else None
        error = error or (None if responses is not None else "unreadable_response")
        ms = int((time.monotonic() - start) * 1000)
        if error:
            self._open_breaker()
            return Result(error=error, ms=ms)
        return Result(responses=responses, tokens=_tokens(payload), ms=ms)

    def _open_breaker(self) -> None:
        try:
            files.write(self._breaker, str(self._clock()))
        except OSError:
            pass
