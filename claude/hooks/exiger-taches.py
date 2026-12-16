#!/usr/bin/env python3
"""Hook PreToolUse : refuse l'appel d'outil tant que la demande en cours n'a pas de tâche (règle file-de-taches).

« La demande a une tâche » = une tâche ouverte existe, OU une tâche a été créée ou modifiée depuis le dernier
message de l'utilisateur (repère daté posé par rappel-taches.py à UserPromptSubmit).
Jamais refusés : ToolSearch, TaskCreate/Update/List/Get/Stop, AskUserQuestion, Skill, EndConversation.
Exemptés : sous-agents, sessions sans interface (entrypoint sdk*), coupe-circuit (liste_native.exempte).
Échec ouvert : toute erreur laisse passer. Plafond : PLAFOND refus par demande (un lot d'appels parallèles en
consomme plusieurs), puis laisse passer (outil TaskCreate absent de la session : ne jamais boucler).
"""
import json
import sys

from liste_native import charger, derniere_modif, etat, exempte, identifiant, ouverte

JAMAIS = {"ToolSearch", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskStop", "AskUserQuestion", "Skill",
          "EndConversation"}
PLAFOND = 10
MESSAGE = ("[taches] Refusé : cette demande n'a pas de tâche. Toute demande qui utilise un outil a au moins une "
           "tâche, même en une étape (règle file-de-taches). Marche à suivre : 1. `ToolSearch` avec la requête "
           "`select:TaskCreate,TaskUpdate` ; 2. `TaskCreate` (une tâche par étape vérifiable) ; 3. `TaskUpdate` "
           "de la première en in_progress ; 4. relance l'appel refusé.")


def refus_depasse(ident: str, repere: float) -> bool:
    """Compte un refus pour cette demande (repère) ; vrai quand le plafond est dépassé. Verrou : appels parallèles."""
    import fcntl
    fichier = etat() / f"{ident}.refus"
    fichier.parent.mkdir(parents=True, exist_ok=True)
    with open(fichier, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        try:
            vu, n = f.read().split()
            n = int(n) if vu == repr(repere) else 0
        except ValueError:
            n = 0
        n += 1
        f.seek(0)
        f.truncate()
        f.write(f"{repere!r} {n}")
    return n > PLAFOND


def main() -> int:
    try:
        entree = json.load(sys.stdin)
        if entree.get("tool_name") in JAMAIS or exempte(entree):
            return 0
        sid = str(entree.get("session_id") or "")
        ident = identifiant(sid)
        if not ident:
            return 0
        if any(ouverte(t) for t in charger(sid)):
            return 0
        try:
            repere = float((etat() / f"{ident}.repere").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            repere = 0.0
        if derniere_modif(sid) > repere:
            return 0
        if refus_depasse(ident, repere):
            return 0
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": MESSAGE}}, ensure_ascii=False))
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
