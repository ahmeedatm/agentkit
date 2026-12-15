"""Lecture de la liste de tâches native de Claude Code (outils TaskCreate et TaskUpdate).

Une tâche = un fichier <id>.json dans <CLAUDE_CONFIG_DIR ou ~/.claude>/tasks/<liste>/.
<liste> = $CLAUDE_CODE_TASK_LIST_ID (posé par T3), sinon l'id de session ; caractères hors [A-Za-z0-9_-] → « - ».
Tâche bloquée : metadata.bloque = "raison" (pas de statut natif pour ça).
"""
import json
import os
import re
from pathlib import Path


def dossier(session_id: str = "") -> Path | None:
    liste = (os.environ.get("CLAUDE_CODE_TASK_LIST_ID") or "").strip() or str(session_id or "").strip()
    if not liste:
        return None
    base = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return base / "tasks" / re.sub(r"[^A-Za-z0-9_-]", "-", liste)


def charger(session_id: str = "") -> list[dict]:
    """Tâches triées par id ; liste vide si le dossier manque ou ne se lit pas."""
    d = dossier(session_id)
    taches = []
    if d is None or not d.is_dir():
        return taches
    for f in d.glob("*.json"):
        try:
            t = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(t, dict) and t.get("status") != "deleted":
            taches.append(t)
    def cle(t: dict) -> tuple:
        try:
            return (0, int(str(t.get("id"))), "")
        except ValueError:
            return (1, 0, str(t.get("id")))
    return sorted(taches, key=cle)


def bloquee(t: dict) -> bool:
    return bool((t.get("metadata") or {}).get("bloque"))


def ouverte(t: dict) -> bool:
    """À faire ou en cours, et pas bloquée."""
    return t.get("status") != "completed" and not bloquee(t)


def compteur(taches: list[dict]) -> str:
    """« [k/N] sujet » pour la 1re tâche ouverte, « [k/N] bloquée : sujet » s'il ne reste que des bloquées,
    « [N/N] terminé », ou "" si la liste est vide."""
    n = len(taches)
    k = next((i for i, t in enumerate(taches, 1) if ouverte(t)), None)
    if not n:
        return ""
    if k is None:
        b = next((i for i, t in enumerate(taches, 1) if bloquee(t) and t.get("status") != "completed"), None)
        if b is not None:
            return f"[{b}/{n}] bloquée : {taches[b - 1].get('subject', '')}"
        return f"[{n}/{n}] terminé"
    return f"[{k}/{n}] {taches[k - 1].get('subject', '')}"


def prefixe(taches: list[dict]) -> str:
    c = compteur(taches)
    return c.split("]", 1)[0] + "]" if c else ""
