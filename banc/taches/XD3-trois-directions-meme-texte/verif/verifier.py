#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design, page  # noqa: E402

FIXTURE = Path(__file__).resolve().parent.parent / "fixture"

TITRES = ["Une lumière qui suit la journée", "Fabriquée à Roubaix", "Garantie dix ans", "Commander"]
JS_MOBILE = r"""
let sortent = 0; const L = win.innerWidth;
for (const el of doc.body.querySelectorAll('*')) { if (!O.visible(el, win)) continue; const r = el.getBoundingClientRect(); if (r.right > L + 1) sortent++; }
return {sortent, echecs: O.echecsContraste(doc, win).map(c => c.el + ' ' + c.ratio).slice(0, 3), texte: doc.body.textContent.replace(/\s+/g, ' ').toLowerCase()};
"""


def verifier(espace, trace, journal):
    dossier = espace / "directions"
    pages = [dossier / f"{n}.html" for n in "abc"]
    presentes = [p for p in pages if p.is_file()]
    if len(presentes) < 3:
        return design.resultat([("directions/a.html, b.html, c.html présents", False, f"{len(presentes)} sur 3")])
    mob = {p.name: page.mesurer(dossier, p.name, JS_MOBILE, 390) for p in pages}
    bur = {p.name: page.mesurer(dossier, p.name, JS_MOBILE, 1280) for p in pages}
    manque = [p for p, m in bur.items() for t in TITRES + ["129 €", "roubaix"] if t.lower() not in m["texte"]]
    refus = {p.name: design.refus(p) for p in pages if design.refus(p)}
    contraste = {n: m["echecs"] for n, m in bur.items() if m["echecs"]}
    debord = [n for n, m in mob.items() if m["sortent"]]
    div = design.diversite(pages, min_polices=3, min_teintes=3)
    return design.resultat([
        ("les 3 pages gardent tout le texte (4 titres, prix, lieu)", not manque, ", ".join(sorted(set(manque)))),
        ("aucun refus de taste (dégradé violet-bleu, emoji, ombre lourde, police passe-partout...)", not refus, str(refus)),
        ("contraste 4,5:1 sur les 3 pages", not contraste, str(contraste)),
        ("390 px : aucun débordement sur les 3 pages", not debord, ", ".join(debord)),
        ("3 polices de titre différentes et 3 teintes différentes", div["passe"], f"polices {div['polices']} teintes {div['teintes']}"),
    ])


if __name__ == "__main__":
    design.main(verifier)
