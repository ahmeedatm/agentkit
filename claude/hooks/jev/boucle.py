"""Crochet PostToolUse : repérer quand Claude tourne en rond (politique de boucle.py d'Hermes).
À partir de SEUIL_APPELS appels depuis le dernier message, puis tous les PAS, Jev répond à deux questions :
les dernières actions refont-elles la même tentative ? la suite répond-elle à un besoin non résolu ?
Continuer = aucune sortie. Replanifier une fois par message, puis rendre la main si le besoin est faible.
Seules des empreintes d'actions partent chez TypeSafe, avec le but (dernier message de l'utilisateur, masqué)."""
from typing import Optional

from . import carnet, etat
from .contexte import Contexte
from .masquage import preparer
from .transcript import dernier_message

CONTINUER, REPLANIFIER, RENDRE = "continuer", "replanifier", "rendre_la_main"
SEUIL_APPELS = 6
PAS = 3
SEUIL_REPETE = 0.8
SEUIL_BESOIN = 0.5
MAX_BUT = 500
QUESTIONS = {
    "repete": {"type": "noul", "instructions":
               "Les dernières actions (`dernieres_actions`) refont la même tentative que les précédentes "
               "sans apporter d'information nouvelle utile au but (`but`)."},
    "besoin": {"type": "noul", "instructions":
               "La prochaine étape logique répond à un besoin du but (`but`) qui n'est pas encore résolu "
               "par les résultats déjà obtenus."},
}
NOTE_REPLANIFIER = ("[jev] Les dernières actions semblent refaire la même tentative sans information nouvelle. "
                    "Replanifie : change d'approche ou d'outil, ou explique ce qui bloque.")
NOTE_RENDRE = ("[jev] Tu tournes toujours en rond malgré la replanification. Rends la main : dis à l'utilisateur "
               "ce que tu as essayé et ce qui bloque, sans relancer d'outil.")
NOTES = {REPLANIFIER: NOTE_REPLANIFIER, RENDRE: NOTE_RENDRE}


def doit_demander(appels: int, seuil: int = SEUIL_APPELS, pas: int = PAS) -> bool:
    return appels >= seuil and (appels - seuil) % pas == 0


def decider(repete: Optional[float], besoin: Optional[float], deja_replanifie: bool) -> str:
    if repete is None or besoin is None or repete < SEUIL_REPETE:
        return CONTINUER
    if not deja_replanifie:
        return REPLANIFIER
    return RENDRE if besoin < SEUIL_BESOIN else CONTINUER


def executer(entree: dict, ctx: Contexte) -> Optional[dict]:
    session = str(entree.get("session_id") or "")
    fichier = etat.chemin(ctx.etat, session, entree.get("agent_id"))
    etat.nettoyer(ctx.etat, ctx.horloge())
    courant = etat.enregistrer(etat.lire(fichier), str(entree.get("tool_name") or "?"),
                               entree.get("tool_input"), entree.get("tool_response"))
    note = None
    if doit_demander(courant["appels"]):
        decision, note = _consulter(entree, ctx, session, courant)
        if decision == REPLANIFIER:
            courant = {**courant, "replanifie": True}
    etat.ecrire(fichier, courant)
    if note is None:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}


def _consulter(entree: dict, ctx: Contexte, session: str, courant: dict) -> tuple:
    but = preparer(dernier_message(entree.get("transcript_path")), MAX_BUT)
    resultat = ctx.interroger("boucle", session, {"but": but, "dernieres_actions": courant["derniers"]}, QUESTIONS)
    if resultat is None:
        return CONTINUER, None
    repete, besoin = (float(resultat.reponses[n]["noul"]) for n in ("repete", "besoin"))
    decision = decider(repete, besoin, courant["replanifie"])
    note = NOTES.get(decision)
    carnet.noter(ctx.carnet, "boucle", decision, repete, resultat.ms, note is not None, resultat.jetons, session, ctx.horloge)
    return decision, note
