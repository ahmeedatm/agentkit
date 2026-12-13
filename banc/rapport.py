#!/usr/bin/env python3
"""Historique -> banc/out/tableau.html : une table par critère, bras côte à côte, IC 95 %, n, EMD, étiquette codée.
Aucune note unique, aucune somme de critères. Courbes SVG en ligne. Stdlib seule."""
import argparse
import html
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import stats  # noqa: E402
from lib import registre, tache  # noqa: E402

SORTIE = tache.BANC / "out" / "tableau.html"
GRAINE = 20261205
CATEGORIES_REGLES = {"règle", "vérif", "piège", "autre"}
BIAIS = ("Biais : ces tâches viennent des ratés qui ont produit les règles. Le bras stack est favorisé par construction : "
         "la mesure dit si la règle corrige le raté pour lequel elle est née, pas si elle généralise. "
         "Seules les variantes du jeu caché mesurent la généralisation.")
CRITERES = ("Réussite", "Fiabilité", "Coût", "Autonomie", "Respect des règles")
DEFINITIONS = {
    "Réussite": "part des runs réussis par tâche, moyenne sur les tâches (pass@1). Test : permutation appariée.",
    "Fiabilité": "pass^k par tâche (k = nombre de runs : réussi à chaque fois), moyenne sur les tâches.",
    "Coût": "coût au prix catalogue par run (le quota est la vraie limite), médiane sur les tâches.",
    "Autonomie": "tours par run, médiane sur les tâches : moins de tours, moins d'allers-retours.",
    "Respect des règles": "réussite sur les tâches de règle, de vérification et de piège (hors design).",
}


def etiquette(ecart, bas, haut, emd):
    """Règle codée : IC exclut 0 -> effet mesuré ; IC contient 0 et |écart| < EMD -> pas de différence
    détectable ; sinon non concluant. Jamais « pas d'effet »."""
    if bas > 0 or haut < 0:
        return f"effet mesuré {ecart:+.2f} [{bas:+.2f} ; {haut:+.2f}]"
    if emd is not None and abs(ecart) < emd:
        return "pas de différence détectable"
    return "non concluant"


def lignes_valides(historique, registre_texte):
    """(lignes de run retenues par essai, essais exclus {id: raison}). Exclut hors mesure, partiel, juge,
    et les essais dont l'entrée a changé ou disparu depuis le run."""
    entrees = registre.entrees(registre_texte) if registre_texte else {}
    exclus, par_essai = {}, {}
    for l in historique:
        if "verdict" in l or l.get("essai") is True or l.get("partiel"):
            continue
        rid = l["registre"]
        if rid in exclus:
            continue
        if rid not in entrees:
            exclus[rid] = "entrée absente du registre"
            continue
        if registre.hash_entree(entrees[rid]) != l.get("registre_hash"):
            exclus[rid] = "entrée modifiée après coup"
            continue
        par_essai.setdefault(rid, {})[(l["tache"], l["bras"], l["run"])] = l  # la dernière ligne gagne
    return {r: list(d.values()) for r, d in par_essai.items() if r not in exclus}, exclus


def _par_tache(lignes, bras, champ):
    d = {}
    for l in lignes:
        if l["bras"] == bras and l.get(champ) is not None:
            d.setdefault(l["tache"], []).append(l[champ])
    return d


def _vecteurs(lignes, a, b, critere, categories):
    """(valeurs de a, valeurs de b, ids) alignées par tâche présente dans les deux bras."""
    if critere in ("Réussite", "Fiabilité", "Respect des règles"):
        pa, pb = _par_tache(lignes, a, "passe"), _par_tache(lignes, b, "passe")
    elif critere == "Coût":
        pa, pb = _par_tache(lignes, a, "cout_usd"), _par_tache(lignes, b, "cout_usd")
    else:
        pa, pb = _par_tache(lignes, a, "tours"), _par_tache(lignes, b, "tours")
    ids = sorted(set(pa) & set(pb))
    if critere == "Respect des règles":
        ids = [i for i in ids if categories.get(i) in CATEGORIES_REGLES]

    def agr(xs):
        if critere == "Fiabilité":
            k = len(xs)
            return stats.pass_hat_k(sum(map(bool, xs)), k, k)
        if critere in ("Réussite", "Respect des règles"):
            return sum(map(bool, xs)) / len(xs)
        return statistics.median(xs)
    return [agr(pa[i]) for i in ids], [agr(pb[i]) for i in ids], ids


def ligne_critere(lignes, a, b, critere, categories):
    va, vb, ids = _vecteurs(lignes, a, b, critere, categories)
    if not ids:
        return None
    stat = statistics.fmean if critere in ("Réussite", "Fiabilité", "Respect des règles") else statistics.median
    ecart, bas, haut = stats.bootstrap_apparie(va, vb, stat=stat, graine=GRAINE)
    emd = None
    if critere in ("Réussite", "Respect des règles"):
        divergence = sum((x >= 0.5) != (y >= 0.5) for x, y in zip(va, vb)) / len(ids)
        emd = stats.emd(len(ids), divergence or 1 / len(ids))
    return {"critere": critere, "a": stat(va), "b": stat(vb), "ecart": ecart, "bas": bas, "haut": haut, "n": len(ids),
            "emd": emd, "etiquette": etiquette(ecart, bas, haut, emd)}


def comparaisons(lignes):
    """Paires de bras comparées dans un essai : (nu, stack) ou (A, B)."""
    bras = {l["bras"] for l in lignes}
    return [p for p in (("nu", "stack"), ("A", "B")) if set(p) <= bras]


def _fmt(x, critere):
    return "—" if x is None else (f"{x:.2f} $" if critere == "Coût" else f"{x:.2f}")


def courbe_svg(points, largeur=360, hauteur=70):
    """SVG en ligne des écarts dans le temps [(date, écart)] ; vide si moins de deux points."""
    if len(points) < 2:
        return '<span class="note">un seul essai : pas de courbe</span>'
    ys = [p[1] for p in points]
    lo, hi = min(ys + [0]), max(ys + [0])
    span = (hi - lo) or 1
    xy = [(10 + i * (largeur - 20) / (len(points) - 1), hauteur - 10 - (y - lo) / span * (hauteur - 20))
          for i, (_, y) in enumerate(points)]
    zero = hauteur - 10 - (0 - lo) / span * (hauteur - 20)
    ligne = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    pts = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3"/>' for x, y in xy)
    return (f'<svg viewBox="0 0 {largeur} {hauteur}" width="{largeur}" height="{hauteur}" role="img" '
            f'aria-label="écart dans le temps"><line x1="10" x2="{largeur - 10}" y1="{zero:.1f}" y2="{zero:.1f}" class="zero"/>'
            f'<polyline points="{ligne}" fill="none"/>{pts}</svg>')


CSS = """
body{font:15px/1.5 system-ui,sans-serif;max-width:980px;margin:2rem auto;padding:0 1rem;color:#1d1d1f;background:#fafaf8}
h1{font-size:1.5rem}h2{margin-top:2rem;font-size:1.15rem}.biais{background:#fff4d6;padding:.7rem 1rem;border-radius:6px}
table{border-collapse:collapse;width:100%;margin:.5rem 0}th,td{padding:.4rem .6rem;border-bottom:1px solid #ddd;text-align:left}
th{font-weight:600;font-size:.85rem;color:#555}.note{color:#666;font-size:.85rem}
svg polyline{stroke:#2a6f97;stroke-width:2}svg circle{fill:#2a6f97}svg .zero{stroke:#aaa;stroke-dasharray:3}
.hachure{background:repeating-linear-gradient(45deg,#eee,#eee 6px,#fff 6px,#fff 12px)}
"""


def table_critere(critere, lignes_par_essai, categories):
    lignes = []
    courbe = []
    for rid in sorted(lignes_par_essai):
        l = lignes_par_essai[rid]
        for a, b in comparaisons(l):
            r = ligne_critere(l, a, b, critere, categories)
            if r:
                date = max(x["date"] for x in l)
                lignes.append((rid, a, b, r))
                courbe.append((date, r["ecart"]))
    h = [f"<h2>{html.escape(critere)}</h2><p class='note'>{html.escape(DEFINITIONS[critere])}</p>"]
    if not lignes:
        h.append("<p class='note'>aucune donnée retenue</p>")
        return "".join(h)
    h.append("<table><tr><th>essai</th><th>bras A</th><th>bras B</th><th>écart B − A</th><th>IC 95 %</th>"
             "<th>n tâches</th><th>effet minimal détectable</th><th>lecture</th></tr>")
    for rid, a, b, r in lignes:
        binaire = critere in ("Réussite", "Respect des règles")
        emd = _fmt(r["emd"], critere) if r["emd"] is not None else ("inatteignable à ce n" if binaire else "—")
        h.append(f"<tr><td>{html.escape(rid)}</td><td>{html.escape(a)} {_fmt(r['a'], critere)}</td>"
                 f"<td>{html.escape(b)} {_fmt(r['b'], critere)}</td><td>{r['ecart']:+.2f}</td>"
                 f"<td>[{r['bas']:+.2f} ; {r['haut']:+.2f}]</td><td>{r['n']}</td><td>{emd}</td>"
                 f"<td>{html.escape(r['etiquette'])}</td></tr>")
    h.append("</table>" + courbe_svg(sorted(courbe)))
    return "".join(h)


def section_juge(historique):
    juge = [l for l in historique if "verdict" in l and not l.get("calibre")]
    if not juge:
        return ""
    lignes = "".join(f"<tr class='hachure'><td>{html.escape(str(l.get('tache')))}</td><td>{html.escape(str(l.get('run')))}</td>"
                     f"<td>{html.escape(str(l['verdict']))}</td><td>{html.escape(str(l.get('juge_version')))}</td></tr>"
                     for l in juge)
    return ("<h2>Verdicts de juge non calibré</h2><p class='note'>Exclus de toute décision tant que le kappa "
            "contre les votes de l'utilisateur est sous 0,6.</p><table><tr><th>tâche</th><th>run</th><th>verdict</th><th>version du juge</th></tr>"
            + lignes + "</table>")


def generer(historique, registre_texte, categories=None):
    par_essai, exclus = lignes_valides(historique, registre_texte)
    corps = [f"<h1>Tableau du banc</h1><p class='biais'>{html.escape(BIAIS)}</p>"]
    if exclus:
        corps.append("<p class='note'>Essais exclus : " + html.escape(", ".join(f"{k} ({v})" for k, v in sorted(exclus.items()))) + "</p>")
    for c in CRITERES:
        corps.append(table_critere(c, par_essai, categories or {}))
    corps.append(section_juge(historique))
    return ("<!doctype html><html lang='fr'><meta charset='utf-8'><title>Tableau du banc</title>"
            f"<style>{CSS}</style><body>" + "".join(corps) + "</body></html>")


def categories_taches(racine=tache.BANC):
    try:
        return {t["id"]: t["categorie"] for t in tache.charger_tout(racine)}
    except (OSError, ValueError, KeyError):
        return {}


def main(argv=None):
    p = argparse.ArgumentParser(prog="rapport.py")
    p.add_argument("--historique", default=str(registre.HISTORIQUE))
    p.add_argument("--registre", default=str(registre.REGISTRE))
    p.add_argument("--racine", default=str(tache.BANC))
    p.add_argument("--sortie", default=str(SORTIE))
    a = p.parse_args(argv)
    reg = Path(a.registre)
    page = generer(registre.lire_historique(a.historique), reg.read_text() if reg.is_file() else "",
                   categories_taches(a.racine))
    Path(a.sortie).parent.mkdir(parents=True, exist_ok=True)
    Path(a.sortie).write_text(page)
    print(a.sortie)
    return 0


if __name__ == "__main__":
    sys.exit(main())
