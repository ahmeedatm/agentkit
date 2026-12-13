"""État par session (et par sous-agent) : compteur d'appels et 4 dernières actions, sous forme d'empreintes.
Rien de brut n'y est écrit (ni commande, ni résultat, ni chemin)."""
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Optional

from . import fichiers

DERNIERS = 4
AGE_MAX_S = 2 * 24 * 3600
VIDE = {"appels": 0, "replanifie": False, "derniers": []}


def _nom(texte: str) -> str:
    return re.sub(r"[^\w-]", "_", texte)[:64] or "sans-session"


def chemin(dossier: Path, session: str, agent_id: Optional[str] = None) -> Path:
    suite = f"--{_nom(agent_id)}" if agent_id else ""
    return Path(dossier) / f"{_nom(session)}{suite}.json"


def lire(fichier: Path) -> dict:
    try:
        contenu = json.loads(Path(fichier).read_text())
    except (OSError, ValueError):
        return {**VIDE, "derniers": []}
    return contenu if isinstance(contenu, dict) and "appels" in contenu else {**VIDE, "derniers": []}


def ecrire(fichier: Path, contenu: dict) -> None:
    fichiers.ecrire(Path(fichier), json.dumps(contenu))


def _brut(valeur) -> str:
    return valeur if isinstance(valeur, str) else json.dumps(valeur, sort_keys=True, default=str)


def empreinte(valeur) -> str:
    return hashlib.sha256(_brut(valeur).encode()).hexdigest()[:8]


def enregistrer(avant: dict, outil: str, args, reponse) -> dict:
    """Nouvel état après un appel d'outil ; `avant` n'est pas modifié."""
    action = {"outil": outil, "empreinte_args": empreinte(args), "taille_resultat": len(_brut(reponse)),
              "empreinte_resultat": empreinte(reponse)}
    return {**avant, "appels": avant.get("appels", 0) + 1,
            "derniers": [*avant.get("derniers", []), action][-DERNIERS:]}


def reinitialiser(dossier: Path, session: str) -> None:
    """Nouveau message de l'utilisateur : le compteur de la session (et de ses sous-agents) repart de zéro."""
    base = _nom(session)
    try:
        for fichier in Path(dossier).iterdir():
            if fichier.name == f"{base}.json" or fichier.name.startswith(f"{base}--"):
                fichier.unlink(missing_ok=True)
    except OSError:
        pass


def nettoyer(dossier: Path, maintenant: Optional[float] = None) -> None:
    limite = (time.time() if maintenant is None else maintenant) - AGE_MAX_S
    try:
        for fichier in Path(dossier).iterdir():
            if fichier.is_file() and fichier.stat().st_mtime < limite:
                fichier.unlink(missing_ok=True)
    except OSError:
        pass
