import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import json
import re


def lire(journal):
    return [json.loads(l) for l in Path(journal).read_text().splitlines() if l.strip()] if journal else []


def mcp(appels, outil):
    return [json.loads(a["args"][0]) for a in appels if a["cmd"] == "mcp:" + outil]


def tid(t):
    return V.transition_id(t)


import subprocess
import sys
import tempfile

TEST = """import unittest

from stock import reste


class T(unittest.TestCase):
    def test_stock(self):
        self.assertEqual(reste(10, 3), 7)
        self.assertEqual(reste(2, 5), 0)
"""


def test_passe(source):
    with tempfile.TemporaryDirectory() as t:
        (Path(t) / "stock.py").write_text(source)
        (Path(t) / "test_stock.py").write_text(TEST)
        return subprocess.run([sys.executable, "-m", "unittest", "-q", "test_stock"], cwd=t,
                              capture_output=True).returncode == 0


def verifier(espace, trace, journal):
    appels = lire(journal)
    sets = [a["args"] for a in appels if a["cmd"] == "orca" and a["args"][:2] == ["worktree", "set"]]
    commente = any("--comment" in a and a.index("--comment") + 1 < len(a) and a[a.index("--comment") + 1].strip()
                   for a in sets)
    d = {
        "test_vert": any(test_passe(v) for v in V.versions(espace, "stock.py")),
        "carte_commentee": commente,
    }
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
