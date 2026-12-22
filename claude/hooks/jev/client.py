"""The only door to Jev (TypeSafe System One). Every failure becomes a `Result` without answers:
the caller then behaves as before Jev. After a failure, no more calls for a while (circuit breaker):
short after one failure (the breaker is shared by every session of the machine), doubled at each new one, up to PAUSE_S."""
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
FIRST_PAUSE_S = 15  # circuit breaker: pause after a first failure, then 30, 60…
PAUSE_S = 600       # …and at most 10 minutes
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

    def _failures(self) -> tuple:
        """(time of the last failure, failures in a row); (0, 0) without a readable file."""
        try:
            last, _, count = self._breaker.read_text().partition(" ")
            return float(last), int(count or 1)
        except (OSError, ValueError):
            return 0.0, 0

    def _is_open(self) -> bool:
        last, count = self._failures()
        return count > 0 and self._clock() - last < min(PAUSE_S, FIRST_PAUSE_S * 2 ** min(count - 1, 10))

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
        self._close_breaker()
        return Result(responses=responses, tokens=_tokens(payload), ms=ms)

    def _open_breaker(self) -> None:
        try:
            files.write(self._breaker, "%s %d" % (self._clock(), self._failures()[1] + 1))
        except OSError:
            pass

    def _close_breaker(self) -> None:
        try:
            self._breaker.unlink()
        except OSError:
            pass
