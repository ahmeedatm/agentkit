"""Moteur eval : génère `evals/<id>/` dans une copie du plugin, appelle `claude plugin eval --json`,
relit le JSON et les traces gardées, supprime les dossiers temporaires de plugin eval."""
import json
import shutil
import subprocess
from pathlib import Path

from lib import env, trace
from moteurs.maison import prompt_de

GATED = ("Bash", "Write", "Edit", "WebFetch")


def _yaml_liste(xs):
    return "[" + ", ".join(json.dumps(x, ensure_ascii=False) for x in xs) + "]"


def generer(dossier, tache, evals):
    """Écrit `<evals>/<id>/{prompt.md, case.yaml, graders/, scaffold.sh, fixture/}` depuis la tâche."""
    cas = Path(evals) / tache["id"]
    cas.mkdir(parents=True)
    permis = [o for o in tache["outils"]]
    front = ["---", f"max_turns: {tache['max_tours']}", f"timeout_seconds: {tache['timeout_s']}"]
    if permis:
        front.append(f"allowed_tools: {_yaml_liste(permis)}")
    (cas / "prompt.md").write_text("\n".join(front) + "\n---\n" + prompt_de(dossier))
    yaml = ['schema_version: "1.1"', f"name: {tache['id']}"]
    dossier = Path(dossier)
    fixture, sh = dossier / "fixture", dossier / "scaffold.sh"
    if fixture.is_dir() and not sh.is_file():
        shutil.copytree(fixture, cas / "fixture")
        (cas / "scaffold.sh").write_text('#!/bin/bash\nset -e\ncp -R "$(dirname "$0")/fixture/." .\n')
        yaml += ["context:", "  scaffold_script: scaffold.sh"]
    elif sh.is_file():
        shutil.copy2(sh, cas / "scaffold.sh")
        if fixture.is_dir():
            shutil.copytree(fixture, cas / "fixture")
        yaml += ["context:", "  scaffold_script: scaffold.sh"]
    (cas / "case.yaml").write_text("\n".join(yaml) + "\n")
    graders = dossier / "verif" / "graders"
    if not graders.is_dir() or not list(graders.glob("*.md")):
        raise ValueError(f"{tache['id']} : moteur eval sans verif/graders/*.md")
    shutil.copytree(graders, cas / "graders")
    return cas


def plugin_vide(dest):
    """Plugin sans composant : cible du bras nu quand il tourne seul (--ablation none)."""
    (Path(dest) / ".claude-plugin").mkdir(parents=True)
    (Path(dest) / ".claude-plugin" / "plugin.json").write_text(
        json.dumps({"name": "vide", "description": "plugin vide du bras nu", "version": "0.0.0"}))
    return Path(dest)


def commande(claude, cible, modele, runs, sortie_json, sortie_dir, outils, concurrence, ablation):
    cmd = [claude, "plugin", "eval", str(cible), "--runs", str(runs), "--model", modele, "--scaffold",
           "--ablation", ablation, "--keep-temp", "--no-publish", "--trust-plugin", "-j", str(concurrence),
           "--json", str(sortie_json), "--output-dir", str(sortie_dir)]
    gated = sorted({o for o in outils if o in GATED})
    if gated:
        cmd += ["--allow-tools", *gated]
    return cmd


def _dossier_garde(trace_path):
    """/private/tmp/e-XXXX/out/trace.jsonl -> /private/tmp/e-XXXX (sinon None : on ne supprime rien d'inconnu)."""
    p = Path(trace_path)
    d = p.parent.parent
    return d if p.name == "trace.jsonl" and p.parent.name == "out" and d.name.startswith("e-") else None


def lire(resultat, bras_de_arm):
    """Lignes brutes {tache, bras, run, ...} depuis le JSON de plugin eval. `bras_de_arm` : {'with': 'stack', ...}.
    Les traces sont lues (tokens, modèle) puis les dossiers gardés supprimés."""
    lignes = []
    for cas in resultat.get("cases", []):
        for arm, bras in bras_de_arm.items():
            for i, run in enumerate(cas.get("arms", {}).get(arm) or [], 1):
                tp = run.get("tracePath")
                res = trace.resume(tp) if tp and Path(tp).is_file() else {}
                erreur = run.get("error") or run.get("skippedPaidGraders")
                lignes.append({
                    "tache": cas["name"], "bras": bras, "run": i,
                    "passe": None if erreur else bool(run.get("passed")),
                    "score": None if erreur else run.get("score"),
                    "tours": run.get("turns"), "cout_usd": run.get("costUsd"),
                    "tokens_in": res.get("tokens_in"), "tokens_out": res.get("tokens_out"),
                    "duree_s": run.get("durationSeconds"),
                    "modele": res.get("modele") or resultat.get("suite", {}).get("modelOverride"),
                    "claude_code": resultat.get("claudeVersion"), "partiel": bool(erreur),
                })
                d = _dossier_garde(tp) if tp else None
                if d:
                    env.nettoyer(d)
    return lignes


def executer(taches, plugin_dir, bras, modele, runs, tmp, claude=None, concurrence=1):
    """Lance les `bras` ({'nu','stack'} ensemble en with-without ; un seul bras en ablation none) pour la
    liste `taches` [(dossier, tache)] sur le plugin `plugin_dir`. Rend les lignes brutes."""
    claude = claude or env.trouver_claude()
    bras = list(bras)
    if len(bras) == 2 and set(bras) == {"nu", "stack"}:
        ablation, bras_de_arm, cible_dir = "with-without", {"with": "stack", "without": "nu"}, plugin_dir
    elif bras in (["stack"], ["A"], ["B"]):
        ablation, bras_de_arm, cible_dir = "none", {"with": bras[0]}, plugin_dir
    elif bras == ["nu"]:
        ablation, bras_de_arm, cible_dir = "none", {"with": "nu"}, None
    else:
        raise ValueError(f"combinaison de bras non gérée par le moteur eval : {bras}")
    tmp = Path(tmp)
    cible = tmp / "cible"
    if cible_dir is None:
        plugin_vide(cible)
    else:
        shutil.copytree(cible_dir, cible, symlinks=True)
    if (cible / "evals").exists():
        raise ValueError("le plugin a déjà un dossier evals/")
    (cible / "evals").mkdir()
    for dossier, tache in taches:
        generer(dossier, tache, cible / "evals")
    outils = [o for _, t in taches for o in t["outils"]]
    sortie_json = tmp / "resultat.json"
    cmd = commande(claude, cible, modele, runs, sortie_json, tmp / "resultats", outils, concurrence, ablation)
    r = subprocess.run(cmd, env=env.env_nettoye(garder_config=True), capture_output=True, text=True,
                       stdin=subprocess.DEVNULL)
    if not sortie_json.is_file():
        raise RuntimeError(f"plugin eval n'a rien produit (code {r.returncode}) : {r.stderr.strip()[-300:]}")
    lignes = lire(json.loads(sortie_json.read_text()), bras_de_arm)
    # un cas que plugin eval n'a pas pu charger disparaît du JSON : on l'écrit en ligne partielle, jamais en silence
    vus = {l["tache"] for l in lignes}
    for _, t in taches:
        if t["id"] not in vus:
            lignes += [{"tache": t["id"], "bras": b, "run": i, "passe": None, "score": None, "tours": None,
                        "cout_usd": None, "tokens_in": None, "tokens_out": None, "duree_s": None, "modele": None,
                        "claude_code": None, "partiel": True} for b in bras_de_arm.values() for i in range(1, runs + 1)]
    return lignes
