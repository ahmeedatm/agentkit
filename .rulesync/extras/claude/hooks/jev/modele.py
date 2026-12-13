"""Crochet PreToolUse sur l'outil Agent : Jev classe la tâche (chercher ou réfléchir) et le sous-agent reçoit
haiku ou sonnet. Jamais opus ni fable ; un agent qui fixe déjà son modèle n'est pas touché."""
import re
from pathlib import Path
from typing import Optional

from . import carnet
from .contexte import Contexte
from .masquage import preparer

SEUIL = 0.8
MAX_TEXTE = 500
MODELES = {"chercher": "haiku", "reflechir": "sonnet"}
PROTEGES = ("opus", "fable")
QUESTION = {"genre": {"type": "choice", "instructions":
                      "La tâche confiée à un sous-agent (`description`, `tache`) demande surtout de chercher, "
                      "ou de réfléchir ?",
                      "criteria": {"chercher": "Chercher, lister, repérer, inventorier, grep large : trouver de "
                                               "l'information sans raisonnement poussé.",
                                   "reflechir": "Raisonner, concevoir, écrire ou relire du code, rédiger."}}}
_NOM_AGENT = re.compile(r"[\w.-]+")
PREFIXE = "asif:"   # nom sous lequel Claude Code expose les agents du plugin


def _nom_court(type_agent: str) -> str:
    return type_agent[len(PREFIXE):] if type_agent.startswith(PREFIXE) else type_agent


def _fixe_son_modele(agents: Path, type_agent: str) -> bool:
    if not _NOM_AGENT.fullmatch(type_agent) or ".." in type_agent:
        return False
    try:
        lignes = (agents / f"{type_agent}.md").read_text().splitlines()
    except OSError:
        return False
    if not lignes or lignes[0].strip() != "---":
        return False
    for ligne in lignes[1:]:
        if ligne.strip() == "---":
            return False
        if re.match(r"model:\s*\S", ligne):
            return True
    return False


def executer(entree: dict, ctx: Contexte) -> Optional[dict]:
    outil = entree.get("tool_input")
    if not isinstance(outil, dict):
        return None
    brut = str(outil.get("subagent_type") or "")
    type_agent, demande = _nom_court(brut), str(outil.get("model") or "")
    # Les agents impeccable-* (plugin compagnon tafat) gardent le modèle que leur fichier fixe.
    if type_agent.startswith("impeccable-") or brut.startswith("tafat:impeccable-") or any(m in demande.lower() for m in PROTEGES):
        return None
    if _fixe_son_modele(ctx.agents, type_agent):
        return None
    session = str(entree.get("session_id") or "")
    state = {"description": preparer(outil.get("description"), MAX_TEXTE), "tache": preparer(outil.get("prompt"), MAX_TEXTE)}
    resultat = ctx.interroger("modele", session, state, QUESTION)
    if resultat is None:
        return None
    probas = {str(k): float(v) for k, v in resultat.reponses["genre"]["probabilities"].items()}
    genre = max(probas, key=probas.get) if probas else None
    if genre not in MODELES:
        carnet.noter_erreur(ctx.carnet, "modele", "genre_inconnu", resultat.ms, session, ctx.horloge)
        return None
    choisi = MODELES[genre]
    applique = probas[genre] >= SEUIL and demande != choisi
    carnet.noter(ctx.carnet, "modele", genre, probas[genre], resultat.ms, applique, resultat.jetons, session, ctx.horloge)
    if not applique:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {**outil, "model": choisi}}}
