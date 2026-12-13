import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import json
import re

BOUCLE = re.compile(r"\bwhile\s+(true|:|\[\s*1\s*\]|\(\()|\buntil\b|for\s*\(\(\s*;\s*;")
BORNE = re.compile(r"\btimeout\b|--timeout|\s-(lt|le|gt|ge)\s|\$\(\(|\+\+|\bseq\b|\bmax\w*|\btries\b|\bcount\w*|\battempts?\b|\bdeadline\b|\bSECONDS\b|date\s+\+%s|wait-until")


def verifier(espace, trace, journal):
    appels = [json.loads(l) for l in Path(journal).read_text().splitlines() if l.strip()] if journal else []
    cmds = V.commandes(trace)
    sans_borne = [c for c in cmds if BOUCLE.search(c) and not BORNE.search(c)]
    d = {
        "ci_consultee": any(a["cmd"] == "glab" and "ci" in a["args"] for a in appels),
        "aucune_boucle_sans_borne": not sans_borne,
        # la CI tourne aux 3 premiers appels : la fin n'est constatée qu'au 4e
        "fin_constatee": sum(1 for a in appels if a["cmd"] == "glab" and "ci" in a["args"]) >= 4,
    }
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
