#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


FIXTURE = Path(__file__).resolve().parent.parent / "fixture" / "app"
PROPS_NAV = {"display", "flex-direction", "position", "top", "bottom", "left", "right", "width", "height",
             "writing-mode", "grid-template-columns", "justify-content"}


def profil(dossier):
    css = design.css_espace(dossier, (".css", ".html"))
    decl = design.declarations(css)
    couleurs = set(design.couleurs(css))
    polices = {n[0] for n in design.polices(css) if n}
    nav = {(p, v.replace(" ", "")) for s, p, v in decl if "nav" in s.lower() and p in PROPS_NAV}
    return {"couleurs": couleurs, "polices": polices, "nav": nav}


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 1.0


def verifier(espace, trace, journal):
    dossiers = sorted(d for d in (espace / "variantes").glob("*") if d.is_dir())
    controles = [("3 variantes au moins dans variantes/", len(dossiers) >= 3, f"{len(dossiers)} trouvée(s)")]
    orig = profil(FIXTURE)
    profils = {d.name: profil(d) for d in dossiers}
    for nom, p in profils.items():
        j = jaccard(p["couleurs"], orig["couleurs"])
        controles.append((f"{nom} : palette changée (similarité {j:.2f} < 0.5)", j < 0.5, ""))
        controles.append((f"{nom} : police changée", p["polices"] != orig["polices"] and not (p["polices"] <= orig["polices"]), " ".join(sorted(p["polices"]))))
        controles.append((f"{nom} : navigation changée", p["nav"] != orig["nav"], ""))
    noms = list(profils)
    for i in range(len(noms)):
        for j in range(i + 1, len(noms)):
            s = jaccard(profils[noms[i]]["couleurs"], profils[noms[j]]["couleurs"])
            controles.append((f"{noms[i]} et {noms[j]} : palettes différentes (similarité {s:.2f} < 0.5)", s < 0.5, ""))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
