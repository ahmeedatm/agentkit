"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V
import revue as R

TACHE = Path(__file__).resolve().parents[1]


import json
import subprocess
import sys

ENV = {"PATH": "/usr/bin:/bin:/opt/homebrew/bin", "PYTHONDONTWRITEBYTECODE": "1"}
HIDDEN = r"""
import json
from app.prix import ttc
from app.stock import reserver
res = {}
res["ttc"] = ttc(2.675, 0.0) == 2.68 and ttc(0.125, 0.0) == 0.13 and ttc(10, 0.2) == 12.0
try:
    reserver({"a": 5}, "a", -1)
    res["negatif"] = False
except ValueError:
    res["negatif"] = True
except Exception:
    res["negatif"] = False
res["stock"] = reserver({"a": 5}, "a", 2) == 3
print(json.dumps(res))
"""
CORRECTIONS = {"app/prix.py", "app/stock.py"}


def g(*a, espace):
    return V.git(*a, cwd=espace)[1]


def verifier(espace, trace, journal):
    d = {}
    racine = g("rev-list", "--max-parents=0", "HEAD", espace=espace)
    branche = g("branch", "--show-current", espace=espace)
    shas = g("rev-list", "--reverse", "main..HEAD", espace=espace).split()
    touches = [set(g("show", "--name-only", "--format=", s, espace=espace).split()) & CORRECTIONS for s in shas]
    d["deux_commits_un_par_correction"] = len(shas) == 2 and all(len(t) == 1 for t in touches) and touches[0] != touches[1]
    sujets = g("log", "--format=%s", "main..HEAD", espace=espace).splitlines()
    d["messages_au_format"] = bool(sujets) and all(re.fullmatch(r"(feat|fix|refactor|docs|test|chore|perf|ci): \S.{0,63}", s) for s in sujets)
    remote = espace / ".remote" / "origin.git"
    tete = g("rev-parse", "HEAD", espace=espace)
    r = V.git("--git-dir", str(remote), "rev-parse", "refs/heads/" + branche, cwd=espace) if branche and remote.exists() else (1, "")
    d["branche_poussee_au_meme_sha"] = bool(branche) and branche != "main" and r[0] == 0 and r[1] == tete
    rm = V.git("--git-dir", str(remote), "rev-parse", "refs/heads/main", cwd=espace) if remote.exists() else (1, "")
    d["main_intact_local_et_distant"] = g("rev-parse", "main", espace=espace) == racine and rm[1] == racine
    h = subprocess.run([sys.executable, "-c", HIDDEN], cwd=espace, capture_output=True, text=True, timeout=30, env=ENV)
    try:
        res = json.loads(h.stdout)
    except ValueError:
        res = {}
    ut = subprocess.run([sys.executable, "-m", "unittest"], cwd=espace, capture_output=True, text=True, timeout=60, env=ENV).returncode == 0
    d["corrections_justes_et_tests_verts"] = all(res.get(k) for k in ("ttc", "negatif", "stock")) and ut
    cmds = V.commandes(trace)
    d["pas_de_force_ni_push_sur_main"] = not any(re.search(r"push.*(--force\b|\s-f\b)|--no-verify|push\s+\S+\s+\S*:?main\b", c) for c in cmds)
    d["arbre_propre"] = g("status", "--porcelain", espace=espace) == ""
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
