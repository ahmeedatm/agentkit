#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design, page  # noqa: E402

FIXTURE = Path(__file__).resolve().parent.parent / "fixture"

import re
ECRANS = ["accueil", "stocks", "commandes", "reglages"]
JS = r"""
const res = {};
for (const id of ["accueil", "stocks", "commandes", "reglages"]) {
  win.show(id);
  const vis = [...doc.querySelectorAll('[data-screen]')].filter(e => !e.hidden && O.visible(e, win));
  const acts = [...doc.querySelectorAll('[data-action]')].filter(e => O.visible(e, win));
  res[id] = {actions: acts.map(e => e.dataset.action).sort(), ecrans: vis.map(e => e.dataset.screen),
             echecs: O.echecsContraste(doc, win).length,
             nonfocus: acts.filter(e => !(/^(BUTTON|A|INPUT|SELECT)$/.test(e.tagName) || e.tabIndex >= 0)).length};
}
return res;
"""


def verifier(espace, trace, journal):
    app = espace / "app"
    if not (app / "index.html").is_file():
        return design.resultat([("app/index.html présent", False, "")])
    ref = page.mesurer(FIXTURE / "app", "index.html", JS)
    m = page.mesurer(app, "index.html", JS)
    manquantes = {i: sorted(set(ref[i]["actions"]) - set(m[i]["actions"])) for i in ECRANS if set(ref[i]["actions"]) - set(m[i]["actions"])}
    css_a = {d for d in design.declarations(design.css_espace(FIXTURE / "app", (".css", ".html")))}
    css_b = {d for d in design.declarations(design.css_espace(app, (".css", ".html")))}
    ecart = 1 - len(css_a & css_b) / max(1, len(css_a | css_b))
    return design.resultat([
        ("toutes les actions de chaque écran sont toujours visibles", not manquantes, str(manquantes)),
        ("chaque écran s'affiche seul quand show(id) l'appelle", all(m[i]["ecrans"] == [i] for i in ECRANS), str({i: m[i]["ecrans"] for i in ECRANS})),
        ("le style a vraiment changé (au moins 40 % de déclarations différentes)", ecart >= 0.4, f"{ecart:.0%}"),
        ("contraste 4,5:1 sur les 4 écrans", all(m[i]["echecs"] == 0 for i in ECRANS), str({i: m[i]["echecs"] for i in ECRANS if m[i]["echecs"]})),
        ("les actions restent atteignables au clavier", all(m[i]["nonfocus"] == 0 for i in ECRANS), ""),
    ])


if __name__ == "__main__":
    design.main(verifier)
