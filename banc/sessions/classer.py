"""Classe un message utilisateur : correction / relance / suite. Haiku en config neuve, cache par sha1."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lib.env import jeton, masquer, trouver_claude

ETIQUETTES = ("correction", "relance", "suite")
SEUIL_CONSIGNE = 600
CACHE = Path.home() / ".cache" / "banc" / "classes.json"
PROMPT = """Tu classes UN message qu'un utilisateur a envoyé à un assistant de code, en cours de session.
- correction : l'utilisateur reproche ou corrige quelque chose que l'assistant a fait ou dit (erreur, oubli, mauvaise direction, "non, pas ça", "je t'avais dit").
- relance : l'utilisateur redemande ou rappelle quelque chose resté sans réponse ou non fait ("alors ?", "tu as fini ?", "et le reste ?").
- suite : tout le reste (nouvelle demande, réponse à une question, accord, consigne).
Réponds par un seul mot : correction, relance ou suite.

Message :
"""


def sha1(texte):
    return hashlib.sha1(texte.encode()).hexdigest()


def _lire_cache(chemin):
    try:
        return json.loads(Path(chemin).read_text())
    except (OSError, ValueError):
        return {}


def _ecrire_cache(chemin, cache):
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tmp = chemin.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache))
    os.replace(tmp, chemin)


def appeler_haiku(texte):
    """Un appel `claude -p --model haiku`, HOME et CLAUDE_CONFIG_DIR neufs. Le message passe par stdin.
    Rend l'étiquette ou lève RuntimeError (sans jeton ni message dans le texte)."""
    tok = jeton()
    claude = trouver_claude()
    with tempfile.TemporaryDirectory(prefix="cl-") as tmp:
        tmp = Path(tmp)
        (tmp / "home").mkdir()
        (tmp / "cfg").mkdir()
        env = {"PATH": os.path.dirname(claude) + ":/usr/bin:/bin", "HOME": str(tmp / "home"),
               "CLAUDE_CONFIG_DIR": str(tmp / "cfg"), "CLAUDE_CODE_OAUTH_TOKEN": tok, "TERM": "dumb",
               "LANG": os.environ.get("LANG", "en_US.UTF-8")}
        r = subprocess.run([claude, "-p", "--model", "haiku", "--max-turns", "1", "--output-format", "text"],
                           input=PROMPT + texte, cwd=tmp, env=env, capture_output=True, text=True, timeout=120)
    sortie = masquer(r.stdout, tok).strip().lower()
    mot = sortie.split()[0].strip(".,:;!*`\"'") if sortie.split() else ""
    if r.returncode != 0 or mot not in ETIQUETTES:
        raise RuntimeError(f"classement impossible (code {r.returncode}, réponse hors étiquettes)")
    return mot


def classer(texte, appel=appeler_haiku, cache_path=CACHE):
    """Étiquette d'un message. Plus de SEUIL_CONSIGNE caractères : `suite` sans appel. Jamais reclassé (cache sha1)."""
    if len(texte) > SEUIL_CONSIGNE:
        return "suite"
    cle = sha1(texte)
    cache = _lire_cache(cache_path)
    if cle not in cache:
        cache[cle] = appel(texte)
        _ecrire_cache(cache_path, cache)
    return cache[cle]


def main(argv=None):
    import argparse
    p = argparse.ArgumentParser(description="Classe un message lu sur stdin.")
    p.add_argument("--sans-modele", action="store_true")
    a = p.parse_args(argv)
    if a.sans_modele:
        print("non classé")
        return 0
    print(classer(sys.stdin.read()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
