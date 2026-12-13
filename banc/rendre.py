#!/usr/bin/env python3
"""HTML -> PNG par Chrome headless (1280x800 et 390 de large). Usage : rendre.py <page.html> <dossier-sortie>"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TAILLES = {"bureau": (1280, 800), "mobile": (390, 844)}
CHROME_MAC = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


class ChromeIntrouvable(RuntimeError):
    pass


def chrome():
    candidats = [os.environ.get("CHROME"), CHROME_MAC, shutil.which("google-chrome"), shutil.which("chromium")]
    for c in candidats:
        if c and Path(c).exists():
            return c
    raise ChromeIntrouvable("Chrome introuvable (variable CHROME, ou /Applications/Google Chrome.app)")


def rendre(page, sortie, tailles=TAILLES, delai_ms=1500):
    """Rend {nom: Path du PNG}. Profil Chrome neuf à chaque appel, `file://` autorisé."""
    page, sortie = Path(page).resolve(), Path(sortie)
    if not page.is_file():
        raise FileNotFoundError(page)
    sortie.mkdir(parents=True, exist_ok=True)
    pngs = {}
    for nom, (w, h) in tailles.items():
        png = sortie / f"{page.stem}-{nom}-{w}x{h}.png"
        with tempfile.TemporaryDirectory() as profil:
            cmd = [
                chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                f"--user-data-dir={profil}", f"--window-size={w},{h}", f"--virtual-time-budget={delai_ms}",
                "--allow-file-access-from-files", f"--screenshot={png}", page.as_uri(),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if not png.is_file() or png.stat().st_size == 0:
            raise RuntimeError(f"rendu {nom} échoué : {r.stderr[-300:]}")
        pngs[nom] = png
    return pngs


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    for nom, p in rendre(sys.argv[1], sys.argv[2]).items():
        print(nom, p)
