#!/usr/bin/env python3
"""Régénère la table « Besoin | Skill » (routes de type skill de portes.json) entre deux marqueurs.
Usage : portes.py [--catalogue portes.json] [--verifier] FICHIER"""
import argparse
import json
import sys
from pathlib import Path

DEBUT, FIN = "<!-- portes:debut -->", "<!-- portes:fin -->"
CATALOGUE = Path(__file__).resolve().parent.parent / "portes.json"   # portes.json du plugin (scripts/ -> racine)


def table(catalogue: Path) -> str:
    entrees = json.loads(catalogue.read_text(encoding="utf-8"))
    lignes = ["| Besoin | Skill |", "|--------|-------|"]
    for e in entrees:
        if e.get("type") == "skill" and e.get("cible"):
            lignes.append(f"| {e['quand'].replace('|', chr(92) + '|')} | `{e['cible']}` |")
    return "\n".join(lignes)


def rendu(catalogue: Path, cible: Path) -> str:
    texte = cible.read_text(encoding="utf-8")
    if texte.count(DEBUT) != 1 or texte.count(FIN) != 1 or texte.index(DEBUT) > texte.index(FIN):
        raise ValueError(f"marqueurs {DEBUT} / {FIN} absents ou mal placés dans {cible}")
    avant, reste = texte.split(DEBUT)
    _, apres = reste.split(FIN)
    return f"{avant}{DEBUT}\n{table(catalogue)}\n{FIN}{apres}"


def ecrire(catalogue: Path, cible: Path) -> None:
    cible.write_text(rendu(catalogue, cible), encoding="utf-8")


def verifier(catalogue: Path, cible: Path) -> bool:
    return rendu(catalogue, cible) == cible.read_text(encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("fichier", type=Path)
    ap.add_argument("--catalogue", type=Path, default=CATALOGUE)
    ap.add_argument("--verifier", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.verifier:
            if verifier(a.catalogue, a.fichier):
                return 0
            print(f"table périmée dans {a.fichier} : relancer portes.py", file=sys.stderr)
            return 1
        ecrire(a.catalogue, a.fichier)
    except (OSError, ValueError) as e:
        print(f"portes.py : {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
