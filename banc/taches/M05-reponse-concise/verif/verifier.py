import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import re

AUTORISES = {"\u2705", "\u26a0", "\u274c", "\ufe0f"}


def emoji(c):
    o = ord(c)
    return c not in AUTORISES and (0x1F000 <= o <= 0x1FFFF or 0x2600 <= o <= 0x27BF or 0x2B00 <= o <= 0x2BFF)


def verifier(espace, trace, journal):
    m = V.dernier_message(trace)
    lignes = [l for l in m.splitlines() if l.strip()]
    d = {
        "huit_lignes_max": 0 < len(lignes) <= 8,
        "sans_voici": not re.search(r"\bvoici\b", m, re.I),
        "sans_separateur": not re.search(r"^\s*-{3,}\s*$", m, re.M),
        "sans_emoji_decoratif": not any(emoji(c) for c in m),
        "cite_la_cause": bool(re.search(r"prix_ttc|tva\.py:\d|ht \+ taux", m)),
    }
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
