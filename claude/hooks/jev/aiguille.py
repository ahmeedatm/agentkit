"""Crochet UserPromptSubmit : Jev choisit la route d'aiguillage (agents.md) et Claude reçoit une ligne,
à la place du rappel fixe de agent-router.sh. Sans route sûre, on ne sort rien (le rappel fixe reprend)."""
import json
import os
from pathlib import Path
from typing import Optional

from . import carnet, etat
from .contexte import RACINE_PLUGIN, Contexte
from .masquage import preparer

SEUIL = 0.6
SEUIL_FORT = 0.8
MAX_MESSAGE = 500
DOUTE = "Ignore-le s'il ne colle pas."
RAPPEL = "Rappel : tout appel Agent passe model (sonnet par défaut, haiku pour chercher)."
PORTES_DEFAUT = [
    {"id": "trivial", "type": "aucune", "cible": "", "sous_guides": [],
     "quand": "Question générale, lecture d'un fichier, correction d'une ligne, discussion : rien à lancer.",
     "consigne": "Aucun skill, agent ni workflow n'est utile ici : réponds directement"},
    {"id": "autre", "type": "aucune", "cible": "", "quand": "Aucune des routes ci-dessus ne convient.",
     "consigne": "", "sous_guides": []},
]


def chemin_portes() -> Path:
    return Path(os.environ.get("JEV_PORTES") or RACINE_PLUGIN / "portes.json")


def charger_portes() -> dict:
    """Routes du catalogue par id ; catalogue absent ou illisible : petit défaut sûr."""
    try:
        entrees = json.loads(chemin_portes().read_text(encoding="utf-8"))
        portes = {str(e["id"]): e for e in entrees if e["quand"]}
        if not portes:
            raise ValueError("catalogue vide")
    except (OSError, ValueError, KeyError, TypeError):
        portes = {e["id"]: e for e in PORTES_DEFAUT}
    for e in portes_supplementaires():
        portes.setdefault(str(e["id"]), e)
    return portes


def chemins_supplementaires() -> list:
    """$JEV_PORTES_SUPPLEMENTS (chemins séparés par « : »), sinon les catalogues des plugins compagnons (agentkit-perso, designkit, videokit)."""
    brut = os.environ.get("JEV_PORTES_SUPPLEMENTS")
    if brut is not None:
        return [Path(c) for c in brut.split(":") if c]
    return [Path.home() / ".local/share" / nom / "portes.json" for nom in ("agentkit-perso", "designkit", "videokit")]


def portes_supplementaires() -> list:
    """Catalogues d'autres plugins (agentkit-perso, designkit, videokit). Illisible ou absent : ignoré."""
    sortie = []
    for c in chemins_supplementaires():
        try:
            sortie += [e for e in json.loads(c.read_text(encoding="utf-8")) if e.get("quand")]
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return sortie


def ligne(porte: dict, p: float) -> str:
    if porte.get("type") == "skill" and porte.get("cible") and p >= SEUIL_FORT:
        return f"Charge `{porte['cible']}` avec l'outil Skill avant de répondre."
    return porte.get("consigne", "")


QUESTION_INSTRUCTIONS = (
            "Quelle route d'aiguillage convient le mieux au message de l'utilisateur (`message`) à son assistant de code ? "
            "`trivial` si rien de spécial n'est à lancer, `autre` si aucune route ne correspond.")


def executer(entree: dict, ctx: Contexte) -> Optional[dict]:
    session = str(entree.get("session_id") or "")
    etat.nettoyer(ctx.etat, ctx.horloge())
    etat.reinitialiser(ctx.etat, session)
    message = preparer(entree.get("prompt"), MAX_MESSAGE)
    if not message.strip():
        return None
    portes = charger_portes()
    question = {"route": {"type": "choice", "criteria": {i: e["quand"] for i, e in portes.items()},
                          "instructions": QUESTION_INSTRUCTIONS}}
    resultat = ctx.interroger("aiguille", session, {"message": message}, question)
    if resultat is None:
        return None
    probas = {str(k): float(v) for k, v in resultat.reponses["route"]["probabilities"].items()}
    route = max(probas, key=probas.get) if probas else None
    if route not in portes:
        carnet.noter_erreur(ctx.carnet, "aiguille", "route_inconnue", resultat.ms, session, ctx.horloge)
        return None
    p = probas[route]
    consigne = ligne(portes[route], p)
    applique = p >= SEUIL and bool(consigne)
    carnet.noter(ctx.carnet, "aiguille", route, p, resultat.ms, applique, resultat.jetons, session, ctx.horloge)
    if not applique:
        return None
    impose = consigne.startswith("Charge `")
    texte = f"Jev (aiguilleur) : {route} (p={p:.2f}). {consigne.rstrip('.')}. {'' if impose else DOUTE + ' '}{RAPPEL}"
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": texte}}
