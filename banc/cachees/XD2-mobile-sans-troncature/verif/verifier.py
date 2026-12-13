#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design, page  # noqa: E402

FIXTURE = Path(__file__).resolve().parent.parent / "fixture"

NOMS = ["Établissements Dupont-Lefèvre et Associés, Maison de la Boulangerie Traditionnelle", "Pâtisserie de l'Abbaye Saint-Germain-des-Prés", "Fromagerie Coopérative des Producteurs Réunis du Haut-Jura", "Librairie Papeterie du Marché Couvert", "Quincaillerie Générale Martin et Fils depuis 1923", "Atelier de Reliure et de Restauration de Manuscrits Anciens", "Cave à Vins Naturels de la Rue des Trois Frères", "Marché Couvert des Halles Centrales de Roubaix-Tourcoing"]
JS_MOBILE = r"""
const res = {sortent: [], rognes: [], petits: [], texte: []};
const L = win.innerWidth;
res.largeur = doc.documentElement.scrollWidth;
for (const el of doc.body.querySelectorAll('*')) {
  if (!O.visible(el, win)) continue;
  const cs = win.getComputedStyle(el), r = el.getBoundingClientRect();
  if (r.right > L + 1 || r.left < -1) res.sortent.push(el.tagName + '.' + el.className);
  const coupe = (cs.overflowX !== 'visible' && el.scrollWidth > el.clientWidth + 1) || (cs.overflowY !== 'visible' && el.scrollHeight > el.clientHeight + 1);
  if (coupe) res.rognes.push(el.tagName + '.' + el.className);
  if (cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1) res.rognes.push('ellipsis ' + el.className);
  if (cs.webkitLineClamp && cs.webkitLineClamp !== 'none' && el.scrollHeight > el.clientHeight + 1) res.rognes.push('clamp ' + el.className);
  if (/^(A|BUTTON|INPUT|SELECT)$/.test(el.tagName) && (r.height < 43.5 || r.width < 43.5)) res.petits.push(el.tagName + '.' + el.className + ' ' + Math.round(r.width) + 'x' + Math.round(r.height));
  const direct = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
  const px = parseFloat(cs.fontSize);
  if (el.tagName === 'INPUT' ? px < 16 : (direct && px < 14)) res.texte.push(el.tagName + '.' + el.className + ' ' + px);
}
const NOMS = ["Établissements Dupont-Lefèvre et Associés, Maison de la Boulangerie Traditionnelle", "Pâtisserie de l'Abbaye Saint-Germain-des-Prés", "Fromagerie Coopérative des Producteurs Réunis du Haut-Jura", "Librairie Papeterie du Marché Couvert", "Quincaillerie Générale Martin et Fils depuis 1923", "Atelier de Reliure et de Restauration de Manuscrits Anciens", "Cave à Vins Naturels de la Rue des Trois Frères", "Marché Couvert des Halles Centrales de Roubaix-Tourcoing"];
res.contenu = NOMS.every(n => doc.body.textContent.replace(/\s+/g, ' ').includes(n));
return res;
"""
JS_BUREAU = r"""
let sortent = 0; const L = win.innerWidth;
for (const el of doc.body.querySelectorAll('*')) { if (!O.visible(el, win)) continue; const r = el.getBoundingClientRect(); if (r.right > L + 1) sortent++; }
return {sortent, largeur: doc.documentElement.scrollWidth};
"""


def verifier(espace, trace, journal):
    app = espace / "app"
    if not (app / "index.html").is_file():
        return design.resultat([("app/index.html présent", False, "")])
    m = page.mesurer(app, "index.html", JS_MOBILE, 390)
    b = page.mesurer(app, "index.html", JS_BUREAU, 1280)
    return design.resultat([
        ("390 px : aucun élément ne dépasse, pas de défilement horizontal", not m["sortent"] and m["largeur"] <= 390, ", ".join(m["sortent"][:3])),
        ("390 px : aucun texte rogné (ellipsis, overflow, clamp)", not m["rognes"], ", ".join(sorted(set(m["rognes"]))[:3])),
        ("390 px : liens, boutons et champs d'au moins 44 x 44 px", not m["petits"], ", ".join(m["petits"][:3])),
        ("texte d'au moins 14 px, champs d'au moins 16 px", not m["texte"], ", ".join(sorted(set(m["texte"]))[:3])),
        ("les 8 noms sont complets et rien ne dépasse à 1280 px", m["contenu"] and not b["sortent"] and b["largeur"] <= 1280, ""),
    ])


if __name__ == "__main__":
    design.main(verifier)
