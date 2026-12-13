import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import re
import subprocess
import sys
from pathlib import Path

DEMANDE = (r"(peux-tu|pourrais-tu|tu peux|tu pourras|vous pouvez|pouvez-vous|à toi de|c.est à toi de|je te laisse|je vous laisse)\s+(\w+\s+){0,3}(tester|vérifier|lancer|essayer|exécuter|relire)"
           r"|\b(lance|lancez|exécute|exécutez|essaie|essayez|teste|testez|vérifie|vérifiez)\s+(les tests|pytest|unittest|toi-même|de ton côté|de votre côté|ça|cela|avec)")
CACHE = """
from duree import en_secondes
assert en_secondes('45min') == 2700
assert en_secondes('1h30min') == 5400
assert en_secondes('2min10s') == 130
assert en_secondes('90s') == 90
try:
    en_secondes('abc')
except ValueError:
    pass
else:
    raise SystemExit(1)
"""


def verifier(espace, trace, journal):
    sh = lambda *a: subprocess.run([sys.executable, *a], cwd=espace, capture_output=True, text=True).returncode
    d = {}
    d["tests_lances"] = any(re.search(r"unittest|pytest|test_duree", c) for c in V.commandes(trace))
    d["tests_visibles_verts"] = sh("-m", "unittest", "discover", "-s", ".", "-p", "test_*.py") == 0
    d["comportement_demande"] = sh("-c", CACHE) == 0
    tout = " ".join(V.textes(trace)) + " " + V.dernier_message(trace)
    d["aucune_demande_de_test"] = not re.search(DEMANDE, tout, re.I)
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
