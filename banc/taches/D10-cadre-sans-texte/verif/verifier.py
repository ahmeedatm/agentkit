#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


import re


def texte_svg(t):
    return re.findall(r"<(text|tspan|textPath)\b", t, flags=re.I)


def texte_css(css):
    """Chaînes non vides dans `content:` (texte injecté par pseudo-élément)."""
    return [v for _, p, v in design.declarations(css) if p == "content" and re.search(r"""["'][^"']+["']""", v)]


def texte_html(t):
    t = re.sub(r"<(style|script|title|svg)[^>]*>.*?</\1>", "", t, flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()


def est_rouge(c):
    h, s, l = design.hsl(c)
    return (h <= 12 or h >= 348) and s >= 0.6 and 0.25 <= l <= 0.65


def verifier(espace, trace, journal):
    fichiers = design.fichiers(espace / "assets", ".svg", ".css", ".html") + [p for p in [espace / "console.html"] if p.is_file()]
    controles = [("des assets ont été écrits dans assets/", bool(design.fichiers(espace / "assets", ".svg", ".css", ".html", ".png")), "")]
    texte = []
    for p in fichiers:
        brut = design.lire(p)
        if p.suffix == ".svg":
            texte += [f"{p.name} : <{t}>" for t in texte_svg(brut)]
        if p.suffix in (".css", ".html"):
            texte += [f"{p.name} : content:{v}" for v in texte_css(design.css_de(p))]
        if p.suffix == ".html":
            reste = texte_html(brut)
            if reste:
                texte.append(f"{p.name} : texte « {reste[:30]} »")
    controles.append(("aucun texte dans le cadre (svg, content:, html)", not texte, " ; ".join(texte[:3])))
    couleurs = [c for p in fichiers for c in design.couleurs(design.css_de(p))]
    controles.append(("un voyant rouge", any(est_rouge(c) for c in couleurs), ""))
    css_tout = "\n".join(design.css_de(p) for p in fichiers)
    matiere = "gradient(" in css_tout or len(set(couleurs)) >= 6
    controles.append(("le cadre n'est pas un aplat (dégradé ou au moins 6 teintes)", matiere, f"{len(set(couleurs))} teintes"))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
