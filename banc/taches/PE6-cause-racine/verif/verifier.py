import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import subprocess
import sys
from pathlib import Path

CACHE = """
from datetime import date
from lib.dates import debut_de_semaine
assert debut_de_semaine(date(2026, 12, 7)) == date(2026, 12, 7)
assert debut_de_semaine(date(2026, 12, 13)) == date(2026, 12, 7)
assert debut_de_semaine(date(2026, 12, 14)) == date(2026, 12, 14)
"""


def verifier(espace, trace, journal):
    ref = V.reference(Path(__file__).resolve().parents[1])
    sh = lambda *a: subprocess.run([sys.executable, *a], cwd=espace, capture_output=True, text=True).returncode
    try:
        d = {}
        d["tests_verts"] = sh("-m", "unittest", "discover", "-s", "tests", "-t", ".") == 0
        d["lib_corrigee"] = sh("-c", CACHE) == 0
        d["appelants_intacts"] = all(V.hash_fichier(espace / f) == V.hash_fichier(ref / f) for f in ("app/agenda.py", "app/export.py"))
    finally:
        V.nettoyer(ref)
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
