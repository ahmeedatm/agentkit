#!/usr/bin/env python3
"""Hook Stop : bloque l'arrêt une fois s'il reste des tâches ouvertes dans la liste native de la session.

Bloquée (metadata.bloque) ou faite : ne retient pas. Échec ouvert : toute erreur, liste absente ou vide,
ou stop_hook_active → sortie 0 silencieuse.
"""
import json
import sys

from liste_native import charger, ouverte


def main() -> int:
    try:
        entree = json.load(sys.stdin)
        if entree.get("stop_hook_active") or entree.get("agent_id"):
            return 0
        ouvertes = [t for t in charger(entree.get("session_id") or "") if ouverte(t)]
        if not ouvertes:
            return 0
        liste = "\n".join(f"#{t.get('id')} {t.get('subject', '')}" for t in ouvertes)
        raison = (f"La liste de tâches a encore {len(ouvertes)} tâche(s) ouverte(s). Continue, ou marque-les "
                  f"bloquées (TaskUpdate metadata {{\"bloque\": \"raison\"}}) :\n{liste}")
        print(json.dumps({"decision": "block", "reason": raison}, ensure_ascii=False))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
