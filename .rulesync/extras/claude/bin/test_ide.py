"""Tests de bin/ide : CLI factices (ORCA_CLI_COMMAND), dépôt git et HOME temporaires."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

BIN = Path(__file__).resolve().parent
IDE = BIN / "ide"
HOOKS = BIN.parent / "hooks"

IDE_VARS = ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM")


def charger(chemin, nom):
    loader = importlib.machinery.SourceFileLoader(nom, str(chemin))
    spec = importlib.util.spec_from_loader(nom, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def faux_cli(tmp_path, nom, code=0):
    """CLI factice : écrit son argv (un argument par ligne, séparés par \\0 entre appels) dans <nom>.log."""
    log = tmp_path / (nom + ".log")
    script = tmp_path / nom
    script.write_text(
        "#!/usr/bin/env python3\nimport sys\n"
        "open(%r, 'a').write(repr(sys.argv[1:]) + '\\n')\n"
        "print('sortie-%s')\nsys.exit(%d)\n" % (str(log), nom, code))
    script.chmod(0o755)
    return script, log


def appels(log):
    return [eval(ligne) for ligne in log.read_text().splitlines()] if log.exists() else []


@pytest.fixture
def home(tmp_path):
    h = tmp_path / "home"
    h.mkdir()
    return h


@pytest.fixture
def depot(tmp_path):
    d = tmp_path / "mon-depot"
    d.mkdir()
    g = lambda *a: subprocess.run(["git", "-C", str(d)] + list(a), check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "init")
    return d


def ide(args, home, env_extra=None, stdin=None, cwd=None):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("ORCA_") and k not in IDE_VARS}
    env["HOME"] = str(home)
    env.update(env_extra or {})
    return subprocess.run([sys.executable, str(IDE)] + args, capture_output=True, text=True,
                          env=env, input=stdin, cwd=cwd)


# --- canal ---

@pytest.mark.parametrize("env,attendu", [
    ({}, "terminal"),
    ({"ORCA_TERMINAL_HANDLE": "x"}, "orca"),
    ({"TERM_PROGRAM": "Orca"}, "orca"),
    ({"ORCA_CLI_COMMAND": ""}, "terminal"),
])
def test_canal(home, env, attendu):
    r = ide(["canal"], home, env)
    assert (r.returncode, r.stdout.strip()) == (0, attendu)


def test_canal_verbeux_donne_le_motif(home):
    r = ide(["canal", "-v"], home, {"ORCA_TERMINAL_HANDLE": "x"})
    assert r.stdout.strip() == "orca (ORCA_TERMINAL_HANDLE)"


def test_parite_de_detection_avec_contexte():
    ide_mod = charger(IDE, "ide_mod")
    ctx = charger(HOOKS / "contexte.py", "contexte_mod")
    envs = [{}, {"ORCA_X": "1"}, {"ORCA_X": ""}, {"TERM_PROGRAM": "Orca"}, {"TERM_PROGRAM": "iTerm"},
            {"CLAUDE_CODE_ENTRYPOINT": "cli"}]
    for env in envs:
        assert ide_mod.detecter_canal(env) == ctx.detecter_canal(env), env


# --- usage ---

@pytest.mark.parametrize("args", [[], ["inconnu"], ["session"], ["ouvrir"], ["etat"], ["ranger"],
                                  ["etat", "x", "--statut", "nimporte"]])
def test_usage_code_2(home, args):
    assert ide(args, home).returncode == 2


def test_session_sans_brief_code_2(home, depot):
    r = ide(["session", "--nom", "a", "--repo", str(depot), "--canal", "terminal"], home)
    assert r.returncode == 2 and "brief" in r.stderr


# --- ouvrir ---

def test_ouvrir_orca(tmp_path, home):
    cli, log = faux_cli(tmp_path, "orca")
    r = ide(["ouvrir", "http://localhost:3000/a b"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0
    assert appels(log) == [["tab", "create", "--url", "http://localhost:3000/a b", "--worktree", "active"]]


def test_ouvrir_terminal_dry_run(home):
    r = ide(["ouvrir", "http://x", "--dry-run"], home)
    assert r.returncode == 0 and r.stdout.split() in (["open", "http://x"], ["xdg-open", "http://x"])


# --- etat ---

def test_etat_orca_avec_statut(tmp_path, home):
    cli, log = faux_cli(tmp_path, "orca")
    r = ide(["etat", "tests verts", "--statut", "in-review"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0
    assert appels(log) == [["worktree", "set", "--worktree", "active", "--comment", "tests verts",
                            "--workspace-status", "in-review", "--json"]]


def test_etat_sans_carte_est_un_no_op(home):
    r = ide(["etat", "en cours"], home)
    assert r.returncode == 0 and "pas de carte sous terminal" in r.stdout and "(en cours)" in r.stdout


# --- ranger ---

def test_ranger_delegue_au_script(tmp_path, home):
    r = ide(["ranger", str(tmp_path / "wt"), "--dry-run"], home)
    attendu = str(BIN.parent / "scripts" / "ranger-worktree.sh")
    assert r.returncode == 0 and r.stdout.split() == [attendu, str(tmp_path / "wt")]


def test_ranger_delegue_au_script(tmp_path, home):
    r = ide(["ranger", str(tmp_path / "wt"), "--dry-run"], home)
    attendu = str(BIN.parent / "scripts" / "ranger-worktree.sh")
    assert r.returncode == 0 and r.stdout.split() == [attendu, str(tmp_path / "wt")]


def test_ranger_code_du_script_propage(tmp_path, home):
    # le script refuse un dossier qui n'est pas un worktree : son code remonte tel quel
    d = tmp_path / "pas-git"
    d.mkdir()
    r = ide(["ranger", str(d)], home)
    assert r.returncode != 0 and r.returncode != 3


# --- session ---

BRIEF = 'Fais "ça" avec $HOME et `date`; \'quote\' \\n fin'


def worktree_attendu(home, depot, nom):
    return home / "orca" / "workspaces" / depot.name / nom


def branche_de(chemin):
    return subprocess.run(["git", "-C", str(chemin), "symbolic-ref", "--short", "HEAD"], capture_output=True,
                          text=True).stdout.strip()


def test_session_orca(tmp_path, home, depot):
    cli, log = faux_cli(tmp_path, "orca")
    r = ide(["session", "--nom", "Ajouter Ça vite", "--repo", str(depot), "--agent", "codex", "--modele", "m1",
             "--effort", "high", "--commentaire", "go", BRIEF], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0, r.stderr
    chemin = worktree_attendu(home, depot, "ajouter-ca-vite")
    assert chemin.is_dir() and branche_de(chemin) == "ajouter-ca-vite"
    infos = json.loads(r.stdout.splitlines()[0])
    assert infos == {"canal": "orca", "chemin": str(chemin), "branche": "ajouter-ca-vite"}
    assert "sortie-orca" in r.stdout
    lancement, carte = appels(log)
    assert lancement == ["agent", "launch", "--worktree", "path:" + str(chemin), "--agent", "codex", "--model", "m1",
                         "--effort", "high", "--prompt", BRIEF, "--json"]
    assert carte == ["worktree", "set", "--worktree", "path:" + str(chemin), "--comment", "go", "--json"]


def test_session_orca_agent_par_defaut_et_carte_inconnue_sans_echec(tmp_path, home, depot):
    # carte : la CLI échoue (hôte qui ne connaît pas le worktree), la session reste en succès
    cli = tmp_path / "orca"
    log = tmp_path / "orca.log"
    cli.write_text("#!/usr/bin/env python3\nimport sys\nopen(%r,'a').write(repr(sys.argv[1:])+'\\n')\n"
                   "sys.exit(1 if sys.argv[1] == 'worktree' else 0)\n" % str(log))
    cli.chmod(0o755)
    r = ide(["session", "--nom", "x", "--repo", str(depot), "--commentaire", "c", "b"], home,
            {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 0
    assert appels(log)[0][4:6] == ["--agent", "claude"]


def test_session_orca_echec_cli_propage_le_code(tmp_path, home, depot):
    cli, log = faux_cli(tmp_path, "orca", code=7)
    r = ide(["session", "--nom", "x", "--repo", str(depot), "--commentaire", "c", "b"], home,
            {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 7 and len(appels(log)) == 1


def test_session_terminal_cree_le_worktree_et_sort_3(home, depot):
    r = ide(["session", "--nom", "t", "--repo", str(depot), "b"], home)
    chemin = worktree_attendu(home, depot, "t")
    assert r.returncode == 3 and chemin.is_dir() and str(chemin) in r.stderr
    assert json.loads(r.stdout)["canal"] == "terminal"


def test_session_brief_stdin_et_fichier(tmp_path, home, depot):
    cli, log = faux_cli(tmp_path, "orca")
    env = {"ORCA_CLI_COMMAND": str(cli)}
    ide(["session", "--nom", "a", "--repo", str(depot), "-"], home, env, stdin=BRIEF)
    fichier = tmp_path / "brief.txt"
    fichier.write_text(BRIEF)
    ide(["session", "--nom", "b", "--repo", str(depot), "--brief-fichier", str(fichier)], home, env)
    assert [c[c.index("--prompt") + 1] for c in appels(log)] == [BRIEF, BRIEF]


def test_session_refuse_si_dossier_existant(tmp_path, home, depot):
    cli, log = faux_cli(tmp_path, "orca")
    existant = worktree_attendu(home, depot, "deja")
    existant.mkdir(parents=True)
    r = ide(["session", "--nom", "deja", "--repo", str(depot), "b"], home, {"ORCA_CLI_COMMAND": str(cli)})
    assert r.returncode == 2 and "existe déjà" in r.stderr and not appels(log)
    assert not (existant / ".git").exists()


def test_session_nom_normalise_et_borne(home, depot):
    r = ide(["session", "--nom", "É" * 10 + "-" + "a" * 60, "--repo", str(depot), "b"], home)
    dossiers = [p.name for p in (home / "orca" / "workspaces" / depot.name).iterdir()]
    assert len(dossiers) == 1 and len(dossiers[0]) <= 40 and dossiers[0].startswith("eeeeeeeeee-a")


def test_session_depuis_le_cwd_et_base_explicite(home, depot):
    subprocess.run(["git", "-C", str(depot), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                    "--allow-empty", "-m", "deux"], check=True)
    r = ide(["session", "--nom", "c", "--base", "HEAD~1", "b"], home, cwd=depot)
    chemin = worktree_attendu(home, depot, "c")
    premier = subprocess.run(["git", "-C", str(depot), "rev-parse", "HEAD~1"], capture_output=True,
                             text=True).stdout
    tete = subprocess.run(["git", "-C", str(chemin), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    assert r.returncode == 3 and tete == premier


def test_session_hors_depot_code_2(tmp_path, home):
    d = tmp_path / "vide"
    d.mkdir()
    assert ide(["session", "--nom", "a", "b"], home, cwd=d).returncode == 2


def test_session_dry_run_ne_cree_rien(tmp_path, home, depot):
    r = ide(["session", "--nom", "sec", "--repo", str(depot), "--dry-run", "--canal", "orca", BRIEF], home)
    chemin = worktree_attendu(home, depot, "sec")
    assert r.returncode == 0 and not chemin.exists()
    lignes = r.stdout.splitlines()
    assert any(l.startswith("git -C") and "worktree add" in l and str(chemin) in l for l in lignes)
    assert any("agent launch" in l for l in lignes)
