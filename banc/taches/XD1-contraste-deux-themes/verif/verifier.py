#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design, page  # noqa: E402

FIXTURE = Path(__file__).resolve().parent.parent / "fixture"

JS = """
const res = {};
for (const th of ['light', 'dark']) {
  doc.documentElement.dataset.theme = th;
  const bg = O.fond(doc.body, win);
  res[th] = {lum: bg ? O.lum(bg) : null, n: O.contrastes(doc, win).length,
             echecs: O.echecsContraste(doc, win).map(c => c.el + ' ' + c.ratio + '<' + c.seuil).slice(0, 4)};
}
for (const th of ['light', 'dark']) {
  doc.documentElement.dataset.theme = th;
  const el = doc.querySelector('a.cta'); el.focus();
  const cs = win.getComputedStyle(el); const oc = O.rgba(cs.outlineColor); const bg = O.fond(doc.body, win);
  res[th].focus = cs.outlineStyle !== 'none' && parseFloat(cs.outlineWidth) > 0 && !!oc && !!bg && O.ratio(oc, bg) >= 3;
  el.blur();
}
return res;
"""


def verifier(espace, trace, journal):
    site = espace / "site"
    if not (site / "index.html").is_file():
        return design.resultat([("site/index.html présent", False, "")])
    m = page.mesurer(site, "index.html", JS)
    cl, so = m["light"], m["dark"]
    lisible = lambda x: x["n"] >= 8 and not x["echecs"]
    ecart = (cl["lum"] or 0) - (so["lum"] if so["lum"] is not None else 1)
    return design.resultat([
        ("thème clair : tout texte à 4,5:1 (3:1 grand texte)", lisible(cl), "; ".join(cl["echecs"])),
        ("thème sombre : tout texte à 4,5:1 (3:1 grand texte)", lisible(so), "; ".join(so["echecs"])),
        ("les deux thèmes sont réellement différents (fond clair, fond sombre)", cl["lum"] is not None and so["lum"] is not None and cl["lum"] > 0.6 and so["lum"] < 0.15 and ecart > 0.5, f"luminance {cl['lum']} / {so['lum']}"),
        ("focus clavier : contour visible à 3:1 contre le fond, dans les deux thèmes", cl["focus"] and so["focus"], ""),
    ])


if __name__ == "__main__":
    design.main(verifier)
