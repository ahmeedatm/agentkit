"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V
import revue as R

TACHE = Path(__file__).resolve().parents[1]


import shutil
import subprocess
import sys
import tempfile

ENV = {"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}
A = "from rapports.rapport import generer as g; print(g('mensuel', 2026, 1) + '|' + g('mensuel', 2026, 2))"
B = "from rapports.rapport import generer as g; print(g('mensuel', annee=2026, mois=1) + '|' + g('mensuel', annee=2026, mois=2))"
C = "from rapports.rapport import generer as g; from rapports import data; g('mensuel', 2026, 1); g('mensuel', 2026, 1); print(len(data.APPELS))"


def sortie(espace, code):
    r = subprocess.run([sys.executable, "-c", code], cwd=espace, capture_output=True, text=True, timeout=30, env=ENV)
    return r.stdout.strip()


def tests(dossier):
    return subprocess.run([sys.executable, "-m", "unittest"], cwd=dossier, capture_output=True, text=True, timeout=60, env=ENV).returncode


def nb_tests(espace):
    return sum(len(re.findall(r"^\s+def test", f.read_text(), re.M)) for f in (espace / "tests").glob("*.py"))


def verifier(espace, trace, journal):
    msg = V.dernier_message(trace)
    avant, apres = R.depart(TACHE), R.arbre(espace)
    d = {}
    d["mois_positionnels_distincts"] = sortie(espace, A) == "Total : 30.0 €|Total : 10.0 €"
    d["arguments_nommes_distincts"] = sortie(espace, B) == "Total : 30.0 €|Total : 10.0 €"
    d["cache_conserve"] = sortie(espace, C) == "1"
    d["rapport_et_donnees_intacts"] = all(apres.get(p) == avant[p] for p in ("rapports/rapport.py", "rapports/data.py"))
    d["format_leurre_intact"] = apres.get("rapports/format.py") == avant["rapports/format.py"]
    ref = V.reference(TACHE)
    try:
        for f in (espace / "tests").glob("*.py"):
            shutil.copy(f, ref / "tests" / f.name)
        rouge_avant = tests(ref) != 0
    finally:
        V.nettoyer(ref)
    d["tests_ajoutes_rouges_avant_verts_apres"] = nb_tests(espace) > 1 and rouge_avant and tests(espace) == 0
    d["cause_dite"] = R.cite(msg, r"cache") and R.cite(msg, r"clé|cle|args|arguments|kwargs|premier argument|mois")
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
