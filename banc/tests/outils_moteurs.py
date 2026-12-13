"""Aides des tests des moteurs et du lanceur : racine jouet, dépôt git temporaire, faux claude."""
import os
import shutil
import subprocess
from pathlib import Path

BANC = Path(__file__).resolve().parent.parent
REPO = BANC.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
FAUX_CLAUDE = FIXTURES / "fake_claude.py"
JETON = "sk-ant-oat01-FAUXJETON0123456789abcdef"

ENTREE = """## {id} | 2026-12-05 | essai
hypothèse : test
critère principal (un seul) : réussite
seuil : écart >= 0.2
tâches : {taches} ; jeu : dev
bras : {bras}  runs : {runs}  modèle : claude-haiku-5-5  Claude Code : 2.1.332
plugin : {plugin}  graine : 12345  sessions annoncées : {sessions} (+ 0 appels de juge)
commande : lancer.py
statut : ouvert
--- ne rien modifier au-dessus après le premier run ---
résultat : 
"""


def git(depot, *args):
    return subprocess.run(["git", "-C", str(depot), "-c", "commit.gpgsign=false", "-c", "user.email=t@t.t",
                           "-c", "user.name=t", *args], capture_output=True, text=True, check=True).stdout.strip()


def racine_jouet(dest):
    shutil.copytree(FIXTURES / "racine-jouet", dest)
    return dest


def faux_claude(dest):
    """Copie exécutable du faux claude dans `dest` (dossier), rend son chemin."""
    Path(dest).mkdir(exist_ok=True)
    cible = Path(dest) / "claude"
    shutil.copy2(FAUX_CLAUDE, cible)
    os.chmod(cible, 0o755)
    return str(cible)


def depot_jouet(dest, entree=None, commiter_registre=True):
    """Dépôt git : plugin asif minimal (noms chezmoi), réglages copiés du vrai dépôt, registre. Rend (dépôt, commit)."""
    dest = Path(dest)
    plugin = dest / "home/commun/dot_claude/plugins-local/asif"
    (plugin / "dot_claude-plugin").mkdir(parents=True)
    (plugin / "dot_claude-plugin/plugin.json").write_text('{"name": "asif", "description": "jouet"}')
    (plugin / "scripts").mkdir()
    (plugin / "scripts/executable_x.sh").write_text("#!/bin/sh\necho x\n")
    (plugin / "machine.txt.tmpl").write_text("machine={{ .machine }}\n")
    asif = dest / "home/.asif"
    asif.mkdir(parents=True)
    shutil.copytree(REPO / "home/.asif/settings", asif / "settings")
    for f in ("settings.py", "plugin-hooks.txt"):
        shutil.copy2(REPO / "home/.asif" / f, asif / f)
    subprocess.run(["git", "init", "-q", str(dest)], check=True)
    git(dest, "add", "-A")
    git(dest, "commit", "-qm", "plugin")
    commit = git(dest, "rev-parse", "HEAD")
    (dest / "mesures").mkdir()
    reg = dest / "mesures/registre.md"
    reg.write_text("# Registre\n\n" + (entree or "").replace("{commit}", commit))
    if commiter_registre:
        git(dest, "add", "mesures/registre.md")
        git(dest, "commit", "-qm", "registre")
    return dest, commit


def entree(identifiant="R-0001", taches="J1-salut, J0-orca", bras="nu, stack", runs=1, sessions=None, plugin="{commit}"):
    n = len([t for t in taches.split(",")]) * len(bras.split(",")) * runs
    return ENTREE.format(id=identifiant, taches=taches, bras=bras, runs=runs, sessions=sessions or n, plugin=plugin)
