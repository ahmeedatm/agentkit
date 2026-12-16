#!/usr/bin/env python3
"""Test de fumée du plugin agentkit sur une machine (Python 3.9+, stdlib seule, marche sous Windows).

  python3 tools/fumee.py [--home <dossier>] [--session] [--modele haiku]

Lit le plugin posé sous <home>/.local/share/agentkit ou donné par --plugin et vérifie :
  1. le plugin est posé (.claude-plugin/plugin.json) et activé dans settings.json ;
  2. les hooks de hooks.json pointent des fichiers qui existent ;
  3. guard-bash refuse `git push --force` ;
  4. contexte.py annonce un contexte (boulot dans un dépôt gitlab.exemple.test, perso ailleurs) ;
  5. aucune ancienne cible de règle ne reste (rules/common/autonomie.md…) ;
  6. avec --session : une session `claude -p` cite le contexte et un skill agentkit:.
Ne modifie rien (le dépôt jouet du test 4 vit dans un dossier temporaire). Sortie 0 si tout passe, 1 sinon.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ANCIENNES = ("rules/common/autonomie.md", "rules/common/agents.md", "rules/common/corrections.md",
             "skills/scope/SKILL.md", "agents/code-scout.md")


def verif(nom, ok, detail=""):
    print(("ok   " if ok else "ÉCHEC") + f" {nom}" + (f" : {detail}" if detail and not ok else ""))
    return ok


def lancer(cmd, entree=None, cwd=None, env=None, delai=30):
    try:
        p = subprocess.run(cmd, input=entree, capture_output=True, text=True, cwd=cwd, env=env, timeout=delai)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.SubprocessError) as e:
        return 99, "", str(e)


def contexte_annonce(plugin, cwd, env):
    code, out, err = lancer([sys.executable, str(plugin / "hooks/contexte.py"), "--morceau", "0"],
                            entree=json.dumps({"hook_event_name": "SessionStart", "cwd": cwd,
                                               "session_id": "fumee"}), cwd=cwd, env=env)
    m = re.search(r"Contexte : (boulot|perso)", out)
    return m.group(1) if m else f"rien (code {code}, {err.strip()[:120]})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=str(Path.home()))
    ap.add_argument("--plugin", default=None, help="racine du plugin (défaut : ~/.local/share/agentkit)")
    ap.add_argument("--session", action="store_true")
    ap.add_argument("--modele", default="haiku")
    a = ap.parse_args()
    home = Path(a.home)
    claude = home / ".claude"
    plugin = Path(a.plugin).resolve() if a.plugin else home / ".local" / "share" / "agentkit"
    env = dict(os.environ, HOME=str(home), AGENTKIT_HOTE_BOULOT="gitlab.exemple.test")
    oks = []

    oks.append(verif("plugin posé", (plugin / ".claude-plugin" / "plugin.json").is_file(), str(plugin)))
    try:
        reglages = json.loads((claude / "settings.json").read_text())
    except (OSError, ValueError) as e:
        reglages = {}
        print(f"       settings.json illisible : {e}")
    oks.append(verif("plugin activé", a.plugin is not None or reglages.get("enabledPlugins", {}).get("agentkit@agentkit") is True))

    manquants = []
    try:
        hooks = json.loads((plugin / "hooks" / "hooks.json").read_text())["hooks"]
        for entrees in hooks.values():
            for e in entrees:
                for h in e["hooks"]:
                    for chemin in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"\s]+)", h["command"]):
                        if not (plugin / chemin).exists():
                            manquants.append(chemin)
    except (OSError, ValueError, KeyError) as e:
        manquants.append(f"hooks.json illisible : {e}")
    oks.append(verif("hooks présents", not manquants, ", ".join(sorted(set(manquants)))))

    code, out, _ = lancer([sys.executable, str(plugin / "hooks/guard-bash.py")],
                          entree=json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push --force"}}),
                          env=env)
    oks.append(verif("guard-bash refuse push --force", '"deny"' in out, f"code {code}"))

    with tempfile.TemporaryDirectory() as t:
        boulot, perso = Path(t, "boulot"), Path(t, "perso")
        for d in (boulot, perso):
            d.mkdir()
            lancer(["git", "init", "-q", str(d)])
        lancer(["git", "-C", str(boulot), "remote", "add", "origin", "git@gitlab.exemple.test:x/y.git"])
        cb, cp = contexte_annonce(plugin, str(boulot), env), contexte_annonce(plugin, str(perso), env)
    oks.append(verif("contexte boulot détecté", cb == "boulot", cb))
    oks.append(verif("contexte perso détecté", cp == "perso", cp))

    restes = [r for r in ANCIENNES if (claude / r).exists()]
    oks.append(verif("anciennes cibles retirées", not restes, ", ".join(restes)))

    if a.session:
        with tempfile.TemporaryDirectory() as t:
            code, out, err = lancer(
                ["claude", "-p", "--model", a.modele, "--max-turns", "2",
                 "Réponds en une seule ligne, sans outil : le mot du contexte annoncé dans tes instructions "
                 "(boulot ou perso), puis le nom exact d'un skill disponible qui commence par agentkit:"],
                cwd=t, env=env, delai=180)
        ok = code == 0 and "agentkit:" in out and re.search(r"\b(boulot|perso)\b", out)
        oks.append(verif("session claude -p", bool(ok), (out or err).strip()[:200]))

    print("fumée : " + ("verte" if all(oks) else f"{oks.count(False)} échec(s)"))
    return 0 if all(oks) else 1


if __name__ == "__main__":
    sys.exit(main())
