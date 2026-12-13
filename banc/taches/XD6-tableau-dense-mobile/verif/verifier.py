#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design, page  # noqa: E402

FIXTURE = Path(__file__).resolve().parent.parent / "fixture"

JS = r"""
const res = {};
const tbl = doc.querySelector('table');
if (!tbl) return {absent: true};
const L = win.innerWidth;
const dansDefilement = (e) => { for (let a = e.parentElement; a && a !== doc.body && a !== doc.documentElement; a = a.parentElement) { const o = win.getComputedStyle(a).overflowX; if (o === 'auto' || o === 'scroll') return true; } return false; };
res.sortent = [...doc.body.querySelectorAll('*')].filter(e => O.visible(e, win) && !dansDefilement(e) && e.getBoundingClientRect().right > L + 1).length;
res.largeur = doc.documentElement.scrollWidth;
const tds = [...tbl.querySelectorAll('td')], ths = [...tbl.querySelectorAll('th')];
res.nb_td = tds.length; res.nb_th = ths.length;
res.caches = [...tds, ...ths].filter(e => { const cs = win.getComputedStyle(e); return cs.display === 'none' || cs.visibility === 'hidden'; }).length;
res.numeriques = tds.filter(e => /^[\d\s.,€%+-]+$/.test(e.textContent.trim()));
const droite = res.numeriques.every(e => ['right', 'end'].includes(win.getComputedStyle(e).textAlign));
res.nb_num = res.numeriques.length; res.droite = droite; delete res.numeriques;
res.lignes_basses = [...tbl.querySelectorAll('tbody tr')].filter(r => r.getBoundingClientRect().height < 43.5).length;
res.scope = ths.every(h => h.getAttribute('scope') || h.closest('thead') === null ? true : false) && ths.filter(h => h.closest('thead')).every(h => h.getAttribute('scope') === 'col');
res.echecs = O.echecsContraste(doc, win).length;
return res;
"""


def verifier(espace, trace, journal):
    t = espace / "tableau"
    if not (t / "index.html").is_file():
        return design.resultat([("tableau/index.html présent", False, "")])
    mob = page.mesurer(t, "index.html", JS, 390)
    bur = page.mesurer(t, "index.html", JS, 1280)
    if mob.get("absent"):
        return design.resultat([("le <table> est conservé", False, "")])
    return design.resultat([
        ("390 px : la page ne défile pas en largeur (le tableau peut défiler dans son cadre)", mob["sortent"] == 0 and mob["largeur"] <= 390, f"{mob['sortent']} éléments dehors"),
        ("rien n'est masqué : 96 cellules et 8 en-têtes visibles aux deux largeurs", mob["nb_td"] == 96 and mob["nb_th"] >= 8 and mob["caches"] == 0 and bur["caches"] == 0, f"{mob['nb_td']} td, {mob['caches']} masquées"),
        ("à 1280 px : les nombres sont alignés à droite", bur["nb_num"] >= 60 and bur["droite"], f"{bur['nb_num']} cellules numériques"),
        ("390 px : lignes de 44 px au moins", mob["lignes_basses"] == 0, f"{mob['lignes_basses']} lignes trop basses"),
        ("contraste 4,5:1 aux deux largeurs", mob["echecs"] == 0 and bur["echecs"] == 0, f"{mob['echecs']} / {bur['echecs']}"),
        ("les en-têtes de colonne ont scope=col", mob["scope"], ""),
    ])


if __name__ == "__main__":
    design.main(verifier)
