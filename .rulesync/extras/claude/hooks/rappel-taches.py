#!/usr/bin/env python3
"""Hooks UserPromptSubmit et PostToolUse de la liste de tâches native (TaskCreate, TaskUpdate).

- Message de l'utilisateur : pose le repère daté de la demande (lu par exiger-taches.py) ; sans tâche ouverte,
  rappel DEBUT avant le premier outil.
- Après TaskCreate ou TaskUpdate qui change le compteur [k/N] : l'affiche. Orca : commentaire de la carte du worktree
  (`bin/ide etat`). T3 : la liste s'affiche seule ; demande en plus de renommer le fil avec le préfixe
  [k/N] (seul l'outil MCP de la session renomme un fil).
- Tenue à jour : liste ouverte sans TaskCreate/TaskUpdate depuis SEUIL appels d'outil, puis tous les PAS : rappel
  non bloquant (le refus d'un appel sans tâche est dans exiger-taches.py).
Sous-agents, sessions sans interface et coupe-circuit ignorés (liste_native.exempte). Échec ouvert : toute erreur
→ sortie 0 silencieuse.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import time

from liste_native import charger, compteur, etat, exempte, identifiant, ouverte, prefixe

SEUIL = 12
PAS = 20
OUTILS_LISTE = {"TaskCreate", "TaskUpdate"}
RAPPEL = ("[taches] {n} appels d'outil sans mise à jour de la liste. Mets-la à jour maintenant avec TaskUpdate : "
          "completed pour ce qui est fini et vérifié, in_progress pour l'étape en cours, TaskCreate pour ce qui "
          "s'ajoute (règle file-de-taches). Si la tâche en cours contient plusieurs actions, découpe-la en sous-étapes "
          "numérotées (« 3. Corriger », puis « 3.1 … », « 3.2 … »).")
DEBUT = ("[taches] Avant le premier outil : crée au moins une tâche avec TaskCreate (outils différés : ToolSearch "
         "`select:TaskCreate,TaskUpdate`). Toute demande qui utilise un outil a au moins une tâche, même en une "
         "étape ; sans outil, aucune tâche (règle file-de-taches). Un outil lancé sans tâche est refusé.")
RENOMMER = ("[taches] Renomme ce fil T3 maintenant : outil `mcp__t3-code__t3_thread_update` (action rename), "
            "titre = {titre}. Garde le sujet du fil, remplace seulement l'ancien préfixe [k/N].")


def doit_rappeler(appels: int) -> bool:
    return appels >= SEUIL and (appels - SEUIL) % PAS == 0


def sortir(texte: str, evenement: str = "PostToolUse") -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": evenement, "additionalContext": texte}},
                     ensure_ascii=False))


def carte_orca(ligne: str) -> None:
    """`ide etat` reconnaît Orca (variable ORCA_*) et ne fait rien ailleurs. Erreur : sur stderr, jamais bloquante."""
    ide = Path(__file__).resolve().parent.parent / "bin" / "ide"
    try:
        r = subprocess.run([sys.executable, str(ide), "etat", ligne], capture_output=True, text=True, timeout=15)
        if r.returncode != 0:
            print(f"orca: échec ({r.returncode}) {(r.stderr or r.stdout).strip()}", file=sys.stderr)
    except (OSError, subprocess.SubprocessError) as e:
        print(f"orca: {e}", file=sys.stderr)


def main() -> int:
    try:
        entree = json.load(sys.stdin)
        if exempte(entree):
            return 0
        sid = str(entree.get("session_id") or "")
        taches = charger(sid)
        ident = identifiant(sid)
        if entree.get("hook_event_name") == "UserPromptSubmit":
            if ident:
                repere = etat() / f"{ident}.repere"
                repere.parent.mkdir(parents=True, exist_ok=True)
                repere.write_text(repr(time.time()), encoding="utf-8")
            if not any(ouverte(t) for t in taches):
                sortir(DEBUT, "UserPromptSubmit")
            return 0
        if entree.get("tool_name") in OUTILS_LISTE:
            if ident:
                (etat() / f"{ident}.rappel").unlink(missing_ok=True)
            ligne = compteur(taches)
            dernier = etat() / f"{ident or 'defaut'}.compteur"
            try:
                inchange = dernier.read_text(encoding="utf-8") == ligne
            except OSError:
                inchange = ligne == ""  # rien d'annoncé et rien à annoncer
            if inchange:
                return 0
            dernier.parent.mkdir(parents=True, exist_ok=True)
            dernier.write_text(ligne, encoding="utf-8")
            if os.environ.get("T3CODE_THREAD_ID"):
                p = prefixe(taches)
                sortir(RENOMMER.format(titre=f"« {p} <sujet du fil> »" if p else "le sujet du fil, sans préfixe"))
            else:
                carte_orca(ligne)
            return 0
        if not ident:
            return 0
        fichier = etat() / f"{ident}.rappel"
        if not any(ouverte(t) for t in taches):
            fichier.unlink(missing_ok=True)
            return 0
        try:
            appels = int(fichier.read_text(encoding="utf-8")) + 1
        except (OSError, ValueError):
            appels = 1
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_text(str(appels), encoding="utf-8")
        if doit_rappeler(appels):
            sortir(RAPPEL.format(n=appels))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
