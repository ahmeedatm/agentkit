"""But de la session : dernier message de l'utilisateur, lu dans la fin du transcript (qui peut peser des Mo)."""
import json
from pathlib import Path

FENETRE = 4_000_000  # octets lus à la fin ; un message plus ancien que ça n'est pas retrouvé


def _texte(contenu) -> str:
    if isinstance(contenu, str):
        return contenu
    if isinstance(contenu, list):
        return "\n".join(b["text"] for b in contenu if isinstance(b, dict) and b.get("type") == "text"
                         and isinstance(b.get("text"), str))
    return ""


def dernier_message(chemin, fenetre: int = FENETRE) -> str:
    try:
        with open(chemin, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - fenetre))
            lignes = f.read().decode("utf-8", errors="ignore").splitlines()
    except (OSError, TypeError):
        return ""
    for brut in reversed(lignes):
        try:
            entree = json.loads(brut)
        except ValueError:
            continue
        if not isinstance(entree, dict) or entree.get("type") != "user":
            continue
        if entree.get("isMeta") or entree.get("isSidechain"):
            continue
        message = entree.get("message")
        texte = _texte(message.get("content")) if isinstance(message, dict) else ""
        if texte.strip():
            return texte
    return ""
