"""Écritures en mode 600 (le carnet et l'état ne regardent que l'utilisateur)."""
import os
from pathlib import Path


def ecrire(chemin: Path, texte: str) -> None:
    """Remplace le fichier d'un coup (écriture temporaire puis renommage)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_name(f".{chemin.name}.{os.getpid()}.tmp")
    fd = os.open(temporaire, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(texte)
    os.replace(temporaire, chemin)


def ajouter(chemin: Path, ligne: str) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a") as f:
        f.write(ligne + "\n")
