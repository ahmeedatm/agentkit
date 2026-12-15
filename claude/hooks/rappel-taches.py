#!/usr/bin/env python3
"""Hooks UserPromptSubmit et PostToolUse : rappellent de tenir la file de tâches quand la session enchaîne les outils sans file.

Sous T3 (T3CODE_THREAD_ID), après chaque `taches` qui change la file, demande aussi de renommer le fil avec le
compteur [k/N] : aucune CLI ne renomme un fil, seul l'outil MCP de la session le peut.

À chaque message de l'utilisateur sans tâche ouverte : rappel DEBUT, avant le premier outil.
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
RAPPEL = ("[taches] Plusieurs outils lancés sans file de tâches. Compte les étapes de toute la demande, faites "
          "comprises : plus de 2, liste-les maintenant avec `taches ajoute \"...\"`, `taches fait <n>` pour celles "
          "déjà faites, puis à chaque étape (règle file-de-taches). Demande entière d'une ou deux étapes : ignore.")
DEBUT = ("[taches] Avant le premier outil : si cette demande compte plus de 2 étapes, liste-les avec "
         "`taches ajoute \"...\"` (règle file-de-taches). Une ou deux étapes : ignore.")


def dossier() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "asif" / "taches"


RENOMMER = ("[taches] Renomme ce fil T3 maintenant : outil `mcp__t3-code__t3_thread_update` (action rename), "
            "titre = {titre}. Garde le sujet du fil, remplace seulement l'ancien préfixe [k/N].")
# `taches` en tête de commande (début, ou après ; & | ( ou un saut de ligne), pas dans un message de commit.
CHANGE_LA_FILE = re.compile(r"(?:^|[;&|(\n])\s*(?:\S*/)?taches\s+(?:ajoute|fait|bloque|vide)\b")


def prefixe(taches: list) -> str:
    """Le préfixe [k/N] que `taches` affiche : k = 1re tâche à faire, [N/N] si tout est clos, rien si file vide."""
    n = len(taches)
    k = next((i for i, t in enumerate(taches, 1) if t.get("etat") == "faire"), n)
    return f"[{k}/{n}]" if n else ""


def doit_rappeler(appels: int) -> bool:
    return appels >= SEUIL and (appels - SEUIL) % PAS == 0


def sortir(texte: str, evenement: str = "PostToolUse") -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": evenement, "additionalContext": texte}},
                     ensure_ascii=False))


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
        if entree.get("hook_event_name") == "UserPromptSubmit":
            if not any(t.get("etat") == "faire" for t in taches):
                sortir(DEBUT, "UserPromptSubmit")
            return 0
        commande = str((entree.get("tool_input") or {}).get("command") or "")
        if os.environ.get("T3CODE_THREAD_ID") and entree.get("tool_name") == "Bash" and CHANGE_LA_FILE.search(commande):
            p = prefixe(taches)
            titre = f"« {p} <sujet du fil> »" if p else "le sujet du fil, sans préfixe"
            sortir(RENOMMER.format(titre=titre))
            return 0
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
            sortir(RAPPEL)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
