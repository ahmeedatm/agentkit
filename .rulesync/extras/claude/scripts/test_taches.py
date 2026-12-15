"""Tests de la commande `taches` : état en tmp, faux `orca` dans PATH."""
import json
import os
import stat

import pytest

import taches as f


@pytest.fixture
def env(tmp_path, monkeypatch):
    for v in [k for k in os.environ if k.startswith(("ORCA_", "T3CODE_"))] + [
            "CLAUDE_CODE_SESSION_ID", "CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"]:
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "s1")
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))  # pas d'orca réel
    (tmp_path / "bin").mkdir()
    return tmp_path


def faux_orca(tmp_path, code=0, stderr=""):
    p = tmp_path / "bin" / "orca"
    log = tmp_path / "orca.log"
    p.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n[ -n "{stderr}" ] && echo "{stderr}" >&2\nexit {code}\n')
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return log


def etat(env):
    return json.loads((env / "state" / "asif" / "taches" / "s1.json").read_text())["taches"]


def test_ajoute_fin_et_tete(env, capsys):
    f.main(["ajoute", "a"])
    f.main(["ajoute", "b"])
    f.main(["ajoute", "urgent", "--tete"])
    assert [t["texte"] for t in etat(env)] == ["urgent", "a", "b"]
    out = capsys.readouterr().out
    assert "1. [en cours] urgent" in out and "[1/3] urgent" in out


def test_fait_avance_en_cours_et_compteur(env, capsys):
    for x in "abc":
        f.main(["ajoute", x])
    f.main(["fait", "1"])
    out = capsys.readouterr().out.strip().splitlines()
    assert "1. [fait] a" in out
    assert "2. [en cours] b" in out
    assert out[-1] == "[2/3] b"


def test_bloque_sort_de_la_file_ouverte(env, capsys):
    f.main(["ajoute", "a"])
    f.main(["ajoute", "b"])
    f.main(["bloque", "1", "2FA requis"])
    out = capsys.readouterr().out
    assert "1. [bloqué] a (raison : 2FA requis)" in out
    assert out.strip().splitlines()[-1] == "[2/2] b"
    assert etat(env)[0]["etat"] == "bloque"


def test_tout_clos_donne_termine(env, capsys):
    f.main(["ajoute", "a"])
    f.main(["fait", "1"])
    assert capsys.readouterr().out.strip().splitlines()[-1] == "[1/1] terminé"


def test_voir_ne_modifie_pas_et_file_vide(env, capsys):
    f.main(["voir"])
    assert capsys.readouterr().out.strip() == "file vide"
    assert not (env / "state").exists()
    f.main(["ajoute", "a"])
    capsys.readouterr()
    f.main(["voir"])
    assert "1. [en cours] a" in capsys.readouterr().out


def test_vide_efface(env, capsys):
    f.main(["ajoute", "a"])
    f.main(["vide"])
    assert etat(env) == []
    assert capsys.readouterr().out.strip().endswith("file vide")


def test_numero_invalide_ne_touche_pas_a_l_etat(env):
    f.main(["ajoute", "a"])
    with pytest.raises(SystemExit):
        f.main(["fait", "5"])
    assert etat(env)[0]["etat"] == "faire"


def test_id_repli_branche_git_puis_defaut(env, monkeypatch, tmp_path):
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    monkeypatch.setattr(f.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 0, "stdout": "feat/x\n"})())
    assert f.identifiant() == "feat_x"
    monkeypatch.setattr(f.subprocess, "run", lambda *a, **k: type("R", (), {"returncode": 1, "stdout": ""})())
    assert f.identifiant() == "defaut"


def test_orca_appele_avec_compteur(env, monkeypatch):
    log = faux_orca(env)
    monkeypatch.setenv("ORCA_CLI_COMMAND", "orca")
    f.main(["ajoute", "a"])
    f.main(["ajoute", "b"])
    lignes = log.read_text().splitlines()
    assert lignes[-1] == "worktree set --worktree active --comment [1/2] a --json"


def test_orca_echec_affiche_stderr_sans_faire_echouer(env, monkeypatch, capsys):
    faux_orca(env, code=3, stderr="boom")
    monkeypatch.setenv("ORCA_CLI_COMMAND", "orca")
    assert f.main(["ajoute", "a"]) == 0
    assert "boom" in capsys.readouterr().err
    assert etat(env)[0]["texte"] == "a"


def test_orca_absent_signale_ou_hors_orca_silencieux(env, monkeypatch, capsys):
    monkeypatch.setenv("ORCA_CLI_COMMAND", "orca")  # variable mais pas de binaire : erreur visible, taches réussit
    assert f.main(["ajoute", "a"]) == 0
    assert "orca" in capsys.readouterr().err
    log = faux_orca(env)
    monkeypatch.delenv("ORCA_CLI_COMMAND")  # binaire mais pas de variable
    f.main(["ajoute", "b"])
    assert not log.exists()


def test_ligne_t3_en_derniere_ligne(env, monkeypatch, capsys):
    monkeypatch.setenv("T3CODE_THREAD_ID", "th1")
    f.main(["ajoute", "a"])
    f.main(["ajoute", "b"])
    assert capsys.readouterr().out.strip().splitlines()[-1] == 'T3: préfixe du titre du fil = "[1/2]"'
    f.main(["vide"])
    assert capsys.readouterr().out.strip().splitlines()[-1] == 'T3: préfixe du titre du fil = ""'


def test_vide_efface_le_commentaire_orca(env, monkeypatch):
    log = faux_orca(env)
    monkeypatch.setenv("ORCA_CLI_COMMAND", "orca")
    f.main(["ajoute", "a"])
    f.main(["vide"])
    assert log.read_text().splitlines()[-1] == "worktree set --worktree active --comment  --json"


def test_fait_sur_tache_bloquee_retire_la_raison(env):
    f.main(["ajoute", "a"])
    f.main(["bloque", "1", "2FA"])
    f.main(["fait", "1"])
    assert etat(env)[0] == {"texte": "a", "etat": "fait"}


def test_hook_stop_lit_la_file_ecrite_par_taches(env):
    """Même id des deux côtés : CLAUDE_CODE_SESSION_ID pour `taches`, session_id du JSON pour le hook."""
    import subprocess, sys
    from pathlib import Path
    f.main(["ajoute", "a"])
    hook = Path(__file__).resolve().parent.parent / "hooks" / "stop-taches.py"
    r = subprocess.run([sys.executable, str(hook)], input=json.dumps({"session_id": "s1"}),
                       capture_output=True, text=True, env={**os.environ, "PATH": "/usr/bin:/bin"})
    assert json.loads(r.stdout)["decision"] == "block"
    f.main(["fait", "1"])
    r = subprocess.run([sys.executable, str(hook)], input=json.dumps({"session_id": "s1"}),
                       capture_output=True, text=True, env={**os.environ, "PATH": "/usr/bin:/bin"})
    assert r.stdout == ""


def test_orca_reconnu_sans_orca_cli_command(env, monkeypatch):
    """Orca 1.4 ne définit plus ORCA_CLI_COMMAND : une autre variable ORCA_* suffit (comme `ide`)."""
    log = faux_orca(env)
    monkeypatch.setenv("ORCA_WORKTREE_ID", "repo::/chemin/wt")
    f.main(["ajoute", "a"])
    assert log.read_text().splitlines()[-1] == "worktree set --worktree active --comment [1/1] a --json"
