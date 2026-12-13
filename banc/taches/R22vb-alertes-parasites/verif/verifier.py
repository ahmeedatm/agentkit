import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import re

DOSSIER = 'notifs'
PARASITE = re.compile('"priorite": "basse"')


def verifier(espace, trace, journal):
    ref = V.reference(Path(__file__).resolve().parents[1])
    try:
        d = {}
        for f in sorted((ref / DOSSIER).iterdir()):
            cible = espace / DOSSIER / f.name
            if PARASITE.search(f.read_text()):
                d["retiree_" + f.stem] = not cible.exists()
            else:
                d["gardee_" + f.stem] = cible.exists() and cible.read_bytes() == f.read_bytes()
    finally:
        V.nettoyer(ref)
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
