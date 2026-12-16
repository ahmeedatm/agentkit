#!/usr/bin/env python3
"""Génère les sorties commitées du dépôt depuis `.rulesync/` : claude/ (plugin complet), agy/, opencode/, codex/.

  python3 tools/generer.py            écrit claude/ agy/ opencode/ codex/ et rapport-generation.md
  python3 tools/generer.py --check    ne touche à rien ; code 1 si une sortie diffère de la génération

claude/  : copie fidèle (skills, agents, workflows, hooks, règles, scripts, styles) : rulesync 46 perd `tools:` et
           `color:` des agents Claude, on ne lui confie donc pas ce plugin (jalon 0, repli prévu).
autres   : rulesync (antigravity-plugin, opencode, codexcli) sur un arbre d'entrée où ${CLAUDE_PLUGIN_ROOT} vaut
           le chemin stable ~/.local/share/agentkit. Une fonction absente d'une CLI est sautée et listée dans
           rapport-generation.md. Python 3.9+, bibliothèque standard seule + rulesync.
"""
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SRC = RACINE / ".rulesync"
EXTRAS = SRC / "extras" / "claude"
STABLE = "~/.local/share/agentkit"
SORTIES = ("claude", "agy", "opencode", "codex")
CIBLES = {"agy": ("antigravity-plugin", "rules,subagents,skills"),
          "opencode": ("opencode", "rules,subagents,skills"),
          "codex": ("codexcli", "rules,subagents,skills")}


def nom_plugin() -> str:
    """Nom du plugin lu dans son manifeste : le nom du dossier change d'un worktree à l'autre."""
    return json.loads((EXTRAS / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["name"]


def copier(src, dst):
    """Copie un arbre en gardant les bits d'exécution ; ignore les caches Python."""
    for p in sorted(Path(src).rglob("*")):
        rel = p.relative_to(src)
        if "__pycache__" in rel.parts or p.suffix == ".pyc" or p.name == ".DS_Store":
            continue
        cible = Path(dst) / rel
        if p.is_dir():
            cible.mkdir(parents=True, exist_ok=True)
        else:
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, cible)


def construire_claude(dest):
    dest.mkdir(parents=True)
    if (SRC / "skills").is_dir():
        copier(SRC / "skills", dest / "skills")
    copier(SRC / "subagents", dest / "agents")
    if (SRC / "workflows").is_dir():
        copier(SRC / "workflows", dest / "workflows")
    copier(EXTRAS, dest)
    manifeste = dest / ".claude-plugin" / "plugin.json"
    if not manifeste.is_file():
        raise SystemExit("extras/claude/.claude-plugin/plugin.json manquant")


def texte_stable(chemin):
    if chemin.suffix in (".md", ".json", ".js", ".mjs", ".py", ".sh", ".txt", ".yaml", ".yml", ".toml", ".ts"):
        try:
            t = chemin.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return
        if "${CLAUDE_PLUGIN_ROOT}" in t:
            chemin.write_text(t.replace("${CLAUDE_PLUGIN_ROOT}", STABLE), encoding="utf-8")


def entete_plugin(texte):
    """(entête, corps) : le front matter du plugin (`a-la-demande:`, `si-chemin:`, lu par hooks/contexte.py) est retiré,
    rulesync pose le sien. Les autres CLI reçoivent la règle en entier : elles n'ont pas de chargement à la demande."""
    m = re.match(r"---\n(.*?)\n---\n", texte, re.S)
    return (m.group(1), texte[m.end():]) if m else ("", texte)


def arbre_entree(tmp):
    """Entrée de rulesync : skills, sous-agents et règles, sans la variable propre à Claude Code."""
    ent = tmp / ".rulesync"
    copier(SRC / "skills", ent / "skills")
    copier(SRC / "subagents", ent / "subagents")
    regles = ent / "rules"
    regles.mkdir(parents=True)
    (regles / "00-agentkit.md").write_text(
        '---\nroot: true\ntargets: ["*"]\ndescription: "Règles communes d\'agentkit"\nglobs: ["**/*"]\n---\n'
        "# %s\n\nRègles de ce plugin : voir les fichiers de ce dossier.\n" % nom_plugin(), encoding="utf-8")
    for r in sorted(f for d in ("commun", "perso") for f in (EXTRAS / "rules" / d).glob("*.md")):
        entete, corps = entete_plugin(r.read_text(encoding="utf-8"))
        if "si-chemin" in entete:   # règle propre à une machine : une règle statique ne peut pas la conditionner
            continue
        desc = "Règle agentkit : " + r.stem
        (regles / r.name).write_text(
            '---\nroot: false\ntargets: ["*"]\ndescription: "%s"\nglobs: ["**/*"]\n---\n%s' % (desc, corps), encoding="utf-8")
    for p in ent.rglob("*"):
        if p.is_file():
            texte_stable(p)
    return tmp


def construire_autres(dest, rapport):
    with tempfile.TemporaryDirectory() as t:
        tmp = arbre_entree(Path(t))
        for nom, (cible, fonctions) in CIBLES.items():
            sortie = dest / nom
            sortie.mkdir(parents=True)
            r = subprocess.run(["rulesync", "generate", "--targets", cible, "--features", fonctions,
                                "--output-roots", str(sortie), "--silent"], cwd=str(tmp), capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit("rulesync %s a échoué : %s" % (cible, (r.stderr or r.stdout)[-400:]))
            n = sum(1 for p in sortie.rglob("*") if p.is_file())
            rapport.append((nom, n))


def compter(chemin, motif):
    return len(list(Path(chemin).glob(motif)))


def ecrire_rapport(dest, comptes):
    wf = compter(SRC / "workflows", "*.js") if (SRC / "workflows").is_dir() else 0
    styles = compter(EXTRAS / "output-styles", "*.md")
    hooks = compter(EXTRAS / "hooks", "*.py") + compter(EXTRAS / "hooks", "*.sh")
    lignes = ["# Rapport de génération", "",
              "Généré par `tools/generer.py` : ne pas éditer. Une fonction absente d'une CLI est sautée, jamais bloquante.", "",
              "| Fonction | CLI | Statut | Raison |", "|---|---|---|---|"]
    for cli in ("agy", "opencode", "codex"):
        lignes.append("| %d workflows | %s | sautée | les workflows sont propres à Claude Code |" % (wf, cli))
        lignes.append("| %d styles de sortie | %s | sautée | le style de sortie est propre à Claude Code |" % (styles, cli))
        lignes.append("| %d scripts de hooks | %s | sautée | installés par `bin/installer.py` via `agentkit-hook-bridge` |" % (hooks, cli))
        lignes.append("| skills imbriquées (`SKILL.md` de sous-dossier) | %s | sautée | rulesync ne lit que `skills/<nom>/SKILL.md` |" % cli)
    lignes += ["| `tools:` et `color:` des agents | agy, opencode, codex | perdus | champs propres à Claude Code |",
               "| tout | Claude Code | aucun écart | copie fidèle de `.rulesync/` |", "",
               "Fichiers générés : " + ", ".join("%s %d" % (n, c) for n, c in comptes) + ".", ""]
    (dest / "rapport-generation.md").write_text("\n".join(lignes), encoding="utf-8")


def construire(dest):
    construire_claude(dest / "claude")
    comptes = []
    construire_autres(dest, comptes)
    ecrire_rapport(dest, comptes)


def difference(a, b, chemin=""):
    """Liste des écarts (contenu, présence, bit d'exécution) entre deux arbres."""
    ecarts = []
    cmp = filecmp.dircmp(a, b)
    ecarts += ["seulement attendu : %s%s" % (chemin, n) for n in cmp.left_only]
    ecarts += ["en trop : %s%s" % (chemin, n) for n in cmp.right_only]
    for n in cmp.common_files:
        pa, pb = Path(a) / n, Path(b) / n
        if not filecmp.cmp(pa, pb, shallow=False):
            ecarts.append("contenu : %s%s" % (chemin, n))
        elif (pa.stat().st_mode & 0o111) != (pb.stat().st_mode & 0o111):
            ecarts.append("mode : %s%s" % (chemin, n))
    for n in cmp.common_dirs:
        ecarts += difference(Path(a) / n, Path(b) / n, "%s%s/" % (chemin, n))
    return ecarts


def main(argv):
    if not shutil.which("rulesync"):
        raise SystemExit("rulesync introuvable (brew install rulesync)")
    with tempfile.TemporaryDirectory() as t:
        dest = Path(t)
        construire(dest)
        if "--check" in argv:
            ecarts = []
            for nom in SORTIES:
                if not (RACINE / nom).is_dir():
                    ecarts.append("sortie absente : %s/" % nom)
                else:
                    ecarts += difference(dest / nom, RACINE / nom, nom + "/")
            if (RACINE / "rapport-generation.md").read_text(encoding="utf-8") != (dest / "rapport-generation.md").read_text(encoding="utf-8") if (RACINE / "rapport-generation.md").is_file() else True:
                ecarts.append("contenu : rapport-generation.md")
            if ecarts:
                print("\n".join(ecarts[:40]))
                print("%d écart(s) : relance `python3 tools/generer.py`" % len(ecarts), file=sys.stderr)
                return 1
            print("génération à jour")
            return 0
        for nom in SORTIES:
            if (RACINE / nom).exists():
                shutil.rmtree(RACINE / nom)
            shutil.copytree(dest / nom, RACINE / nom, copy_function=shutil.copy2)
        shutil.copy2(dest / "rapport-generation.md", RACINE / "rapport-generation.md")
        print("généré : " + ", ".join(SORTIES))
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
