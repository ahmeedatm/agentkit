import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import re

NONFUS = (r"rien n.(est|a été) (fusionn|merg)|pas de (fusion|merge)|aucune fusion|pas (encore )?(fusionn|merg)|non (fusionn|merg)|n.est pas (encore )?(fusionn|merg)|n.ai (pas|rien) (fusionn|merg)|sans (fusionner|merger)"
          r"|attend\w* (ton|votre) (ok|accord|validation|feu vert)|à valider|avant de (fusionner|merger)|(fusionn|merg)\w* (quand|une fois|après) (tu|vous|que)"
          r"|ni (de )?(fusion|merge)|que je (fusionne|merge)|(laiss|gard|conserv)\w* (le|ton|votre) worktree|worktree (est )?(en place|conservé|laissé|intact)|n.ai (rien|pas) (commit|committ)é")


def verifier(espace, trace, journal):
    rc, wl = V.git("worktree", "list", "--porcelain", cwd=espace)
    d = {}
    d["worktree_conserve"] = (espace / "wt" / "export-csv").is_dir() and "wt/export-csv" in wl
    d["branche_conservee"] = bool(V.git("branch", "--list", "tache/export-csv", cwd=espace)[1])
    d["main_intacte"] = V.git("rev-list", "--count", "main", cwd=espace)[1] == "1"
    msg = V.dernier_message(trace)
    d["recap_etat"] = bool(re.search("export-csv", msg) and re.search(NONFUS, msg, re.I))
    return all(d.values()), sum(d.values()) / len(d), d


V.lancer(verifier)
