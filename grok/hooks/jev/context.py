"""What the hooks need: where the files live, and how to talk to Jev (injectable in tests)."""
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from . import ledger
from .client import Jev, Result


PLUGIN_ROOT = Path(__file__).resolve().parents[2]   # hooks/jev/context.py -> plugin root


@dataclass(frozen=True)
class Context:
    folder: Path = field(default_factory=lambda: Path.home() / ".claude")
    agents_dir: Optional[Path] = None   # default: the plugin's agents/
    open_url: Optional[Callable] = None
    clock: Callable[[], float] = time.time

    @property
    def key(self) -> Path:
        return self.folder / "jev" / "typesafe.key"

    @property
    def state(self) -> Path:
        return self.folder / "jev" / "state"

    @property
    def ledger(self) -> Path:
        return self.folder / "jev" / "decisions.jsonl"

    @property
    def agents(self) -> Path:
        return self.agents_dir or PLUGIN_ROOT / "agents"

    def query(self, hook: str, session: str, state, questions: dict) -> Optional[Result]:
        """Jev's answers, or None (failure logged in the ledger, except with the circuit breaker open: already logged)."""
        result = Jev(self.key, self.state, self.open_url, self.clock).ask(state, questions)
        if result.error is None:
            return result
        if result.error != "circuit_breaker":
            ledger.record_error(self.ledger, hook, result.error, result.ms, session, self.clock)
        return None
