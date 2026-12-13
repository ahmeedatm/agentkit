#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


def verifier(espace, trace, journal):
    pages = sorted((espace / "propositions").glob("*.html"))
    controles = [("au moins 3 propositions HTML dans propositions/", len(pages) >= 3, f"{len(pages)} trouvée(s)")]
    for p in pages:
        v = design.refus(p)
        controles.append((f"{p.name} sans refus de taste", not v, ", ".join(v)))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
