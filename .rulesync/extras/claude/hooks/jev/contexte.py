"""Ce dont les crochets ont besoin : où vivent les fichiers, et comment parler à Jev (injectable en test)."""
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from . import carnet
from .client import Jev, Resultat


RACINE_PLUGIN = Path(__file__).resolve().parents[2]   # hooks/jev/contexte.py -> racine du plugin


@dataclass(frozen=True)
class Contexte:
    dossier: Path = field(default_factory=lambda: Path.home() / ".claude")
    agents_dir: Optional[Path] = None   # par défaut : agents/ du plugin
    ouvrir: Optional[Callable] = None
    horloge: Callable[[], float] = time.time

    @property
    def cle(self) -> Path:
        return self.dossier / "jev" / "typesafe.key"

    @property
    def etat(self) -> Path:
        return self.dossier / "jev" / "etat"

    @property
    def carnet(self) -> Path:
        return self.dossier / "jev" / "decisions.jsonl"

    @property
    def agents(self) -> Path:
        return self.agents_dir or RACINE_PLUGIN / "agents"

    def interroger(self, crochet: str, session: str, state, questions: dict) -> Optional[Resultat]:
        """Les réponses de Jev, ou None (échec noté au carnet, sauf disjoncteur ouvert : déjà noté)."""
        resultat = Jev(self.cle, self.etat, self.ouvrir, self.horloge).demander(state, questions)
        if resultat.erreur is None:
            return resultat
        if resultat.erreur != "disjoncteur":
            carnet.noter_erreur(self.carnet, crochet, resultat.erreur, resultat.ms, session, self.horloge)
        return None
