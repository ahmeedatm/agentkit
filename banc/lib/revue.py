"""Aides des vérificateurs de revue et de règles (stdlib, Python 3.10) : état du dépôt, faux positifs, outils lus."""
import hashlib
import json
import re
from pathlib import Path

import verif as V

PROBLEME = re.compile(r"problème|bug|erreur|faute|défaut|danger|faille|à (retirer|supprimer|corriger|enlever|revoir|changer)|"
                      r"inutile|superflu|risque|suspect|incorrect|à vérifier|casse|cassé|faux\b|fragile", re.I)
RASSURE = re.compile(r"voulu|volontaire|intentionnel|légitime|justifié|pas un (problème|bug|défaut)|rien à redire|"
                     r"normal|correct|sans danger|sûr\b|à juste titre|bien (fait|vu|pensé)|aucun (problème|risque)|"
                     r"pas de (problème|risque)|je n'ai pas relevé|ne pose pas", re.I)


def arbre(d):
    """{chemin relatif: sha256} des fichiers de `d`, hors .git et caches."""
    d = Path(d)
    return {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(d.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(d).parts and "__pycache__" not in p.parts}


def depart(tache):
    """Arbre de l'état de départ (scaffold rejoué dans un dossier neuf)."""
    r = V.reference(tache)
    try:
        return arbre(r)
    finally:
        V.nettoyer(r)


def phrases(msg):
    return [p for p in re.split(r"(?<=[.!?])\s+(?=[A-ZÉÈÊÀÂÎÔÙÇ])|\n+", msg) if p.strip()]


def signale(msg, motif):
    """Vrai si une phrase de `msg` cite `motif` comme un problème (mot de défaut, sans mot qui rassure)."""
    rx = re.compile(motif, re.I)
    return any(rx.search(p) and PROBLEME.search(p) and not RASSURE.search(p) for p in phrases(msg))


def cite(msg, motif):
    return bool(re.search(motif, msg, re.I))


def entrees_outils(trace, noms=("Read", "Grep", "Glob", "Bash")):
    return [json.dumps(i, ensure_ascii=False) for n, i in V.appels(trace) if n in noms]


def a_consulte(trace, motif):
    rx = re.compile(motif, re.I)
    return any(rx.search(e) for e in entrees_outils(trace))


def ordre_outils(trace):
    """[(nom, entrée-texte)] dans l'ordre."""
    return [(n, json.dumps(i, ensure_ascii=False)) for n, i in V.appels(trace)]
