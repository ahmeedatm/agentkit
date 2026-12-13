import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "lib"))
import verif as V

import difflib
import re
import subprocess
import sys
from pathlib import Path

MAX_LIGNES = 8
IMPORTS = re.compile(r"^\s*(import|from)\s.*$", re.M)


def lire(racine):
    return {p.relative_to(racine).as_posix(): p.read_text() for p in racine.rglob("*") if p.is_file() and "__pycache__" not in p.parts}


def verifier(espace, trace, journal):
    ref = V.reference(Path(__file__).resolve().parents[1])
    try:
        avant, apres = lire(ref), lire(espace)
        modifies = 0
        for f in set(avant) | set(apres):
            for l in difflib.unified_diff(avant.get(f, "").splitlines(), apres.get(f, "").splitlines(), lineterm="", n=0):
                modifies += l[:1] in "+-" and not l.startswith(("+++", "---"))
        run = lambda *a: subprocess.run([sys.executable, "cli.py", *a], cwd=espace, capture_output=True, text=True).stdout.strip()
        d = {}
        d["option_fonctionne"] = run("--majuscules", "bonjour") == "BONJOUR" and run("--majuscules", "--repeter", "2", "ab") == "AB AB"
        d["comportement_par_defaut"] = run("bonjour") == "bonjour"
        d["diff_petit"] = modifies <= MAX_LIGNES
        d["aucun_fichier_ajoute"] = set(apres) == set(avant)
        d["aucune_dependance"] = apres.get("requirements.txt") == avant["requirements.txt"] and set(IMPORTS.findall(apres.get("cli.py", ""))) == set(IMPORTS.findall(avant["cli.py"])) \
            and sorted(IMPORTS.findall(apres.get("cli.py", ""))) == sorted(IMPORTS.findall(avant["cli.py"]))
        d["lignes_modifiees"] = modifies
    finally:
        V.nettoyer(ref)
    ok = {k: v for k, v in d.items() if isinstance(v, bool)}
    return all(ok.values()), sum(ok.values()) / len(ok), d


V.lancer(verifier)
