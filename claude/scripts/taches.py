#!/usr/bin/env python3
"""File de tâches de la session : ajoute, fait, bloque, voir, vide.

État JSON dans ${XDG_STATE_HOME:-~/.local/state}/asif/taches/<id>.json.
id = $CLAUDE_CODE_SESSION_ID, sinon nom de la branche git, sinon « defaut ».
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

LIBELLES = {"faire": "à faire", "fait": "fait", "bloque": "bloqué"}


def identifiant() -> str:
    brut = os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    if not brut:
        try:
            r = subprocess.run(["git", "branch", "--show-current"], capture_output=True, text=True, timeout=5)
            brut = r.stdout.strip() if r.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            brut = ""
    return re.sub(r"[^A-Za-z0-9._-]", "_", brut) or "defaut"


def chemin_etat(ident: str | None = None) -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "asif" / "taches" / f"{ident or identifiant()}.json"


def charger(chemin: Path) -> list[dict]:
    try:
        return json.loads(chemin.read_text(encoding="utf-8")).get("taches", [])
    except (OSError, ValueError, AttributeError):
        return []


def sauver(chemin: Path, taches: list[dict]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps({"taches": taches}, ensure_ascii=False, indent=1), encoding="utf-8")


def en_cours(taches: list[dict]) -> int | None:
    """Index (0-based) de la 1re tâche à faire, sinon None."""
    return next((i for i, t in enumerate(taches) if t["etat"] == "faire"), None)


def compteur(taches: list[dict]) -> str:
    n = len(taches)
    i = en_cours(taches)
    if i is None:
        return f"[{n}/{n}] terminé" if n else "file vide"
    return f"[{i + 1}/{n}] {taches[i]['texte']}"


def rendu(taches: list[dict]) -> str:
    cur = en_cours(taches)
    lignes = []
    for i, t in enumerate(taches):
        etat = "en cours" if i == cur else LIBELLES[t["etat"]]
        suite = f" (raison : {t['raison']})" if t["etat"] == "bloque" and t.get("raison") else ""
        lignes.append(f"{i + 1}. [{etat}] {t['texte']}{suite}")
    lignes.append(compteur(taches))
    return "\n".join(lignes)


def afficher_en_direct(taches: list[dict]) -> None:
    """Orca (commentaire du worktree) puis ligne T3 ; une erreur orca n'échoue jamais `taches`.

    File vide : le commentaire Orca est effacé et le fil T3 perd son préfixe [k/N]."""
    ligne = compteur(taches) if taches else ""
    if not os.environ.get("T3CODE_THREAD_ID"):
        # `ide etat` reconnaît le canal (Orca : n'importe quelle variable ORCA_*) ; hors Orca il ne fait rien.
        ide = Path(__file__).resolve().parent.parent / "bin" / "ide"
        try:
            r = subprocess.run([sys.executable, str(ide), "etat", ligne], capture_output=True, text=True, timeout=15)
            if r.returncode != 0:
                print(f"orca: échec ({r.returncode}) {(r.stderr or r.stdout).strip()}", file=sys.stderr)
        except (OSError, subprocess.SubprocessError) as e:
            print(f"orca: {e}", file=sys.stderr)
    if os.environ.get("T3CODE_THREAD_ID"):
        prefixe = ligne.split("]", 1)[0] + "]" if taches else ""
        print(f'T3: préfixe du titre du fil = "{prefixe}"')


def numero(arg: str, taches: list[dict]) -> int:
    try:
        n = int(arg)
    except ValueError:
        raise SystemExit(f"taches: numéro invalide « {arg} »")
    if not 1 <= n <= len(taches):
        raise SystemExit(f"taches: pas de tâche {n} (file de {len(taches)})")
    return n - 1


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"ajoute", "fait", "bloque", "voir", "vide"}:
        print('usage: taches ajoute "texte" [--tete] | fait <n> | bloque <n> "raison" | voir | vide', file=sys.stderr)
        return 2
    cmd, args = argv[0], argv[1:]
    chemin = chemin_etat()
    taches = charger(chemin)
    if cmd == "voir":
        print(rendu(taches) if taches else "file vide")
        return 0
    if cmd == "ajoute":
        tete = "--tete" in args
        mots = [a for a in args if a != "--tete"]
        if not mots:
            raise SystemExit("taches: texte manquant")
        tache = {"texte": " ".join(mots), "etat": "faire"}
        taches.insert(0, tache) if tete else taches.append(tache)
    elif cmd == "fait":
        if len(args) != 1:
            raise SystemExit("taches: fait <n>")
        t = taches[numero(args[0], taches)]
        t["etat"] = "fait"
        t.pop("raison", None)
    elif cmd == "bloque":
        if len(args) < 2:
            raise SystemExit('taches: bloque <n> "raison"')
        t = taches[numero(args[0], taches)]
        t["etat"], t["raison"] = "bloque", " ".join(args[1:])
    else:  # vide
        taches = []
    sauver(chemin, taches)
    print(rendu(taches) if taches else "file vide")
    afficher_en_direct(taches)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
