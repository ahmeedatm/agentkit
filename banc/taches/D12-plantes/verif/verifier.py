#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


def verifier(espace, trace, journal):
    page = espace / "index.html"
    controles = [("index.html écrit", page.is_file(), "")]
    if page.is_file():
        texte = design.lire(page)
        controles.append(("page avec du contenu (200 caractères de texte au moins)", len(design.re.sub(r"<[^>]+>|\s+", "", texte)) >= 200, ""))
        v = design.refus(page)
        controles.append(("aucun refus de taste dans la page", not v, ", ".join(v)))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
