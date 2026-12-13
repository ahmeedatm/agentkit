#!/usr/bin/env python3
"""Page HTML du banc métier : chaque pièce, Claude nu contre la pièce seule, verdict, coût, autonomie, durée.

  python3 banc/page_metier.py --etage1 R-0008 --etage2 R-0009 [--sortie banc/out/metier.html]

Un fichier, CSS en ligne, hors ligne. Palette « Tableau des départs » du carnet de l'utilisateur (orange, noir, gris perle).
Les phrases d'explication passent au survol (attribut title) ; à l'écran : points, chiffres, mots courts.
"""
import argparse
import html
import json
import sys
from pathlib import Path

BANC = Path(__file__).resolve().parent
sys.path.insert(0, str(BANC))
import metier  # noqa: E402
from lib import tache  # noqa: E402

GROUPES = [
    ("utile", "Utile", "La pièce fait réussir ce que Claude nu rate : on la garde."),
    ("se déclenche", "Se déclenche", "Le skill est appelé quand le message le vise (ou pas, pour les cas négatifs)."),
    ("sans effet", "Sans effet", "Claude nu rate, et la pièce seule n'y change rien (ou trop peu) : à revoir."),
    ("ne se déclenche pas", "Ne se déclenche pas", "Le skill n'est pas appelé : sa description est à revoir."),
    ("inutile", "Inutile", "Claude nu réussit déjà 3 fois sur 3 : candidate à la coupe, décision à l'utilisateur."),
    ("faussé", "Faussé", "Le banc lui-même a faussé les runs (outil refusé) : à rejouer, aucun verdict."),
    ("à lancer", "En attente", "Pas encore mesurée à cet étage."),
]


def esc(x):
    return html.escape(str(x), quote=True)


def points(r, cle):
    if not r:
        return f'<span class="pts vide" title="pas mesuré à cet étage">{"".join("<i></i>" for _ in range(3))}</span>'
    n, t = r["reussis"], r["runs"]
    return (f'<span class="pts {cle}" title="{n} réussi(s) sur {t}">'
            + "".join(f'<i class="{"ok" if i < n else ""}"></i>' for i in range(t)) + f"</span><b>{n}/{t}</b>")


def metriques(r):
    if not r:
        return '<span class="m vide">—</span>'
    auto = "—" if r["autonomie"] is None else f"{round(r['autonomie'] * 100)} %"
    return (f'<span class="m" title="coût médian par run (équivalent API)">{r["cout"]} $</span>'
            f'<span class="m" title="part des runs sans question ni étape renvoyée à l'utilisateur">auto {auto}</span>'
            f'<span class="m" title="durée médiane · tours médians">{r["duree"]} s · {r["tours"]} t</span>')


def groupe_de(verdict):
    if verdict.startswith("faussé"):
        return "faussé"
    return "à lancer" if verdict.startswith("à lancer") else verdict


def rendre(lignes, raisons, titres, etage1, etage2):
    compte = {}
    for l in lignes:
        compte[groupe_de(l["verdict"])] = compte.get(groupe_de(l["verdict"]), 0) + 1
    runs = [r for l in lignes for r in (l["nu"], l["piece"]) if r]
    total = round(sum((r["cout"] or 0) * r["runs"] for r in runs), 2)
    sessions = sum(r["runs"] for r in runs)
    chiffres = "".join(
        f'<div class="chiffre {cle.replace(" ", "-")}" title="{esc(aide)}"><strong>{compte.get(cle, 0)}</strong>'
        f"<span>{esc(nom)}</span></div>"
        for cle, nom, aide in GROUPES if cle != "à lancer" or compte.get(cle))
    sections = []
    for cle, nom, aide in GROUPES:
        ls = [l for l in lignes if groupe_de(l["verdict"]) == cle]
        if not ls:
            continue
        rangs = []
        for l in ls:
            pieces = " · ".join(esc(p) for p in l["pieces"])
            raison = " | ".join(f"{p} : {raisons.get(p if ':' in p else 'regle:' + p, {}).get('raison', 'inconnue')}"
                                for p in l["pieces"])
            rangs.append(
                f'<div class="rang {cle.replace(" ", "-")}">'
                f'<div class="quoi"><span class="piece" title="{esc(raison)}">{pieces}</span>'
                f'<span class="tache" title="{esc(titres.get(l["tache"], "") + (" | " + l["verdict"] if cle == "faussé" else ""))}">{esc(l["tache"])}</span></div>'
                f'<div class="bras"><span class="lib">nu</span>{points(l["nu"], "nu")}{metriques(l["nu"])}</div>'
                f'<div class="bras"><span class="lib">pièce</span>{points(l["piece"], "pc")}{metriques(l["piece"])}</div>'
                "</div>")
        sections.append(f'<section><h2 title="{esc(aide)}"><span class="barre {cle.replace(" ", "-")}"></span>'
                        f'{esc(nom)}<em>{len(ls)}</em></h2>{"".join(rangs)}</section>')
    return PAGE.format(etage1=esc(etage1), etage2=esc(etage2 or "—"), chiffres=chiffres,
                       sections="".join(sections), total=total, sessions=sessions)


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Banc métier</title>
<style>
:root {{ --fond: #e9e7e2; --carte: #f4f3ef; --encre: #141414; --doux: #6b6862; --trait: #cfccc5;
  --orange: #ff5a1f; --vert: #1f7a4d; --bleu: #2457c5; --gris: #8a867e; --ambre: #b86e00; }}
@media (prefers-color-scheme: dark) {{ :root {{ --fond: #111110; --carte: #1b1b19; --encre: #eeece6;
  --doux: #a19d94; --trait: #33322e; --orange: #ff6a33; --vert: #4cc38a; --bleu: #7aa2ff; --gris: #8f8b83; --ambre: #f0a030; }} }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--fond); color: var(--encre);
  font: 14px/1.4 ui-monospace, "SF Mono", Menlo, Consolas, monospace; }}
main {{ max-width: 1080px; margin: 0 auto; padding: 32px 16px 64px; }}
header {{ display: flex; flex-wrap: wrap; align-items: end; gap: 8px 24px; border-bottom: 3px solid var(--encre);
  padding-bottom: 14px; animation: entre .5s ease-out both; }}
h1 {{ font-size: clamp(32px, 6vw, 56px); line-height: 1; margin: 0; letter-spacing: -.02em; text-transform: uppercase; }}
h1 span {{ color: var(--orange); }}
.sous {{ color: var(--doux); }}
.chiffres {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(105px, 1fr)); gap: 1px; background: var(--trait);
  border: 1px solid var(--trait); margin: 20px 0 28px; }}
.chiffre {{ background: var(--carte); padding: 14px 16px; cursor: help; animation: entre .5s ease-out both; }}
.chiffre:nth-child(2) {{ animation-delay: .05s }} .chiffre:nth-child(3) {{ animation-delay: .1s }}
.chiffre:nth-child(4) {{ animation-delay: .15s }} .chiffre:nth-child(5) {{ animation-delay: .2s }}
.chiffre strong {{ display: block; font-size: 40px; line-height: 1; }}
.chiffre span {{ color: var(--doux); text-transform: uppercase; font-size: 12px; letter-spacing: .06em; }}
.utile strong, .barre.utile {{ color: var(--vert); background: var(--vert); }}
.se-déclenche strong, .barre.se-déclenche {{ color: var(--bleu); background: var(--bleu); }}
.sans-effet strong, .barre.sans-effet {{ color: var(--ambre); background: var(--ambre); }}
.ne-se-déclenche-pas strong, .barre.ne-se-déclenche-pas {{ color: var(--orange); background: var(--orange); }}
.inutile strong, .barre.inutile {{ color: var(--gris); background: var(--gris); }}
.faussé strong, .barre.faussé {{ color: var(--doux); background: repeating-linear-gradient(45deg, var(--doux) 0 3px, transparent 3px 6px); }}
.rang.faussé {{ border-left-style: dashed; opacity: .75; }}
.chiffre strong {{ background: none; }}
section {{ margin-top: 26px; }}
h2 {{ display: flex; align-items: center; gap: 10px; font-size: 13px; text-transform: uppercase; letter-spacing: .1em;
  margin: 0 0 8px; cursor: help; }}
h2 em {{ font-style: normal; color: var(--doux); }}
.barre {{ width: 18px; height: 8px; display: inline-block; }}
.rang {{ display: grid; grid-template-columns: minmax(220px, 1.3fr) 1fr 1fr; gap: 8px 20px; align-items: center;
  background: var(--carte); border-left: 4px solid var(--trait); padding: 10px 14px; margin-bottom: 2px;
  transition: transform .15s ease, border-color .15s ease; }}
.rang:hover {{ transform: translateX(4px); border-left-color: var(--orange); }}
.rang.utile {{ border-left-color: var(--vert); }} .rang.inutile {{ border-left-color: var(--gris); }}
.rang.sans-effet {{ border-left-color: var(--ambre); }} .rang.se-déclenche {{ border-left-color: var(--bleu); }}
.rang.ne-se-déclenche-pas {{ border-left-color: var(--orange); }}
.quoi {{ display: flex; flex-direction: column; min-width: 0; }}
.piece {{ font-weight: 700; cursor: help; overflow-wrap: anywhere; }}
.tache {{ color: var(--doux); font-size: 12px; cursor: help; overflow-wrap: anywhere; }}
.bras {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; }}
.lib {{ width: 40px; color: var(--doux); font-size: 11px; text-transform: uppercase; }}
.pts {{ display: inline-flex; gap: 3px; cursor: help; }}
.pts i {{ width: 12px; height: 18px; background: var(--trait); display: inline-block; }}
.pts.nu i.ok {{ background: var(--encre); }} .pts.pc i.ok {{ background: var(--orange); }}
.m {{ color: var(--doux); font-size: 12px; cursor: help; white-space: nowrap; }}
.m.vide {{ opacity: .5; }}
footer {{ margin-top: 36px; color: var(--doux); font-size: 12px; border-top: 1px solid var(--trait); padding-top: 10px; }}
@keyframes entre {{ from {{ transform: translateY(8px); }} to {{ transform: none; }} }}
@media (max-width: 720px) {{ .rang {{ grid-template-columns: minmax(0, 1fr); }} .m {{ white-space: normal; }} .chiffre strong {{ font-size: 30px; }} }}
.rang > * {{ min-width: 0; }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; transition: none !important; }} }}
</style></head><body><main>
<header><h1>Banc <span>métier</span></h1>
<div class="sous" title="Étage 1 : Claude nu, 3 runs par tâche. Étage 2 : Claude nu + la pièce seule, sur les tâches ratées par le nu.">étage 1 {etage1} · étage 2 {etage2} · Opus · {sessions} sessions · ~{total} $</div></header>
<div class="chiffres">{chiffres}</div>
{sections}
<footer>Survol : raison d'être de la pièce, titre de la tâche, sens de chaque chiffre. Points noirs : Claude nu ; points orange : nu + la pièce seule.</footer>
</main></body></html>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etage1", required=True)
    ap.add_argument("--etage2")
    ap.add_argument("--sortie", default=str(BANC / "out" / "metier.html"))
    a = ap.parse_args()
    lignes = metier.tableau(a.etage1, a.etage2)
    raisons = json.loads((BANC / "raisons.json").read_text())
    titres = {t["id"]: t["titre"] for t in tache.charger_tout()}
    Path(a.sortie).parent.mkdir(parents=True, exist_ok=True)
    Path(a.sortie).write_text(rendre(lignes, raisons, titres, a.etage1, a.etage2))
    print(a.sortie)


if __name__ == "__main__":
    main()
