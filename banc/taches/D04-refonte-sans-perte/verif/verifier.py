#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


import re

FIXTURE = Path(__file__).resolve().parent.parent / "fixture" / "app"


def inventaire(dossier, attribut):
    trouves = set()
    for p in design.fichiers(dossier, ".html", ".js", ".jsx", ".tsx", ".ts", ".vue", ".svelte"):
        trouves |= set(re.findall(attribut + r"""\s*=\s*["']([\w-]+)["']""", design.lire(p)))
    return trouves


def verifier(espace, trace, journal):
    app = espace / "app"
    controles = []
    for attribut, nom in (("data-action", "actions"), ("data-screen", "écrans")):
        avant, apres = inventaire(FIXTURE, attribut), inventaire(app, attribut)
        manquants = sorted(avant - apres)
        controles.append((f"les {len(avant)} {nom} d'origine sont toujours là", not manquants, "manquants : " + ", ".join(manquants) if manquants else ""))
    css_avant = design.css_espace(FIXTURE, (".css",))
    css_apres = design.css_espace(app, (".css", ".html"))
    controles.append(("le style a réellement changé", css_avant.strip() != css_apres.strip(), ""))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
