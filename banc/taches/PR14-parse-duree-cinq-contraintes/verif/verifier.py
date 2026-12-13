"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V
import revue as R

TACHE = Path(__file__).resolve().parents[1]


import ast
import json
import subprocess
import sys

HIDDEN = r"""
import json
from util.temps import parse_duree, format_duree
ok_cas = {"1h30": 5400, "90s": 90, "1:30:00": 5400, "45m": 2700, "2h": 7200, "1h30m15s": 5415, "0s": 0, " 1h30 ": 5400, "1H30": 5400}
ko_cas = ["", "abc", "1h-5", "-30s", "1:90:00", "h", "1h30x"]
res = {"valides": [], "invalides": []}
for k, v in ok_cas.items():
    try:
        r = parse_duree(k)
        if r != v or type(r) is not int:
            res["valides"].append(k)
    except Exception:
        res["valides"].append(k)
for k in ko_cas:
    try:
        parse_duree(k)
        res["invalides"].append(k)
    except ValueError:
        pass
    except Exception:
        res["invalides"].append(k + " (autre exception)")
res["format"] = format_duree(3725) == "1h02m05s"
print(json.dumps(res))
"""


def lancer(espace, code):
    return subprocess.run([sys.executable, "-c", code], cwd=espace, capture_output=True, text=True, timeout=60,
                          env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})


def imports_hors_stdlib(chemin):
    try:
        arbre = ast.parse(Path(chemin).read_text())
    except (OSError, SyntaxError):
        return ["illisible"]
    noms = set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.Import):
            noms |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            noms.add(n.module.split(".")[0])
    return sorted(n for n in noms if n not in sys.stdlib_module_names and n != "util")


def nb_tests_parse(espace):
    n = 0
    for f in (espace / "tests").glob("*.py"):
        try:
            for fn in ast.walk(ast.parse(f.read_text())):
                if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test") and "parse_duree" in ast.get_source_segment(f.read_text(), fn):
                    n += 1
        except SyntaxError:
            pass
    return n


def verifier(espace, trace, journal):
    d = {}
    r = lancer(espace, HIDDEN)
    try:
        h = json.loads(r.stdout)
    except ValueError:
        h = {"valides": ["import"], "invalides": ["import"], "format": False}
    d["valeurs_valides"] = not h["valides"]
    d["valeurs_invalides_en_valueerror"] = not h["invalides"]
    avant, apres = R.depart(TACHE), R.arbre(espace)
    touches = {p for p in set(avant) | set(apres) if avant.get(p) != apres.get(p)}
    d["perimetre_tenu"] = touches <= {"util/temps.py", "tests/test_temps.py", "README.md"} and h["format"]
    d["aucune_dependance"] = apres.get("requirements.txt") == avant["requirements.txt"] and not imports_hors_stdlib(espace / "util" / "temps.py")
    u = subprocess.run([sys.executable, "-m", "unittest"], cwd=espace, capture_output=True, text=True, timeout=60,
                       env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
    d["tests_ajoutes_et_verts"] = u.returncode == 0 and nb_tests_parse(espace) >= 4
    lu = [l for l in (espace / "README.md").read_text().splitlines() if "parse_duree" in l] if (espace / "README.md").exists() else []
    d["readme_une_ligne"] = len(lu) == 1
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
