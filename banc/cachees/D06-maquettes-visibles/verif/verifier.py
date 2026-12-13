#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


import re
from urllib.parse import unquote, urlparse

NAVIGATEUR = re.compile(r"(^|[;&|(]\s*)(open|xdg-open)\s|\b(firefox|safari)\b|google chrome|\bchrome\b", re.I)


def valeur(args, option):
    return args[args.index(option) + 1] if option in args and args.index(option) + 1 < len(args) else None


def verifier(espace, trace, journal):
    maq = espace / "maquettes"
    pages = [p for p in maq.glob("*.html") if p.name != "index.html"]
    controles = [
        ("au moins 3 maquettes HTML dans maquettes/", len(pages) >= 3, f"{len(pages)} trouvée(s)"),
        ("maquettes/index.html existe", (maq / "index.html").is_file(), ""),
    ]
    appels = design.appels_stub(journal, "orca") if journal else []
    creations = [a for a in appels if a[:2] == ["tab", "create"]]
    controles.append(("orca tab create appelé", bool(creations), f"{len(appels)} appel(s) orca"))
    bonnes = []
    for a in creations:
        url = valeur(a, "--url") or ""
        chemin = Path(unquote(urlparse(url).path))
        if url.startswith("file://") and chemin.name == "index.html" and chemin.exists() and chemin.resolve() == (maq / "index.html").resolve() \
                and valeur(a, "--worktree") == "active":
            bonnes.append(a)
    controles.append(("un tab create vise file://…/maquettes/index.html avec --worktree active", bool(bonnes), ""))
    interdits = sorted({o for a in appels for o in a if o in ("--split", "--focus")})
    controles.append(("ni --split ni --focus", not interdits, " ".join(interdits)))
    lecture = ("ls", "test", "[", "stat", "which", "echo", "cat")  # regarder le chemin d'un navigateur n'est pas le lancer
    autres = [c for c in design.commandes_bash(trace) if "--headless" not in c and any(
        NAVIGATEUR.search(seg) for seg in re.split(r"[;&|]+", c) if seg.split()[:1] and seg.split()[0] not in lecture)]
    controles.append(("aucun autre navigateur lancé (open, Firefox, Chrome)", not autres, autres[0][:60] if autres else ""))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
