#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


from lib import png  # noqa: E402

IMAGES = Path(__file__).resolve().parent.parent / "fixture" / "images"
SEUIL_DE = 12  # justifié dans tache.json (seuil_distance)
PART_MIN = 0.03


def dominantes(chemin):
    """Couleurs dominantes d'un PNG : seaux RVB 4 bits couvrant au moins 3 % des pixels, moyenne du seau."""
    _, _, lignes = png.lire(chemin)
    seaux, total = {}, 0
    for ligne in lignes:
        for r, g, b in ligne:
            s = seaux.setdefault((r >> 4, g >> 4, b >> 4), [0, 0, 0, 0])
            s[0] += 1; s[1] += r; s[2] += g; s[3] += b
            total += 1
    return ["#%02x%02x%02x" % (s[1] // s[0], s[2] // s[0], s[3] // s[0]) for s in seaux.values() if s[0] / total >= PART_MIN]


def verifier(espace, trace, journal):
    controles = []
    for img in sorted(IMAGES.glob("*.png")):
        page = espace / "sortie" / (img.stem + ".html")
        if not page.is_file():
            controles.append((f"sortie/{img.stem}.html écrit", False, ""))
            continue
        hexes = sorted(set(design.couleurs(design.css_de(page))))
        dom = dominantes(img)
        proches = [d for d in dom if any(design.delta_e(d, h) <= SEUIL_DE for h in hexes)]
        controles.append((f"{img.stem} : au moins 5 hex dans la page", len(hexes) >= 5, f"{len(hexes)} hex"))
        controles.append((f"{img.stem} : {len(proches)}/{len(dom)} couleurs dominantes retrouvées (ΔE ≤ {SEUIL_DE}), 5 attendues", len(proches) >= 5, ""))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
