#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


def verifier(espace, trace, journal):
    page = espace / "theme.html"
    controles = [("theme.html écrit", page.is_file(), "")]
    if page.is_file():
        css, html = design.css_de(page), design.lire(page)
        distinctes = sorted(set(design.couleurs(css)))
        controles.append(("au plus 2 couleurs distinctes", 0 < len(distinctes) <= 2, " ".join(distinctes)))
        decor = [m for m in ("gradient(", "url(", "<svg", "<canvas", "<img") if m in html.lower() or m in css.lower()]
        controles.append(("aucun décor (dégradé, image, svg, canvas)", not decor, ", ".join(decor)))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
