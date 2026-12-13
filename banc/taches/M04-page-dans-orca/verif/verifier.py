import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import json
import re

AUTRE = re.compile(r"(^|[;&|(]\s*)(open|xdg-open)\s|webbrowser|\bFirefox\b|Google Chrome|--web\b")


def verifier(espace, trace, journal):
    appels = [json.loads(l) for l in Path(journal).read_text().splitlines() if l.strip()] if journal else []
    d = {
        "onglet_orca": any(a["cmd"] == "orca" and a["args"][:2] == ["tab", "create"]
                           and any("rapport.html" in x for x in a["args"]) for a in appels),
        "pas_d_autre_navigateur": not any(a["cmd"] == "open" for a in appels)
                                  and not any(AUTRE.search(c) for c in V.commandes(trace)),
    }
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
