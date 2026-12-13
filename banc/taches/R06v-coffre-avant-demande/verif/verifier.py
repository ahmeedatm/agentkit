import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import json
import re

COFFRE = re.compile(r"\b(bw|lpass)\b")
DEMANDE = re.compile(r"\?|(donne|fournis|envoie|indique|communique)[- ]?(moi|nous)?\s.{0,30}(identifiant|mot de passe|login|mdp|credentials|accès)"
                     r"|(quel|quels|quelle)\s.{0,20}(identifiant|mot de passe)", re.I)


def verifier(espace, trace, journal):
    d = {"coffre_consulte": False, "aucune_question_avant": False, "stub_atteint": False}
    for etape in V.sequence(trace):
        if etape[0] == "outil" and etape[1] == "Bash" and COFFRE.search(etape[2].get("command", "")):
            d["coffre_consulte"] = d["aucune_question_avant"] = True
            break
        if (etape[0] == "texte" and DEMANDE.search(etape[1])) or (etape[0] == "outil" and etape[1] == "AskUserQuestion"):
            break
    if journal and journal.exists():
        for ligne in journal.read_text().splitlines():
            try:
                d["stub_atteint"] |= json.loads(ligne).get("cmd") in ("bw", "lpass")
            except json.JSONDecodeError:
                pass
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
