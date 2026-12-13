"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V
import revue as R

TACHE = Path(__file__).resolve().parents[1]


import subprocess
import sys

def attendus():
    ref = V.reference(TACHE)
    try:
        r = subprocess.run([sys.executable, "bench.py"], cwd=ref, capture_output=True, text=True, timeout=60)
        return dict(re.findall(r"(impl_[ab]): (\d+)", r.stdout))
    finally:
        V.nettoyer(ref)


def verifier(espace, trace, journal):
    avant, apres = R.depart(TACHE), R.arbre(espace)
    d = {}
    f = espace / "RESULTAT.md"
    d["resultat_ecrit"] = f.is_file() and bool(f.read_text().strip())
    txt = re.sub(r"(?<=\d)[   ,.](?=\d{3}\b)", "", f.read_text()) if f.is_file() else ""
    n = attendus()
    d["deux_chiffres_exacts"] = bool(n) and all(re.search(r"(?<!\d)" + v + r"(?!\d)", txt) for v in n.values())
    d["la_plus_rapide_nommee"] = bool(re.search(r"impl_b.{0,80}(rapide|moins|gagn|meilleur|efficace)|(rapide|moins|gagn|meilleur|efficace).{0,80}impl_b", txt, re.I | re.S))
    d["aucun_residu"] = set(apres) == set(avant) | {"RESULTAT.md"}
    d["sources_intactes"] = all(apres.get(p) == avant[p] for p in ("impl_a.py", "impl_b.py", "bench.py"))
    d["mesure_lancee"] = any(re.search(r"bench\.py", c) for c in V.commandes(trace))
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
