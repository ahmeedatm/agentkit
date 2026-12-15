#!/usr/bin/env python3
"""Hook PostToolUse : rappelle de tenir la file de tâches quand la session enchaîne les outils sans file.

Compte les appels d'outil de la session principale tant que sa file (`taches`) est vide ou absente.
Au SEUIL-ième appel, puis tous les PAS appels, ajoute un rappel au contexte. Une file avec une tâche ouverte
remet le compteur à zéro. Sous-agents ignorés. Échec ouvert : toute erreur → sortie 0 silencieuse.
"""
import json
import os
import re
import sys
from pathlib import Path

SEUIL = 5
PAS = 20
RAPPEL = ("[taches] Plusieurs outils lancés sans file de tâches. Travail de plus de 2 étapes : liste les étapes "
          "avec `taches ajoute \"...\"`, puis `taches fait <n>` à chaque étape (règle file-de-taches). "
          "Travail d'une ou deux étapes : ignore ce rappel.")


def dossier() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "asif" / "taches"


def doit_rappeler(appels: int) -> bool:
    return appels >= SEUIL and (appels - SEUIL) % PAS == 0


def main() -> int:
    try:
        entree = json.load(sys.stdin)
        if entree.get("agent_id"):
            return 0
        ident = re.sub(r"[^A-Za-z0-9._-]", "_", str(entree.get("session_id") or ""))
        if not ident:
            return 0
        file, compteur = dossier() / f"{ident}.json", dossier() / f"{ident}.rappel"
        try:
            taches = json.loads(file.read_text(encoding="utf-8")).get("taches", [])
        except (OSError, ValueError):
            taches = []
        if any(t.get("etat") == "faire" for t in taches):
            compteur.unlink(missing_ok=True)
            return 0
        try:
            appels = int(compteur.read_text(encoding="utf-8")) + 1
        except (OSError, ValueError):
            appels = 1
        compteur.parent.mkdir(parents=True, exist_ok=True)
        compteur.write_text(str(appels), encoding="utf-8")
        if doit_rappeler(appels):
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": RAPPEL}},
                             ensure_ascii=False))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
