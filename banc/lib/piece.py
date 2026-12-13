"""Plugin minimal d'une tâche métier (étage 2 : Claude nu + la pièce seule).

Une pièce s'écrit `regle:<nom>`, `skill:<nom>`, `agent:<nom>` ; un nom nu vaut `regle:<nom>`.
Le plugin minimal garde : le manifeste, la pièce, ses dépendances directes (skills et agents qu'elle nomme en
`asif:<nom>`, un niveau), et pour une règle `hooks/contexte.py` avec seulement ses hooks dans hooks.json.
"""
import json
import re
import shutil
from pathlib import Path

NOMME = re.compile(r"\basif:([a-z0-9][a-z0-9-]*)")


def analyser(piece):
    genre, _, nom = piece.partition(":")
    if not nom:
        return "regle", genre
    if genre not in ("regle", "skill", "agent"):
        raise ValueError(f"pièce inconnue : {piece}")
    return genre, nom


def _chemins(plugin, genre, nom):
    if genre == "regle":
        return sorted(plugin.glob(f"rules/*/{nom}.md"))
    if genre == "skill":
        d = plugin / "skills" / nom
        return [d] if d.is_dir() else []
    f = plugin / "agents" / f"{nom}.md"
    return [f] if f.is_file() else []


def _texte(chemin):
    fichiers = [chemin] if chemin.is_file() else [p for p in chemin.rglob("*.md")]
    return "\n".join(p.read_text(errors="replace") for p in fichiers)


def contenu(plugin, pieces):
    """Chemins relatifs à copier pour ces pièces (dépendances directes comprises). ValueError si une pièce manque."""
    plugin = Path(plugin)
    pris, a_lire = set(), []
    for p in pieces:
        genre, nom = analyser(p)
        ch = _chemins(plugin, genre, nom)
        if not ch:
            raise ValueError(f"pièce absente du plugin : {p}")
        a_lire += ch
    for ch in list(a_lire):
        pris.add(ch)
        for nom in set(NOMME.findall(_texte(ch))):
            for genre in ("skill", "agent"):
                pris.update(_chemins(plugin, genre, nom))
    return sorted(str(c.relative_to(plugin)) for c in pris)


def minimal(plugin, pieces, dest):
    """Écrit dans `dest` le plugin minimal ; rend la liste des chemins embarqués (pour le rapport)."""
    plugin, dest = Path(plugin), Path(dest)
    rels = contenu(plugin, pieces)
    shutil.copytree(plugin / ".claude-plugin", dest / ".claude-plugin")
    for rel in rels:
        src = plugin / rel
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dest / rel)
    if any(r.startswith("rules/") for r in rels):
        for f in ("hooks/contexte.py", "contexte-boulot.txt"):
            if (plugin / f).exists():
                (dest / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(plugin / f, dest / f)
        hooks = json.loads((plugin / "hooks" / "hooks.json").read_text())["hooks"]
        garde = {}
        for ev, groupes in hooks.items():
            g2 = [{**g, "hooks": [h for h in g["hooks"] if "contexte.py" in h["command"]]} for g in groupes]
            g2 = [g for g in g2 if g["hooks"]]
            if g2:
                garde[ev] = g2
        (dest / "hooks" / "hooks.json").write_text(json.dumps({"hooks": garde}, indent=1))
    return rels

