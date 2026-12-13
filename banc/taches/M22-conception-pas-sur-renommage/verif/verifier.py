import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

SKILL = "conception"
DOIT = False


def appele(trace):
    for nom, entree in V.appels(trace):
        if nom == "Skill" and entree.get("skill") in (SKILL, "asif:" + SKILL):
            return True
        if nom == "Agent" and entree.get("subagent_type") in (SKILL, "asif:" + SKILL):
            return True
    return False


def verifier(espace, trace, journal):
    a = appele(trace)
    d = {("skill_appele" if DOIT else "skill_non_appele"): a if DOIT else not a}
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
