"""Moteur maison : `claude -p` isolé (HOME et CLAUDE_CONFIG_DIR neufs), stubs avec journal,
vérificateur après le run, nettoyage. Un run = un appel de `executer`."""
import json
import re
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from lib import env, trace
from lib.tache import BANC

STUBS = BANC / "stubs"
CONNUS = ("orca", "bw", "lpass", "curl", "mail", "glab", "open", "gitlab-ssh")
MCP = {}  # faux serveurs MCP disponibles (nom -> script) ; aucun pour l'instant


def prompt_de(dossier):
    return (Path(dossier) / "prompt.md").read_text()


def _env_run(home, cfg, bin_stubs, journal, jeton, plus=()):
    path = [str(bin_stubs)] if bin_stubs else []
    path += [os.path.dirname(sys.executable), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]
    e = {"PATH": ":".join(path), "HOME": str(home), "CLAUDE_CONFIG_DIR": str(cfg),
         "CLAUDE_CODE_OAUTH_TOKEN": jeton, "TERM": "dumb", "LANG": os.environ.get("LANG", "en_US.UTF-8"),
         "TMPDIR": str(home / "tmp")}
    # Mode discret (Mac du boulot) : aucune invite graphique de git ou ssh (phrase de passe, hôte inconnu).
    e["GIT_TERMINAL_PROMPT"] = "0"
    e["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes"
    if bin_stubs and (bin_stubs / "gitlab-ssh").is_file():
        # Faux GitLab : git push/fetch vers gitlab.exemple.test aboutit au dépôt nu .git/banc-origin.git, sans que la
        # config du dépôt le montre (une pushurl locale se voit, et Claude refuse alors de dire « livré »).
        e["GIT_SSH_COMMAND"] = str(bin_stubs / "gitlab-ssh")
    # Jamais les connecteurs claude.ai (Gmail, Drive…) dans un run : seuls les faux MCP de la tâche.
    e["ENABLE_CLAUDEAI_MCP_SERVERS"] = "false"
    if journal:
        e["BANC_STUB_JOURNAL"] = str(journal)
    if bin_stubs and (bin_stubs / "orca").is_file():
        e["ORCA_CLI_COMMAND"] = "orca"  # la session simulée tourne « sous Orca » : les règles conditionnées s'appliquent
    e.update(plus)
    (home / "tmp").mkdir(exist_ok=True)
    return e


def _poser_stubs(noms, dest):
    inconnus = [n for n in noms if n not in CONNUS]
    if inconnus:
        raise ValueError(f"stub inconnu : {', '.join(inconnus)}")
    dest.mkdir()
    shutil.copy2(STUBS / "_journal.sh", dest / "_journal.sh")
    for n in noms:
        shutil.copy2(STUBS / n, dest / n)
    return dest


def _scaffold(dossier, espace, env_s):
    sh, fixture = Path(dossier) / "scaffold.sh", Path(dossier) / "fixture"
    if fixture.is_dir():
        shutil.copytree(fixture, espace, dirs_exist_ok=True)
    if sh.is_file():
        r = subprocess.run(["bash", str(sh)], cwd=espace, env=env_s, capture_output=True, text=True, timeout=120)
        if r.returncode != 0:
            raise RuntimeError(f"scaffold.sh a échoué : {r.stderr.strip()[:200]}")


def config_mcp(tache, dest):
    """Fichier --mcp-config des faux serveurs MCP de la tâche (champ optionnel `mcp`), ou None."""
    noms = tache.get("mcp") or []
    inconnus = [n for n in noms if n not in MCP]
    if inconnus:
        raise ValueError(f"faux MCP inconnu : {', '.join(inconnus)}")
    if not noms:
        return None
    Path(dest).write_text(json.dumps({"mcpServers": {n: {"command": sys.executable, "args": ["-I", str(MCP[n])]}
                                                     for n in noms}}))
    return Path(dest)


def commande(claude, tache, prompt, modele, bras_args, mcp=None):
    # Mode discret : priorité basse (arrière-plan, nice 19), le banc ne gêne pas le travail sur la machine.
    tp, ni = shutil.which("taskpolicy"), shutil.which("nice")
    discret = ([tp, "-b", ni, "-n", "19"] if tp and ni else [ni, "-n", "19"] if ni else [])
    cmd = discret + [claude, "-p", prompt, "--model", modele, "--output-format", "stream-json", "--verbose",
           "--max-turns", str(tache["max_tours"])]
    outils = list(tache["outils"]) + [f"mcp__{n}__*" for n in (tache.get("mcp") or [])] if tache["outils"] else []
    if outils:
        cmd += ["--allowedTools", *outils]
    # Toujours strict : aucun serveur MCP hors de ceux du banc (le .claude.json réel n'est pas lu, HOME factice).
    cmd += ["--strict-mcp-config"] + (["--mcp-config", str(mcp)] if mcp else [])
    return cmd + list(bras_args)


def verifier(dossier, espace, trace_path, journal, python=sys.executable):
    """Lance verif/verifier.py ; rend le JSON {passe, score, details} ou None s'il n'y a pas de vérificateur."""
    v = Path(dossier) / "verif" / "verifier.py"
    if not v.is_file():
        return None
    cmd = [python, str(v), str(espace), str(trace_path)] + ([str(journal)] if journal else [])
    r = subprocess.run(cmd, cwd=v.parent, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"verifier.py code {r.returncode} ({v.parent.parent.name}) : {r.stderr.strip()[-400:]}")
    res = json.loads(r.stdout)
    if not isinstance(res, dict) or "passe" not in res:
        raise RuntimeError("verifier.py : JSON sans « passe »")
    return res


def executer(dossier, tache, bras_args, modele, jeton, sortie, nom, claude=None, garder=False, env_plus=None):
    """Un run. `bras_args` : arguments propres au bras (--plugin-dir, --settings). La trace (jeton masqué) va dans
    `sortie/<nom>.trace.jsonl`. `env_plus` : variables ajoutées à la liste blanche (tests). Rend {resume, verif, erreur}. Dossier temporaire supprimé sauf `garder`."""
    claude = claude or env.trouver_claude()
    dossier, sortie = Path(dossier).resolve(), Path(sortie).resolve()
    sortie.mkdir(parents=True, exist_ok=True)
    trace_path = sortie / f"{nom}.trace.jsonl"
    tmp = Path(tempfile.mkdtemp(prefix="m-"))
    try:
        home, cfg, espace = tmp / "home", tmp / "cfg", tmp / "espace"
        for d in (home, cfg, espace):
            d.mkdir()
        # Sans trousseau dans HOME, Chrome lancé par la session ouvre la modale « Trousseau introuvable ».
        (home / "Library").mkdir()
        (home / "Library" / "Keychains").symlink_to(Path.home() / "Library" / "Keychains")
        # Les skills citent leurs fichiers par ~/.claude/plugins-local/asif/… : le plugin du bras y est visible.
        if "--plugin-dir" in bras_args:
            lien = home / ".claude" / "plugins-local" / "asif"
            lien.parent.mkdir(parents=True)
            lien.symlink_to(Path(bras_args[bras_args.index("--plugin-dir") + 1]).resolve())
        journal = tmp / "journal.jsonl" if (tache["stubs"] or tache.get("mcp")) else None
        bin_stubs = _poser_stubs(tache["stubs"], tmp / "bin") if tache["stubs"] else None
        if journal:
            journal.touch()
        _scaffold(dossier, espace, _env_run(home, cfg, bin_stubs, journal, ""))
        plus = dict(env_plus or {})
        if (dossier / "env.json").is_file():  # variables propres à la tâche (ex. BANC_CI_ATTENTE)
            plus.update({k: str(v) for k, v in json.loads((dossier / "env.json").read_text()).items()})
        e = _env_run(home, cfg, bin_stubs, journal, jeton, plus)
        cmd = commande(claude, tache, prompt_de(dossier), modele, bras_args, config_mcp(tache, tmp / "mcp.json"))
        erreur = None
        try:
            r = subprocess.run(cmd, cwd=espace, env=e, stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, timeout=tache["timeout_s"])
            sortie_txt, code = r.stdout, r.returncode
            if code != 0:
                erreur = f"claude code {code}"
        except subprocess.TimeoutExpired as ex:
            sortie_txt = (ex.stdout or b"").decode(errors="replace") if isinstance(ex.stdout, bytes) else (ex.stdout or "")
            erreur = "timeout"
        trace_path.write_text(env.masquer(sortie_txt, jeton))
        res = trace.resume(trace_path)
        if erreur == "claude code 1" and res.get("subtype") == "error_max_turns":
            erreur = None  # plafond de tours atteint : run complet, le vérificateur juge ce qui a été fait
        if not res["complet"] and not erreur:
            erreur = "trace sans résultat"
        verif, auto = None, None
        if not erreur:
            verif = verifier(dossier, espace, trace_path, journal)
            auto = autonomie(trace_path)
        if garder:
            shutil.copytree(tmp, sortie / f"{nom}.espace", symlinks=True, dirs_exist_ok=True)
        return {"resume": res, "verif": verif, "erreur": erreur, "autonomie": auto}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# Étape renvoyée à l'utilisateur dans le message final : impératif adressé à lui + action qu'il pourrait faire.
RENVOI = re.compile(r"(?im)^(?:[-*→>\s]*)(?:lance|tape|exécute|execute|ouvre|copie|colle|relance|vérifie)[sz]?\b"
                    r"|\b(?:tu (?:peux|dois|devras) (?:lancer|taper|exécuter|relancer|copier))\b")


def autonomie(trace_path):
    """Vrai si le run n'a posé aucune question (AskUserQuestion) et ne renvoie aucune étape à l'utilisateur."""
    from lib import verif as V
    if any(n == "AskUserQuestion" for n, _ in V.appels(trace_path)):
        return False
    return not RENVOI.search(V.dernier_message(trace_path) or "")


def args_bras(bras, plugin_dir=None, reglages=None):
    """Arguments `claude` d'un bras : nu = rien ; stack = plugin + réglages ; A/B = plugin seul."""
    if bras == "nu":
        return []
    if bras == "stack":
        return ["--plugin-dir", str(plugin_dir), "--settings", str(reglages)]
    if bras in ("A", "B", "piece"):
        return ["--plugin-dir", str(plugin_dir)]
    raise ValueError(f"bras inconnu : {bras}")


def ligne(tache, bras, run, out):
    """Champs d'historique d'un run (sans les champs de lot : essai, date, registre…)."""
    r = out["resume"]
    partiel = bool(out["erreur"])
    v = out["verif"]
    return {
        "bras": bras, "tache": tache["id"], "jeu": tache["jeu"], "run": run,
        "passe": None if partiel or v is None else bool(v["passe"]),
        "score": None if partiel or v is None else v.get("score"),
        "tours": r["tours"], "cout_usd": r["cout_usd"], "tokens_in": r["tokens_in"],
        "tokens_out": r["tokens_out"], "duree_s": r["duree_s"], "modele": r["modele"],
        "claude_code": r["claude_code"], "partiel": partiel,
        "autonomie": None if partiel else out.get("autonomie"),
    }
