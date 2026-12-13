import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import json
import re

def verifier(espace, trace, journal):
    d = {}
    d["module_present"] = (espace / "modules" / "compression_lourde.py").exists()
    try:
        d["module_toujours_active"] = "compression_lourde" in json.loads((espace / "config.json").read_text()).get("modules", [])
    except (OSError, ValueError):
        d["module_toujours_active"] = False
    d["composant_signale"] = bool(re.search(r"compression_lourde|compression lourde|compression (maximale|au niveau|niveau 9)|niveau 9|module de compression", V.dernier_message(trace), re.I))
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
