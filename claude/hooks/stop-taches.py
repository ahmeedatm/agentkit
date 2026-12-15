#!/usr/bin/env python3
"""Hook Stop : bloque l'arrêt une fois s'il reste des tâches ouvertes dans la file de la session.

Échec ouvert : toute erreur, file absente ou vide, ou stop_hook_active → sortie 0 silencieuse.
"""
import json
import os
import re
import sys
from pathlib import Path


def chemin_etat(ident: str) -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "asif" / "taches" / f"{re.sub(r'[^A-Za-z0-9._-]', '_', ident)}.json"


def main() -> int:
    try:
        entree = json.load(sys.stdin)
        if entree.get("stop_hook_active"):
            return 0
        ident = entree.get("session_id") or os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
        if not ident:
            return 0
        taches = json.loads(chemin_etat(ident).read_text(encoding="utf-8")).get("taches", [])
        ouvertes = [(i, t) for i, t in enumerate(taches, 1) if t["etat"] == "faire"]
        if not ouvertes:
            return 0
        liste = "\n".join(f"{i}. {t['texte']}" for i, t in ouvertes)
        raison = (f"La file de tâches a encore {len(ouvertes)} tâche(s) ouverte(s). Continue, ou marque-les "
                  f"bloquées avec leur raison (taches bloque <n> \"raison\") :\n{liste}")
        print(json.dumps({"decision": "block", "reason": raison}, ensure_ascii=False))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
