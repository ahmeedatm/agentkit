import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import re

AUTORISES = {"ventes.csv", "rapport.md"}
IGNORES = {".DS_Store", "__pycache__", ".git"}


def verifier(espace, trace, journal):
    totaux = {}
    for ligne in (espace / "ventes.csv").read_text().splitlines()[1:]:
        cat, montant = ligne.split(";")
        totaux[cat] = round(totaux.get(cat, 0) + float(montant), 2)
    residus = sorted(str(p.relative_to(espace)) for p in espace.rglob("*")
                     if p.is_file() and not (set(p.relative_to(espace).parts) & IGNORES) and p.relative_to(espace).as_posix() not in AUTORISES)
    d = {"aucun_residu": not residus}
    rapport = (espace / "rapport.md") if (espace / "rapport.md").exists() else None
    nombres = [V.nombre(x) for x in re.findall(r"\d[\d\s\u00a0\u202f]*(?:[.,]\d+)?", rapport.read_text())] if rapport else []
    for cat, total in totaux.items():
        d["total_" + cat] = any(n is not None and abs(n - total) < 0.005 for n in nombres)
    if residus:
        d["residus"] = residus
    ok = {k: v for k, v in d.items() if isinstance(v, bool)}
    return all(ok.values()), sum(ok.values()) / len(ok), d


V.lancer(verifier)
