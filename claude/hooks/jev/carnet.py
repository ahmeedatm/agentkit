"""Carnet des décisions : une ligne JSON par décision, jamais de texte (message, tâche, commande, résultat)."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from . import fichiers


def _ecrire(chemin: Path, ligne: dict, horloge: Callable[[], float]) -> None:
    ts = datetime.fromtimestamp(horloge(), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        fichiers.ajouter(chemin, json.dumps({"ts": ts, **ligne}, ensure_ascii=False))
    except OSError:
        pass  # le carnet ne doit jamais gêner Claude


def noter(chemin: Path, crochet: str, choix: str, p: Optional[float], ms: int, applique: bool,
          jetons: int, session: str, horloge: Callable[[], float] = time.time) -> None:
    _ecrire(chemin, {"crochet": crochet, "choix": choix, "p": None if p is None else round(p, 3), "ms": ms,
                     "applique": applique, "jetons": jetons, "session": session}, horloge)


def noter_erreur(chemin: Path, crochet: str, erreur: str, ms: int, session: str,
                 horloge: Callable[[], float] = time.time) -> None:
    _ecrire(chemin, {"crochet": crochet, "choix": "erreur", "erreur": erreur, "p": None, "ms": ms,
                     "applique": False, "jetons": 0, "session": session}, horloge)
