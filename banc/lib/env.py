"""Environnement des runs : jeton, variables nettoyées, plugin extrait d'un commit, réglages composés."""
import getpass
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

from lib.tache import BANC

RACINE = BANC.parent
PLUGIN_SOURCE = "home/commun/dot_claude/plugins-local/asif"
SURCOUCHE_SOURCE = "home/{perimetre}/dot_claude/plugins-local/asif"
RETIRER_ENV = ("CLAUDE_CODE_PLUGIN_DIRS", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CONFIG_DIR")
PLUGIN_ID, MARCHE = "asif@asif-local", "asif-local"


def masquer(texte, jeton):
    """Texte sans le jeton (à appliquer à tout ce qui est écrit sur disque)."""
    return texte.replace(jeton, "[jeton]") if jeton else texte


def jeton():
    """Jeton d'inférence : trousseau `asif-banc` (setup-token), sinon jeton de la session courante.
    Jamais affiché ni écrit. Lève RuntimeError sans le jeton dans le message."""
    user = os.environ.get("USER") or getpass.getuser()
    dossier = os.environ.get("CLAUDE_CONFIG_DIR")
    svc = "Claude Code-credentials"
    if dossier:
        svc += "-" + hashlib.sha256(dossier.encode()).hexdigest()[:8]
    for service, extraire in (("asif-banc", lambda s: s.strip()),
                              (svc, lambda s: json.loads(s)["claudeAiOauth"]["accessToken"])):
        r = subprocess.run(["security", "find-generic-password", "-s", service, "-a", user, "-w"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            try:
                valeur = extraire(r.stdout)
            except (ValueError, KeyError):
                continue
            if valeur:
                return valeur
    raise RuntimeError("jeton introuvable dans le trousseau (asif-banc ni session courante)")


def trouver_claude():
    chemin = shutil.which("claude")
    if not chemin:
        raise RuntimeError("claude introuvable dans le PATH")
    return chemin


def version_claude(claude):
    r = subprocess.run([claude, "--version"], capture_output=True, text=True, timeout=60)
    return r.stdout.split()[0] if r.returncode == 0 and r.stdout.split() else None


def env_nettoye(base=None, garder_config=False):
    """Copie de l'environnement sans plugins injectés ni clé d'API. `garder_config` conserve CLAUDE_CONFIG_DIR
    (moteur eval : il a besoin de la session ; le moteur maison pose le sien)."""
    env = dict(os.environ if base is None else base)
    for cle in RETIRER_ENV:
        if cle == "CLAUDE_CONFIG_DIR" and garder_config:
            continue
        env.pop(cle, None)
    env.pop("ASIF_MCP", None)
    return env


def nettoyer(chemin):
    """Supprime un dossier temporaire, y compris les dossiers scellés (mode 000) de plugin eval."""
    chemin = Path(chemin)
    if not chemin.exists() or chemin.is_symlink():
        return
    for racine, dossiers, _ in os.walk(chemin):
        os.chmod(racine, stat.S_IRWXU)
        for d in dossiers:
            p = os.path.join(racine, d)
            if not os.path.islink(p):
                os.chmod(p, stat.S_IRWXU)
    shutil.rmtree(chemin, ignore_errors=True)


def _archive(depot, commit, chemins, dest):
    git = subprocess.Popen(["git", "-C", str(depot), "archive", commit, "--", *chemins],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    tar = subprocess.run(["tar", "-x", "-C", str(dest)], stdin=git.stdout, capture_output=True)
    git.stdout.close()
    err = git.stderr.read().decode()
    if git.wait() != 0 or tar.returncode != 0:
        raise RuntimeError(f"git archive {commit} {' '.join(chemins)} : {err.strip() or tar.stderr.decode().strip()}")


def _renommer(nom):
    """Nom chezmoi -> nom posé : dot_x -> .x, executable_/private_ retirés."""
    executable = False
    while True:
        for prefixe in ("executable_", "private_", "readonly_"):
            if nom.startswith(prefixe):
                executable = executable or prefixe == "executable_"
                nom = nom[len(prefixe):]
                break
        else:
            break
    if nom.startswith("dot_"):
        nom = "." + nom[4:]
    return nom, executable


def _poser(src, dest, machine, chezmoi):
    """Copie l'arbre chezmoi `src` dans `dest` : noms normalisés, gabarits rendus (sautés si illisibles)."""
    for p in sorted(src.iterdir()):
        nom, executable = _renommer(p.name)
        if p.is_dir():
            (dest / nom).mkdir(exist_ok=True)
            _poser(p, dest / nom, machine, chezmoi)
            continue
        if nom.endswith(".tmpl"):
            nom = nom[:-5]
            rendu = _rendre(p, machine, chezmoi)
            if rendu is None:
                continue
            (dest / nom).write_text(rendu)
        else:
            shutil.copy2(p, dest / nom)
        if executable:
            os.chmod(dest / nom, 0o755)


def _rendre(fichier, machine, chezmoi):
    if not chezmoi:
        return None
    r = subprocess.run([chezmoi, "execute-template", "--override-data", json.dumps({"machine": machine})],
                       input=fichier.read_text(), capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def extraire_plugin(commit, dest, depot=RACINE, perimetre="pro", machine=None):
    """Plugin asif tel que chezmoi le poserait, extrait du commit par `git archive` dans `dest` (dossier à créer).
    Socle commun, puis surcouche du périmètre si le commit en a une."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    chezmoi = shutil.which("chezmoi")
    machine = machine or perimetre
    with tempfile.TemporaryDirectory(prefix="x-") as tmp:
        tmp = Path(tmp)
        _archive(depot, commit, [PLUGIN_SOURCE], tmp)
        sur = SURCOUCHE_SOURCE.format(perimetre=perimetre)
        existe = subprocess.run(["git", "-C", str(depot), "cat-file", "-e", f"{commit}:{sur}"],
                                capture_output=True).returncode == 0
        if existe:
            _archive(depot, commit, [sur], tmp)
        for source in (PLUGIN_SOURCE, sur):
            if (tmp / source).is_dir():
                _poser(tmp / source, dest, machine, chezmoi)
    if not (dest / ".claude-plugin" / "plugin.json").is_file():
        raise RuntimeError(f"{commit} : pas de plugin asif (.claude-plugin/plugin.json absent)")
    return dest


def composer_reglages(commit, plugin_dir, dest, depot=RACINE, machine="pro", perimetre="pro"):
    """settings.json de la machine avec le plugin (settings.py --plugin-asif du commit), écrit dans `dest`.
    L'activation du plugin et ses mcpServers sont retirés : `--plugin-dir` charge le plugin, les serveurs
    MCP ne se lancent pas dans un banc."""
    with tempfile.TemporaryDirectory(prefix="r-") as tmp:
        tmp = Path(tmp)
        _archive(depot, commit, ["home/.asif/settings", "home/.asif/settings.py", "home/.asif/plugin-hooks.txt"], tmp)
        faux_home = tmp / "home-compose"
        (faux_home / ".claude" / "plugins-local").mkdir(parents=True)
        os.symlink(Path(plugin_dir).resolve(), faux_home / ".claude" / "plugins-local" / "asif")
        cible = tmp / "settings.json"
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(faux_home)}
        r = subprocess.run([sys.executable, str(tmp / "home/.asif/settings.py"), "apply",
                            "--source", str(tmp / "home/.asif/settings"), "--machine", machine,
                            "--perimetre", perimetre, "--state", str(tmp / "etat"),
                            "--target", str(cible), "--plugin-asif"],
                           capture_output=True, text=True, env=env)
        if r.returncode != 0 or not cible.is_file():
            raise RuntimeError(f"settings.py a échoué : {r.stderr.strip()[:300]}")
        res = json.loads(cible.read_text())
    res.get("enabledPlugins", {}).pop(PLUGIN_ID, None)
    res.get("extraKnownMarketplaces", {}).pop(MARCHE, None)
    res.pop("mcpServers", None)
    Path(dest).write_text(json.dumps(res, indent=1))
    return Path(dest)
