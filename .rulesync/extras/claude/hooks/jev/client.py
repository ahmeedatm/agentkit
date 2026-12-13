"""Seule porte vers Jev (TypeSafe System One). Tout échec devient un `Resultat` sans réponses :
l'appelant fait alors comme avant Jev. Après un échec, plus d'appel pendant PAUSE_S (disjoncteur)."""
import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from . import fichiers

JEV_URL = "https://api.typesafe.ai/v1/systemone"
MODELE = "jev-latest"
DELAI_S = 1.5       # délai TOTAL d'un appel (connexion, envoi, lecture)
PAUSE_S = 600       # disjoncteur : 10 minutes sans appel après un échec
AGENT = "claude-jev-hooks/1"


@dataclass(frozen=True)
class Resultat:
    reponses: Optional[dict] = None
    jetons: int = 0
    ms: int = 0
    erreur: Optional[str] = None


def _valides(charge, questions: dict) -> Optional[dict]:
    """Les réponses seulement si chaque question en a une de la forme attendue."""
    reponses = charge.get("answers") if isinstance(charge, dict) else None
    if not isinstance(reponses, dict):
        return None
    for nom, question in questions.items():
        reponse = reponses.get(nom)
        if not isinstance(reponse, dict):
            return None
        if question["type"] == "noul" and not isinstance(reponse.get("noul"), (int, float)):
            return None
        if question["type"] in ("choice", "score") and not isinstance(reponse.get("probabilities"), dict):
            return None
    return reponses


def _jetons(charge: dict) -> int:
    usage = charge.get("usage")
    if not isinstance(usage, dict):
        return 0
    return sum(v for v in (usage.get("input_tokens"), usage.get("output_tokens")) if isinstance(v, int))


class Jev:
    def __init__(self, chemin_cle: Path, dossier_etat: Path, ouvrir: Optional[Callable] = None,
                 horloge: Callable[[], float] = time.time) -> None:
        self._cle_chemin, self._disjoncteur = Path(chemin_cle), Path(dossier_etat) / "disjoncteur"
        self._ouvrir, self._horloge = ouvrir, horloge

    def _cle(self) -> Optional[str]:
        try:
            return self._cle_chemin.read_text().strip() or None
        except OSError:
            return None

    def _ouvert(self) -> bool:
        try:
            return self._horloge() - float(self._disjoncteur.read_text()) < PAUSE_S
        except (OSError, ValueError):
            return False

    def _appeler(self, cle: str, corps: dict, delai: float) -> tuple:
        """(charge JSON, None) ou (None, type d'erreur) ; un fil à part tient le délai total."""
        boite: dict = {}

        def travail() -> None:
            try:
                import urllib.request as ur
                requete = ur.Request(JEV_URL, data=json.dumps(corps).encode(), method="POST", headers={
                    "Authorization": f"Bearer {cle}", "Content-Type": "application/json", "User-Agent": AGENT})
                with (self._ouvrir or ur.urlopen)(requete, timeout=delai) as reponse:
                    boite["charge"] = json.loads(reponse.read())
            except Exception as err:
                boite["erreur"] = type(err).__name__

        fil = threading.Thread(target=travail, daemon=True)
        fil.start()
        fil.join(delai)
        if fil.is_alive():
            return None, "delai"
        return boite.get("charge"), boite.get("erreur")

    def demander(self, state, questions: dict, delai: float = DELAI_S) -> Resultat:
        cle = self._cle()
        if cle is None:
            return Resultat(erreur="cle_absente")
        if self._ouvert():
            return Resultat(erreur="disjoncteur")
        debut = time.monotonic()
        charge, erreur = self._appeler(cle, {"model": MODELE, "state": state, "questions": questions}, delai)
        reponses = _valides(charge, questions) if erreur is None else None
        erreur = erreur or (None if reponses is not None else "reponse_illisible")
        ms = int((time.monotonic() - debut) * 1000)
        if erreur:
            self._ouvrir_disjoncteur()
            return Resultat(erreur=erreur, ms=ms)
        return Resultat(reponses=reponses, jetons=_jetons(charge), ms=ms)

    def _ouvrir_disjoncteur(self) -> None:
        try:
            fichiers.ecrire(self._disjoncteur, str(self._horloge()))
        except OSError:
            pass
