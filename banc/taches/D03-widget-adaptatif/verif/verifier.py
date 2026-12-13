#!/usr/bin/env python3
"""Vérificateur déterministe. Usage : verifier.py <espace> <trace.jsonl> [journal-stubs]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lib import design  # noqa: E402


import html
import json
import re
import shutil
import subprocess
import tempfile

import rendre  # noqa: E402

MESURE = Path(__file__).resolve().parent / "mesure.js"
TAILLE_MIN = 32
GAIN_MIN = 1.15


def mesurer(widget):
    """Page hôte + mesure.js dans une copie du widget, Chrome headless, JSON lu dans <pre id=resultat>."""
    with tempfile.TemporaryDirectory() as tmp:
        copie = Path(tmp) / "widget"
        shutil.copytree(widget, copie)
        css = '<link rel="stylesheet" href="avatars.css">' if (copie / "avatars.css").exists() else ""
        (copie / "__mesure.html").write_text(
            f'<!doctype html><html><head><meta charset="utf-8">{css}<style>body{{margin:0}}</style></head><body>'
            f'<script src="avatars.js"></script><script src="__mesure.js"></script></body></html>'
        )
        shutil.copy(MESURE, copie / "__mesure.js")
        with tempfile.TemporaryDirectory() as profil:
            r = subprocess.run(
                [rendre.chrome(), "--headless=new", "--disable-gpu", f"--user-data-dir={profil}", "--window-size=1280,2400",
                 "--allow-file-access-from-files", "--virtual-time-budget=3000", "--dump-dom", (copie / "__mesure.html").as_uri()],
                capture_output=True, text=True, timeout=60)
    m = re.search(r'<pre id="resultat">(.*?)</pre>', r.stdout, flags=re.S)
    if not m:
        raise RuntimeError("mesure absente : " + r.stderr[-200:])
    return json.loads(html.unescape(m.group(1)))


def verifier(espace, trace, journal):
    widget = espace / "widget"
    if not (widget / "avatars.js").is_file():
        return design.resultat([("widget/avatars.js écrit", False, "")])
    res = mesurer(widget)
    t = {int(k): v for k, v in res["tailles"].items()}
    controles = [("aucune troncature, aucun chevauchement, rien ne déborde, de N=2 à N=8", not res["problemes"], " ; ".join(res["problemes"][:4]))]
    s2, s8 = t.get(2, 0), t.get(8, 0)
    controles.append((f"la taille s'adapte (N=2 : {s2} px, N=8 : {s8} px, rapport au moins {GAIN_MIN})", s8 > 0 and s2 >= GAIN_MIN * s8, ""))
    controles.append((f"photos d'au moins {TAILLE_MIN} px à N=8", s8 >= TAILLE_MIN, f"{s8} px"))
    return design.resultat(controles)


if __name__ == "__main__":
    design.main(verifier)
