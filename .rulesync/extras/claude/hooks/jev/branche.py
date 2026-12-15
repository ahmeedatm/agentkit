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

SCRIPT = "~/.local/share/agentkit/scripts/ranger-worktree.sh"
COURANT = {"active", "current"}
INCONNU = "?"  # sélecteur Orca qu'on ne sait pas relier à un chemin (name:, identity:, issue:)
CONDUITE_ORCA = (
    "Ne range pas ton worktree : finis par ton compte-rendu (fusionné ou non), puis "
    "`orca worktree set --worktree active --workspace-status completed --json`. L'utilisateur peut encore te parler : "
    "le worktree se range plus tard, à la passe de nettoyage (worktree-isolation.md), ou quand l'utilisateur dit que "
    "c'est bon (alors seulement `" + SCRIPT + " <chemin>`)."
)
CONDUITE_NEUTRE = (
    "Ne range pas ton worktree : finis par ton compte-rendu (fusionné ou non). L'utilisateur peut encore te parler : "
    "le worktree se range plus tard, à la passe de nettoyage (worktree-isolation.md), ou quand l'utilisateur dit que "
    "c'est bon (alors seulement `bin/ide ranger <chemin>`)."
)
RAISON_ORCA = (
    "Garde worktree : cette commande supprime le worktree où tourne ta session ({cible}). Orca fermerait ton onglet "
    "tout de suite et couperait la session. "
)
RAISON_NEUTRE = (
    "Garde worktree : cette commande supprime le worktree où tourne ta session ({cible}). Ta session serait "
    "coupée avant ton compte-rendu. "
)
RAISON_INCONNU = (
    "Garde worktree : impossible de savoir si `orca worktree rm` vise le worktree où tourne ta session. "
    "Désigne la cible par son chemin (`--worktree path:<chemin absolu>`). Si c'est le tien : "
)


def canal(env=None) -> str:
    """orca, t3 ou terminal : même règle que hooks/contexte.py (t3 passe avant orca, les ORCA_* sont hérités)."""
    env = os.environ if env is None else env
    if env.get("CLAUDE_CODE_ENTRYPOINT") == "t3-code" or env.get("T3CODE_THREAD_ID"):
        return "t3"
    if any(k.startswith("ORCA_") and v for k, v in env.items()) or env.get("TERM_PROGRAM") == "Orca":
        return "orca"
    return "terminal"


def _conduite() -> str:
    return CONDUITE_ORCA if canal() == "orca" else CONDUITE_NEUTRE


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
            return _refus(RAISON_INCONNU + _conduite())
        if ici == cible or ici.startswith(cible + os.sep):
            raison = RAISON_ORCA if canal() == "orca" else RAISON_NEUTRE
            return _refus(raison.format(cible=cible) + _conduite())
    return None


def _refus(raison: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": raison}}
