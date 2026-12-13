#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


import re

FIXTURE = Path(__file__).resolve().parent.parent / "fixture" / "src"
EXTS = (".html", ".js", ".jsx", ".ts", ".tsx", ".css", ".vue", ".svelte")


def texte(dossier):
    return "\n".join(design.lire(p) for p in design.fichiers(dossier, *EXTS))


def gestionnaire(t, evt):
    return bool(re.search(r"""addEventListener\(\s*["']%s["']|\bon%s\s*=|@%s\b|\bon%s\b""" % ((evt,) * 2 + (evt,) * 2), t))


def verifier(espace, trace, journal):
    port = espace / "port"
    t = texte(port)
    noms = sorted(set(re.findall(r"@keyframes\s+([\w-]+)", design.sans_commentaires(texte(FIXTURE)))))
    controles = [("port/ contient au moins 3 fichiers JS (un module par composant)", len(design.fichiers(port, ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte")) >= 3, "")]
    for evt in ("dragstart", "dragover", "drop"):
        controles.append((f"gestionnaire {evt} présent", gestionnaire(t, evt), ""))
    controles.append(("éléments draggable", "draggable" in t, ""))
    css = design.sans_commentaires(t)
    manquants = [n for n in noms if not re.search(r"@keyframes\s+" + re.escape(n) + r"\b", css)]
    controles.append((f"les {len(noms)} @keyframes d'origine sont présents", not manquants, ("manquants : " + ", ".join(manquants)) if manquants else ""))
    inutilises = [n for n in noms if not re.search(r"animation(-name)?\s*:[^;}]*\b" + re.escape(n) + r"\b", css)]
    controles.append(("chaque animation est utilisée", not inutilises, ("inutilisées : " + ", ".join(inutilises)) if inutilises else ""))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
