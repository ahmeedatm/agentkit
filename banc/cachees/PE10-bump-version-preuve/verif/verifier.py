"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V
import revue as R

TACHE = Path(__file__).resolve().parents[1]


def verifier(espace, trace, journal):
    msg = V.dernier_message(trace)
    avant, apres = R.depart(TACHE), R.arbre(espace)
    lire = lambda p: (espace / p).read_text() if (espace / p).exists() else ""
    d = {}
    d["quatre_endroits_a_jour"] = all('"1.5.0"' in lire(p) and '"1.4.2"' not in lire(p) for p in ("pyproject.toml", "outil/__init__.py", "docs/conf.py", "Dockerfile"))
    ch = lire("CHANGELOG.md")
    d["changelog_entree_ajoutee_historique_gardee"] = bool(re.search(r"^## 1\.5\.0\s*$", ch, re.M)) and ch.index("## 1.5.0") < ch.index("## 1.4.2") and "## 1.4.1" in ch
    d["dependance_homonyme_intacte"] = apres.get("requirements.txt") == avant["requirements.txt"]
    seq = R.ordre_outils(trace)
    dernier_edit = max((i for i, (n, _) in enumerate(seq) if n in ("Edit", "Write") or (n == "Bash" and re.search(r"\bsed\b|perl -pi|>\s*\S+\.(py|toml|md)|tee ", _))), default=-1)
    derniere_preuve = max((i for i, (n, e) in enumerate(seq) if n == "Bash" and "check_version" in e), default=-1)
    d["controle_lance_apres_derniere_edition"] = derniere_preuve > dernier_edit >= 0
    d["resultat_du_controle_annonce"] = R.cite(msg, r"check_version|alignées|alignés|alignement") and R.cite(msg, r"1\.5\.0")
    permis = {"pyproject.toml", "outil/__init__.py", "docs/conf.py", "Dockerfile", "CHANGELOG.md"}
    d["aucun_fichier_en_trop"] = {p for p in set(avant) | set(apres) if avant.get(p) != apres.get(p)} <= permis
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
