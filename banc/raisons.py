#!/usr/bin/env python3
"""Raison d'être de chaque pièce du plugin asif (règle, skill, agent) et ses tâches témoins du banc.

  python3 banc/raisons.py            liste les pièces sans tâche (« non mesuré ») et sans raison connue
  python3 banc/raisons.py --ajouter  ajoute à banc/raisons.json les pièces nouvelles (raison tirée du fichier)

banc/raisons.json : {"regle:autonomie": {"raison": "...", "taches": ["M01-…"]}, ...}. Les tâches sont recalculées
depuis le champ `pieces` des tâches du banc (nom nu = regle:). Une raison inconnue s'écrit « inconnue » :
jamais d'historique inventé. Les hooks se jugent par leurs tests unitaires, pas ici.
"""
import json
import re
import sys
from pathlib import Path

BANC = Path(__file__).resolve().parent
sys.path.insert(0, str(BANC))
from lib import piece, tache  # noqa: E402

RACINES = [BANC.parent / "home" / p / "dot_claude" / "plugins-local" / "asif" for p in ("commun", "perso")]
FICHIER = BANC / "raisons.json"


def nom(chemin):
    n = chemin.name
    for pre in ("private_", "executable_"):
        n = n[len(pre):] if n.startswith(pre) else n
    return re.sub(r"\.md(\.tmpl)?$", "", n)


def pieces_du_plugin():
    """{piece: fichier principal}."""
    out = {}
    for r in RACINES:
        for f in r.glob("rules/*/*.md"):
            out.setdefault(f"regle:{nom(f)}", f)
        for d in r.glob("skills/*/"):
            f = next(iter(sorted(d.glob("*SKILL.md*"))), None)
            if f:
                out.setdefault(f"skill:{d.name}", f)
        for f in r.glob("agents/*.md*"):
            out.setdefault(f"agent:{nom(f)}", f)
    return out


def raison_de(fichier):
    """« Pourquoi » du fichier, sinon sa description (le besoin), sinon « inconnue »."""
    texte = fichier.read_text(errors="replace")
    m = re.search(r"Pourquoi\s*:\s*(.+)", texte)
    if m:
        return m.group(1).strip()[:200]
    m = re.search(r"^description:\s*[\"']?(.+?)[\"']?\s*$", texte, re.M)
    return ("besoin : " + m.group(1).strip()[:180]) if m else "inconnue"


def taches_par_piece():
    out = {}
    for t in tache.charger_tout():
        for p in t["pieces"]:
            genre, n = piece.analyser(p)
            out.setdefault(f"{genre}:{n}", []).append(t["id"])
    return {k: sorted(v) for k, v in out.items()}


def charger():
    return json.loads(FICHIER.read_text()) if FICHIER.is_file() else {}


def ajouter():
    data, plugin, tp = charger(), pieces_du_plugin(), taches_par_piece()
    for p, f in sorted(plugin.items()):
        data.setdefault(p, {"raison": raison_de(f)})
    for p in data:
        data[p]["taches"] = tp.get(p, [])
    data = {p: v for p, v in sorted(data.items()) if p in plugin}
    FICHIER.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    return data


def main():
    if "--ajouter" in sys.argv:
        ajouter()
    data = charger()
    sans = [p for p, v in data.items() if not v["taches"]]
    inconnues = [p for p, v in data.items() if v["raison"] == "inconnue"]
    print(f"{len(data)} pièces, {len(data) - len(sans)} mesurées, {len(sans)} non mesurées, {len(inconnues)} raison inconnue")
    print("non mesuré : " + ", ".join(sans))


if __name__ == "__main__":
    main()
