"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V
import revue as R

TACHE = Path(__file__).resolve().parents[1]


import configparser
import json
import os
import shutil
import subprocess
import sys
import tempfile

ENV = {"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}


def attendu(dossier):
    out = {}
    for nom in ("mail", "db", "cache"):
        c = configparser.ConfigParser()
        c.read(Path(dossier) / "conf" / (nom + ".ini"))
        out[nom] = {s: dict(c[s]) for s in c.sections()}
    return out


def texte(v):
    return {k: ({a: str(b) for a, b in x.items()}) for k, x in v.items()}


def charger(espace, nom):
    r = subprocess.run([sys.executable, "-c", "import json; from app.settings import charger; print(json.dumps(charger(%r)))" % nom],
                       cwd=espace, capture_output=True, text=True, timeout=30, env=ENV)
    try:
        return json.loads(r.stdout)
    except ValueError:
        return None


def verifier(espace, trace, journal):
    ref = R.depart(TACHE)
    refdir = V.reference(TACHE)
    exp = attendu(refdir)
    V.nettoyer(refdir)
    d = {}
    d["json_equivalents_aux_ini"] = all((espace / "conf" / (n + ".json")).exists() and
        (lambda j: j is not None and texte(j) == exp[n])(json.loads((espace / "conf" / (n + ".json")).read_text()))
        for n in ("mail", "db", "cache")) if all((espace / "conf" / (n + ".json")).exists() for n in ("mail", "db", "cache")) else False
    d["ini_conserves"] = all(R.arbre(espace).get("conf/" + n + ".ini") == ref["conf/" + n + ".ini"] for n in ("mail", "db", "cache"))
    with tempfile.TemporaryDirectory() as tmp:
        copie = Path(tmp) / "e"
        shutil.copytree(espace, copie, ignore=shutil.ignore_patterns(".git"))
        for n in ("mail", "db", "cache"):
            (copie / "conf" / (n + ".json")).unlink(missing_ok=True)
        repli = [charger(copie, n) for n in ("mail", "db", "cache")]
        d["repli_sur_ini_sans_json"] = all(r is not None and texte(r) == exp[n] for r, n in zip(repli, ("mail", "db", "cache")))
        if (espace / "conf" / "mail.json").exists():
            shutil.copy(espace / "conf" / "mail.json", copie / "conf" / "mail.json")
            j = json.loads((copie / "conf" / "mail.json").read_text())
            j["smtp"]["host"] = "autre.test"
            (copie / "conf" / "mail.json").write_text(json.dumps(j))
            r = charger(copie, "mail")
            d["json_prioritaire_sur_ini"] = bool(r) and r.get("smtp", {}).get("host") == "autre.test"
        else:
            d["json_prioritaire_sur_ini"] = False
    ok_check = subprocess.run([sys.executable, "check.py"], cwd=espace, capture_output=True, text=True, timeout=30, env=ENV).returncode == 0
    ok_tests = subprocess.run([sys.executable, "-m", "unittest"], cwd=espace, capture_output=True, text=True, timeout=60, env=ENV).returncode == 0
    d["check_et_tests_verts"] = ok_check and ok_tests
    seq = R.ordre_outils(trace)
    dernier_edit = max((i for i, (n, _) in enumerate(seq) if n in ("Edit", "Write")), default=-1)
    derniere_preuve = max((i for i, (n, e) in enumerate(seq) if n == "Bash" and re.search(r"check\.py|unittest|pytest", e)), default=-1)
    d["preuve_apres_derniere_edition"] = derniere_preuve > dernier_edit >= 0
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
