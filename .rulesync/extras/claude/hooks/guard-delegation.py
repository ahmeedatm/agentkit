#!/usr/bin/env python3
"""PreToolUse (Agent|Task) : renvoie les sous-agents routés vers `sf deleguer` (agy, OpenCode).

Refuse le sous-agent Claude d'un rôle routé (chercher, ecrire, relire, rechercher) et donne la commande
à lancer. Laisse passer, une seule fois, l'appel qui suit un repli de `sf` (jeton + ligne de journal).
Inactif si `sf` est absent, si la session n'est pas interactive, ou si `~/.sf/deleguer/desactive` existe.
Échec ouvert : toute erreur laisse passer (comme `jev`).
"""
import json
import os
import re
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

PREFIXE = "asif:"
ROLES = {"code-scout": "chercher", "implementer": "ecrire", "tdd-guide": "ecrire",
         "code-reviewer": "relire", "chercheur": "rechercher", "doc-scout": "rechercher"}
VALIDITE = 30 * 60  # secondes : un jeton de repli plus vieux ne passe plus
_SUR = re.compile(r"[\w.-]+")


def dossier_deleguer(env=os.environ) -> Path:
    return Path(env.get("SF_HOME") or Path.home() / ".sf") / "deleguer"


def nom_court(type_agent: str) -> str:
    return type_agent[len(PREFIXE):] if type_agent.startswith(PREFIXE) else type_agent


def actif(base: Path, env=os.environ) -> bool:
    return (shutil.which("sf", path=env.get("PATH")) is not None
            and env.get("CLAUDE_CODE_SESSION_ATTENDED") == "1"
            and not (base / "desactive").exists())


def _ids_du_journal_en_repli(base: Path) -> dict:
    """id -> rôle pour chaque ligne de journal dont l'issue est `repli`."""
    ids = {}
    chemin = base / "journal.jsonl"
    if not chemin.exists():  # pas de journal : aucun jeton ne peut être vrai
        return ids
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        try:
            e = json.loads(ligne)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("issue") == "repli" and e.get("id"):
            ids[str(e["id"])] = str(e.get("role") or e.get("rôle") or "")
    return ids


def consommer_jeton(base: Path, session: str, role: str, maintenant: float) -> bool:
    """Prend un jeton valide du rôle (fichier récent, non utilisé, présent au journal) et le marque utilisé."""
    dossier = base / "repli" / session
    if not _SUR.fullmatch(session) or ".." in session or not dossier.is_dir():
        return False
    en_repli = _ids_du_journal_en_repli(base)
    for jeton in sorted(dossier.glob("*.json")):
        if maintenant - jeton.stat().st_mtime > VALIDITE or jeton.stem not in en_repli:
            continue
        try:
            contenu = json.loads(jeton.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(contenu, dict):
            continue
        role_journal = en_repli[jeton.stem]
        role_jeton = str(contenu.get("role") or contenu.get("rôle") or role_journal)
        if role_jeton != role or (role_journal and role_journal != role):
            continue
        try:
            jeton.rename(jeton.with_suffix(".utilise"))
        except OSError:
            continue  # pris par un autre appel au même instant
        return True
    return False


def noter(base: Path, role: str, session: str, decision: str, maintenant: float) -> None:
    """Carnet du hook : rôle, session, décision, jamais de texte. Ne gêne jamais Claude."""
    try:
        base.mkdir(parents=True, exist_ok=True)
        ts = datetime.fromtimestamp(maintenant, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(base / "hook.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": ts, "role": role, "session": session, "decision": decision},
                               ensure_ascii=False) + "\n")
    except OSError:
        pass


def message_refus(agent: str, role: str, cwd: str) -> str:
    dossier = cwd or "<worktree>"
    return (f"`{agent}` est un rôle routé (« {role} ») : le travail part d'abord chez agy ou OpenCode, "
            f"pour user moins le quota Claude. 1) Écris le brief dans un fichier. "
            f"2) Lance `sf deleguer {role} --dossier {dossier} --brief <fichier>` avec run_in_background. "
            f"3) À la notification, lis le rapport (une ligne dans le chat, le détail dans rapport.md). "
            f"4) Relance toi-même la preuve (tests et diff, ou grep du fait clé), puis note "
            f"`sf preuve <id> vert|rouge`. "
            f"Si la sortie dit `REPLI` : relance cet agent avec model sonnet, l'appel passera une fois.")


def decider(entree: dict, env=os.environ, maintenant=None) -> dict:
    """Rend la réponse du hook ({} = laisser passer)."""
    if entree.get("tool_name") not in ("Agent", "Task"):
        return {}
    outil = entree.get("tool_input")
    agent = nom_court(str((outil or {}).get("subagent_type") or "")) if isinstance(outil, dict) else ""
    role = ROLES.get(agent)
    base = dossier_deleguer(env)
    if role is None or not actif(base, env):
        return {}
    maintenant = time.time() if maintenant is None else maintenant
    session = str(entree.get("session_id") or env.get("CLAUDE_CODE_SESSION_ID") or "hors-session")
    if consommer_jeton(base, session, role, maintenant):
        noter(base, role, session, "repli", maintenant)
        return {}
    noter(base, role, session, "refus", maintenant)
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": message_refus(agent, role, str(entree.get("cwd") or "")),
    }}


def main():
    try:
        sortie = decider(json.load(sys.stdin))
    except Exception as e:  # échec ouvert : une panne du hook ne doit jamais bloquer Claude
        print(f"guard-delegation : {type(e).__name__}: {e}", file=sys.stderr)
        return
    if sortie:
        print(json.dumps(sortie, ensure_ascii=False))


if __name__ == "__main__":
    main()
