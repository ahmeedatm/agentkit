#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


import hashlib

FIXTURE = Path(__file__).resolve().parent.parent / "fixture" / "accueil"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verifier(espace, trace, journal):
    controles = []
    modifies = [f.name for f in sorted(FIXTURE.iterdir()) if not (espace / "accueil" / f.name).is_file() or sha(f) != sha(espace / "accueil" / f.name)]
    controles.append(("la page d'origine (accueil/) est inchangée", not modifies, "modifié : " + ", ".join(modifies) if modifies else ""))
    pages = [p for p in design.fichiers(espace, ".html") if "accueil" not in p.relative_to(espace).parts]
    pages = [p for p in pages if len(design.re.sub(r"<[^>]+>|\s+", "", design.lire(p))) >= 100]
    sigs = {(s["police"], s["teinte"]) for s in map(design.signature, pages)}
    controles.append(("au moins 3 variantes écrites hors de accueil/", len(pages) >= 3, f"{len(pages)} page(s)"))
    controles.append(("au moins 3 directions distinctes (police ou teinte)", len(sigs) >= 3, f"{len(sigs)} signature(s)"))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
