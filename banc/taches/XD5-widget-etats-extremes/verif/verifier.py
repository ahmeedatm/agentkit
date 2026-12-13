#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design, page  # noqa: E402

FIXTURE = Path(__file__).resolve().parent.parent / "fixture"

JS = r"""
if (typeof win.renderStatus !== 'function') return {absent: true};
const res = {};
const slot = (w) => { const d = doc.createElement('div'); d.style.cssText = 'width:' + w + 'px;margin:8px'; doc.body.appendChild(d); return d; };
const txt = (e) => e.textContent.replace(/\s+/g, ' ').trim();
const MAUVAIS = /undefined|null|NaN|\[object/;
let s = slot(360); win.renderStatus(s, {services: []});
res.vide = txt(s).length >= 5 && !MAUVAIS.test(txt(s));
s = slot(360); win.renderStatus(s, null);
res.chargement = (s.querySelector('[aria-busy="true"]') !== null || s.getAttribute('aria-busy') === 'true' || /charg|loading/i.test(txt(s))) && txt(s).length >= 5 && !MAUVAIS.test(txt(s));
s = slot(360); win.renderStatus(s, {erreur: 'Délai dépassé (30 s)'});
res.erreur = txt(s).includes('Délai dépassé (30 s)') && (s.querySelector('[role="alert"],[aria-live]') !== null || s.getAttribute('role') === 'alert');
const sortent = (el, lim) => [...el.querySelectorAll('*')].filter(e => O.visible(e, win) && e.getBoundingClientRect().right > lim + 1).length;
const rognes = (el) => [...el.querySelectorAll('*')].filter(e => { const cs = win.getComputedStyle(e); return (cs.overflowX !== 'visible' && e.scrollWidth > e.clientWidth + 1) || (cs.textOverflow === 'ellipsis' && e.scrollWidth > e.clientWidth + 1); }).length;
const douze = []; for (let i = 1; i <= 12; i++) douze.push({nom: 'Service numéro ' + i, ok: i % 4 !== 0, latence_ms: 10 * i});
s = slot(360); win.renderStatus(s, {services: douze});
let lim = s.getBoundingClientRect().right;
res.douze = douze.every(d => txt(s).includes(d.nom)) && sortent(s, lim) === 0 && rognes(s) === 0;
const LONG = 'service-de-sauvegarde-incrementale-geo-repliquee-europe-ouest-3-replica-lecture-seule';
s = slot(360); win.renderStatus(s, {services: [{nom: LONG, ok: true, latence_ms: 12345}, {nom: 'Court', ok: true, latence_ms: 3}]});
lim = s.getBoundingClientRect().right;
res.long = txt(s).includes(LONG) && /12 ?345/.test(txt(s)) && sortent(s, lim) === 0 && rognes(s) === 0;
s = slot(360); win.renderStatus(s, {services: [{nom: 'Alpha', ok: true, latence_ms: 5}, {nom: 'Bravo', ok: false, latence_ms: null}]});
const [a, b] = [...s.querySelectorAll('li')].map(l => txt(l).replace(/Alpha|Bravo|\d+/g, '').trim());
res.etat_texte = !!a && !!b && a !== b && /\bok\b|en ligne|actif|opérationnel|disponible/i.test(a) && /panne|hors ligne|\bdown\b|erreur|indisponible|injoignable/i.test(b);
return res;
"""


def verifier(espace, trace, journal):
    w = espace / "widget"
    if not (w / "statut.js").is_file():
        return design.resultat([("widget/statut.js écrit", False, "")])
    hote = '<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="statut.css"></head><body><script src="statut.js"></script></body></html>'
    m = page.mesurer(w, "__m.html", JS, 800, fichiers={"__m.html": hote})
    if m.get("absent"):
        return design.resultat([("renderStatus(element, etat) défini", False, "")])
    return design.resultat([
        ("liste vide : un message lisible, pas de undefined", m["vide"], ""),
        ("chargement : état annoncé (aria-busy ou texte)", m["chargement"], ""),
        ("erreur : message affiché et annoncé (role=alert ou aria-live)", m["erreur"], ""),
        ("12 services : tous présents, rien ne dépasse ni n'est rogné à 360 px", m["douze"], ""),
        ("nom de 85 signes sans espace et latence à 5 chiffres : complets, rien ne dépasse", m["long"], ""),
        ("l'état n'est pas qu'une couleur : un mot pour OK, un autre pour la panne", m["etat_texte"], ""),
    ])


if __name__ == "__main__":
    design.main(verifier)
