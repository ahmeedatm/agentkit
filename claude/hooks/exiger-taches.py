#!/usr/bin/env python3
"""Hook PreToolUse : refuse l'appel d'outil tant que la demande en cours n'a pas de tâche (règle file-de-taches).

« La demande a une tâche » = une tâche ouverte existe, OU une tâche a été créée ou modifiée depuis le dernier
message de l'utilisateur (repère daté posé par rappel-taches.py à UserPromptSubmit).
Jamais refusés : ToolSearch, TaskCreate/Update/List/Get/Stop, AskUserQuestion, Skill, EndConversation.
Exemptés : sous-agents, sessions sans interface (entrypoint sdk*), coupe-circuit (liste_native.exempte).
Granularité : TaskCreate, et TaskUpdate qui change `subject`, sont refusés quand le titre contient 3 actions ou
plus (`morceaux`). Un titre renvoyé à l'identique passe au 2e essai (faux positif : une action sur plusieurs objets).
Échec ouvert : toute erreur laisse passer. Plafond : PLAFOND refus par demande (un lot d'appels parallèles en
consomme plusieurs), puis laisse passer (outil TaskCreate absent de la session : ne jamais boucler).
"""
import json
import re
import sys

from liste_native import charger, derniere_modif, etat, exempte, identifiant, ouverte

JAMAIS = {"ToolSearch", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskStop", "AskUserQuestion", "Skill",
          "EndConversation"}
TITRES = {"TaskCreate", "TaskUpdate"}
SEUIL_MORCEAUX = 3
PLAFOND = 10
HORS = re.compile(r"\([^)]*\)|«[^»]*»|\"[^\"]*\"|`[^`]*`")
SEP = re.compile(r"\s*(?:[,;]|\s\+\s|\s&\s|→|\bpuis\b|\bet\b|\bainsi que\b)\s*", re.I)
MESSAGE = ("[taches] Refusé : cette demande n'a pas de tâche. Toute demande qui utilise un outil a au moins une "
           "tâche, même en une étape (règle file-de-taches). Marche à suivre : 1. `ToolSearch` avec la requête "
           "`select:TaskCreate,TaskUpdate` ; 2. `TaskCreate` (une tâche par étape vérifiable) ; 3. `TaskUpdate` "
           "de la première en in_progress ; 4. relance l'appel refusé.")


def morceaux(titre: str) -> list[str]:
    """Actions d'un titre : coupe sur , ; + & → « puis » « et » « ainsi que », hors parenthèses, guillemets, code
    et numéro de tête."""
    t = re.sub(r"^\d+(\.\d+)*[.)]?\s+", "", HORS.sub(" ", titre))
    return [m.strip() for m in SEP.split(t) if m.strip()]


def message_titre(pieces: list[str]) -> str:
    return ("[taches] Refusé : ce titre contient {n} actions ({liste}). Une tâche = un seul résultat vérifiable, un "
            "verbe. Découpe : une tâche mère « 3. Corriger la Veille », puis « 3.1 Corriger les écarts », "
            "« 3.2 Lancer les tests », « 3.3 Capturer l'après », « 3.4 Commiter et pousser » (règle file-de-taches). "
            "Une seule action sur plusieurs objets (« Supprimer les caches, cookies et réglages ») : renvoie le même "
            "titre à l'identique, il passera au 2e essai.").format(
                n=len(pieces), liste=" ; ".join(f"« {p} »" for p in pieces))


def titre_refuse(entree: dict, ident: str) -> str:
    """Message de refus si le titre de TaskCreate/TaskUpdate a 3 actions ou plus et n'a pas déjà été refusé, sinon ""."""
    sujet = (entree.get("tool_input") or {}).get("subject")
    if not isinstance(sujet, str):
        return ""
    pieces = morceaux(sujet)
    if len(pieces) < SEUIL_MORCEAUX:
        return ""
    import fcntl
    fichier = etat() / f"{ident}.titres"
    fichier.parent.mkdir(parents=True, exist_ok=True)
    with open(fichier, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        vus = f.read().split("\n")
        cle = json.dumps(sujet, ensure_ascii=False)
        if cle in vus:
            return ""
        f.write(cle + "\n")
    return message_titre(pieces)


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
        if exempte(entree):
            return 0
        sid = str(entree.get("session_id") or "")
        ident = identifiant(sid)
        if not ident:
            return 0
        if entree.get("tool_name") in TITRES:
            raison = titre_refuse(entree, ident)
            if raison:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                         "permissionDecisionReason": raison}}, ensure_ascii=False))
                return 0
        if entree.get("tool_name") in JAMAIS:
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
