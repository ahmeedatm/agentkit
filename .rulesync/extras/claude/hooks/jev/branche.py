"""Crochet PreToolUse sur Bash : une session ne supprime pas le worktree où elle tourne.
Orca ferme l'onglet de l'agent avec son dossier : la session est coupée (code 137) avant son compte-rendu.
Un agent qui range son worktree avant de rendre son analyse perd son travail ; un rangement différé peut aussi
couper une session à qui l'utilisateur parle encore. Une session ne range donc jamais son worktree : compte-rendu,
carte en completed, et le worktree part à la passe de nettoyage ou sur le « c'est bon » de l'utilisateur."""
import os
import shlex
import subprocess
from typing import List, Optional

from .contexte import Contexte

SCRIPT = "~/.local/share/asif/scripts/ranger-worktree.sh"
COURANT = {"active", "current"}
INCONNU = "?"  # sélecteur Orca qu'on ne sait pas relier à un chemin (name:, identity:, issue:)
CONDUITE = (
    "Ne range pas ton worktree : finis par ton compte-rendu (fusionné ou non), puis "
    "`orca worktree set --worktree active --workspace-status completed --json`. L'utilisateur peut encore te parler : "
    "le worktree se range plus tard, à la passe de nettoyage (worktree-isolation.md), ou quand l'utilisateur dit que "
    "c'est bon (alors seulement `" + SCRIPT + " <chemin>`)."
)
RAISON = (
    "Garde worktree : cette commande supprime le worktree où tourne ta session ({cible}). Orca fermerait ton onglet "
    "tout de suite et couperait la session. " + CONDUITE
)
RAISON_INCONNU = (
    "Garde worktree : impossible de savoir si `orca worktree rm` vise le worktree où tourne ta session. "
    "Désigne la cible par son chemin (`--worktree path:<chemin absolu>`). Si c'est le tien : " + CONDUITE
)


def _absolu(chemin: str, cwd: str) -> str:
    return os.path.realpath(os.path.join(cwd, os.path.expanduser(chemin)))


def _branche_de(cwd: str) -> str:
    try:
        sortie = subprocess.run(["git", "-C", cwd, "symbolic-ref", "--quiet", "--short", "HEAD"],
                                capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return ""
    return sortie.stdout.strip()


def _cible_orca(valeur: str, cwd: str) -> str:
    if valeur in COURANT:
        return cwd
    genre, _, reste = valeur.partition(":")
    if genre == "path":
        return _absolu(reste, cwd)
    if genre == "id" and "::" in reste:
        return _absolu(reste.split("::", 1)[1], cwd)
    if genre == "branch":
        return cwd if reste and reste == _branche_de(cwd) else ""
    return INCONNU


def _cibles_orca(jetons: List[str], cwd: str) -> List[str]:
    cibles = []
    for i, jeton in enumerate(jetons):
        if jeton.startswith("--worktree="):
            valeur = jeton.split("=", 1)[1]
        elif jeton == "--worktree" and i + 1 < len(jetons):
            valeur = jetons[i + 1]
        else:
            continue
        cibles.append(_cible_orca(valeur, cwd))
    return [c for c in cibles if c]


def _cibles(commande: str, cwd: str) -> List[str]:
    try:
        jetons = shlex.split(commande, posix=True)
    except ValueError:
        jetons = commande.split()
    cibles = []
    for i in range(len(jetons) - 2):
        un, deux, trois = jetons[i:i + 3]
        if un.endswith("orca") and deux == "worktree" and trois in ("rm", "remove", "delete"):
            cibles += _cibles_orca(jetons[i + 3:], cwd)
        elif un == "worktree" and deux == "remove" and not jetons[i - 1].endswith("orca"):
            args = [j for j in jetons[i + 2:] if not j.startswith("-")]
            if args:
                cibles.append(_absolu(args[0], cwd))
    return cibles


def executer(entree: dict, ctx: Contexte) -> Optional[dict]:
    outil, cwd = entree.get("tool_input"), str(entree.get("cwd") or "")
    if entree.get("tool_name") != "Bash" or not isinstance(outil, dict) or not cwd:
        return None
    commande = outil.get("command")
    if not isinstance(commande, str) or "worktree" not in commande:
        return None
    ici = os.path.realpath(cwd)
    for cible in _cibles(commande, ici):
        if cible == INCONNU:
            return _refus(RAISON_INCONNU)
        if ici == cible or ici.startswith(cible + os.sep):
            return _refus(RAISON.format(cible=cible))
    return None


def _refus(raison: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": raison}}
