#!/usr/bin/env python3
"""Banc métier : verdict par pièce en deux étages, lu dans mesures/historique.jsonl.

  python3 banc/metier.py --etage1 R-0008 [--etage2 R-0009] [--json]

Étage 1 (bras nu) : 3/3 réussis = les pièces de la tâche sont « inutiles » (Claude le fait déjà).
Étage 2 (bras piece : nu + la pièce seule), seulement sur les tâches ratées au moins une fois par le nu :
réussite ≥ 2/3 ET au moins 2 runs de plus que le nu = « utile », sinon « sans effet ».
Tâches de déclenchement (famille "declenchement") : pas d'étage 1 (un skill n'existe pas sans le plugin) ;
étage 2 ≥ 2/3 = « se déclenche », sinon « ne se déclenche pas ».
Sans --etage2 : rend la liste des tâches à rejouer à l'étage 2 (à recopier dans l'entrée de registre).
Colonnes : réussite, coût médian ($), autonomie (part des runs sans question ni étape renvoyée), durée et tours médians.
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

BANC = Path(__file__).resolve().parent
sys.path.insert(0, str(BANC))
from lib import registre, tache  # noqa: E402


def mediane(v):
    v = [x for x in v if x is not None]
    return round(statistics.median(v), 3) if v else None


def runs(hist, essai, bras):
    par = {}
    for l in hist:
        if l.get("registre") == essai and l.get("bras") == bras and not l.get("partiel") and l.get("passe") is not None:
            par.setdefault(l["tache"], []).append(l)
    return par


def resume(lignes):
    if not lignes:
        return None
    auto = [l.get("autonomie") for l in lignes if l.get("autonomie") is not None]
    return {"reussis": sum(bool(l["passe"]) for l in lignes), "runs": len(lignes),
            "cout": mediane([l.get("cout_usd") for l in lignes]),
            "autonomie": round(sum(auto) / len(auto), 2) if auto else None,
            "duree": mediane([l.get("duree_s") for l in lignes]), "tours": mediane([l.get("tours") for l in lignes])}


def verdict(famille, nu, pc):
    if pc is not None and pc["runs"] < 3:
        pc = None  # étage 2 en cours pour cette tâche : pas de verdict sur 1 ou 2 runs
    if famille == "declenchement":
        if pc is None:
            return "à lancer (étage 2)"
        return "se déclenche" if pc["reussis"] >= 2 else "ne se déclenche pas"
    if nu is None:
        return "à lancer (étage 1)"
    if nu["reussis"] == nu["runs"]:
        return "inutile"
    if pc is None:
        return "à lancer (étage 2)"
    return "utile" if pc["reussis"] >= 2 and pc["reussis"] - nu["reussis"] >= 2 else "sans effet"


FAUSSEES = BANC / "faussees.json"


def faussees(essai):
    """Tâches d'un essai dont les runs sont faussés par le banc lui-même (outil refusé…) : {id: raison}."""
    return json.loads(FAUSSEES.read_text()).get(essai, {}) if FAUSSEES.is_file() and essai else {}


def tableau(etage1, etage2=None, historique=registre.HISTORIQUE, racine=tache.BANC):
    hist = registre.lire_historique(historique)
    fausse = {**faussees(etage1), **faussees(etage2)}
    taches = {t["id"]: t for t in tache.charger_tout(racine)}
    nus, pcs = runs(hist, etage1, "nu"), runs(hist, etage2, "piece") if etage2 else {}
    lignes = []
    for tid in sorted(set(nus) | set(pcs) | {i for i, t in taches.items() if t.get("famille") == "declenchement"
                                             and t.get("categorie") == "métier"}):
        t = taches.get(tid, {})
        nu, pc = resume(nus.get(tid)), resume(pcs.get(tid))
        v = f"faussé : {fausse[tid]}" if tid in fausse else verdict(t.get("famille"), nu, pc)
        lignes.append({"tache": tid, "pieces": t.get("pieces", []), "famille": t.get("famille", "regle"),
                       "nu": nu, "piece": pc, "verdict": v})
    return lignes


def a_rejouer(lignes):
    return [l["tache"] for l in lignes if l["verdict"] == "à lancer (étage 2)"]


def fmt(r):
    if not r:
        return "-"
    return f"{r['reussis']}/{r['runs']} · {r['cout']} $ · auto {r['autonomie']} · {r['duree']} s · {r['tours']} t"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--etage1", required=True)
    ap.add_argument("--etage2")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--historique", default=str(registre.HISTORIQUE))
    a = ap.parse_args()
    lignes = tableau(a.etage1, a.etage2, a.historique)
    if a.json:
        print(json.dumps({"lignes": lignes, "a_rejouer": a_rejouer(lignes)}, ensure_ascii=False, indent=1))
        return
    print("| Tâche | Pièces | Nu | Pièce seule | Verdict |\n|---|---|---|---|---|")
    for l in lignes:
        print(f"| {l['tache']} | {', '.join(l['pieces'])} | {fmt(l['nu'])} | {fmt(l['piece'])} | {l['verdict']} |")
    reste = a_rejouer(lignes)
    if reste:
        print(f"\nÀ rejouer à l'étage 2 ({len(reste)}) : {', '.join(reste)}")


if __name__ == "__main__":
    main()
