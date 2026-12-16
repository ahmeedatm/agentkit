"""Tests du journal de frictions et de revue-journal.sh (faux `claude` dans PATH)."""
import os
import stat
import subprocess
from pathlib import Path

import pytest

ICI = Path(__file__).parent
JOURNAL_SKILL = ICI / "journal-skill"
REVUE = ICI / "revue-journal.sh"
WRAPPER_BIN = ICI.parent / "bin" / "journal-skill"


@pytest.fixture
def env(tmp_path):
    (tmp_path / "bin").mkdir()
    e = dict(os.environ)
    e["XDG_STATE_HOME"] = str(tmp_path / "state")
    e["HOME"] = str(tmp_path)
    e["PATH"] = f"{tmp_path / 'bin'}:/usr/bin:/bin"
    return e


def faux_claude(tmp_path, code=0, sortie="# Rapport"):
    p = tmp_path / "bin" / "claude"
    p.write_text(f'#!/bin/sh\necho x >> "{tmp_path}/claude.log"\nprintf "%s\\n" "$@" > "{tmp_path}/claude.args"\n'
                 f'[ -n "{sortie}" ] && echo "{sortie}"\nexit {code}\n')
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return tmp_path / "claude.log"


def journal(env):
    return Path(env["XDG_STATE_HOME"]) / "agentkit" / "journal-skills.md"


def note(env, skill, friction):
    return subprocess.run([str(JOURNAL_SKILL), skill, friction], env=env, capture_output=True, text=True)


def revue(env):
    return subprocess.run(["bash", str(REVUE)], env=env, capture_output=True, text=True)


def test_une_ligne_par_friction(env):
    assert note(env, "learn", "relu trois fois\nle même fichier").returncode == 0
    note(env, "deliver", "test lent")
    lignes = journal(env).read_text().splitlines()
    assert len(lignes) == 2
    assert lignes[0].endswith("| learn | relu trois fois le même fichier")
    assert lignes[1].endswith("| deliver | test lent")


def test_wrapper_bin_journal_skill_sur_le_path(env, tmp_path):
    # La règle cite `journal-skill` nu : le wrapper de bin/ doit l'exécuter depuis le PATH.
    env["PATH"] = f"{WRAPPER_BIN.parent}:{env['PATH']}"
    r = subprocess.run(["journal-skill", "learn", "x"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert journal(env).read_text().splitlines()[0].endswith("| learn | x")


def test_arguments_manquants(env):
    r = subprocess.run([str(JOURNAL_SKILL), "learn"], env=env, capture_output=True, text=True)
    assert r.returncode == 64 and not journal(env).exists()


def test_sans_ligne_nouvelle_claude_non_appele(env, tmp_path):
    log = faux_claude(tmp_path)
    assert revue(env).returncode == 0  # pas de journal
    note(env, "learn", "a")
    assert revue(env).returncode == 0
    assert log.read_text().count("x") == 1
    assert revue(env).returncode == 0  # déjà relu
    assert log.read_text().count("x") == 1


def test_appele_une_fois_puis_marque_relu_et_rapport_ecrit(env, tmp_path):
    log = faux_claude(tmp_path)
    note(env, "learn", "a")
    note(env, "learn", "b")
    r = revue(env)
    assert r.returncode == 0, r.stderr
    assert log.read_text().count("x") == 1
    rapports = list((Path(env["XDG_STATE_HOME"]) / "agentkit" / "revues").glob("*.md"))
    assert len(rapports) == 1 and "# Rapport" in rapports[0].read_text()
    note(env, "learn", "c")  # ligne nouvelle -> nouvelle revue
    revue(env)
    assert log.read_text().count("x") == 2


def test_echec_de_claude_journal_non_marque(env, tmp_path):
    log = faux_claude(tmp_path, code=3)
    note(env, "learn", "a")
    r = revue(env)
    assert r.returncode == 1 and "échoué" in r.stderr
    assert not (Path(env["XDG_STATE_HOME"]) / "agentkit" / "journal-skills.relu").exists()
    faux_claude(tmp_path, code=0)  # claude revient : la même ligne est relue
    assert revue(env).returncode == 0
    assert log.read_text().count("x") == 2


def test_consigne_lecture_seule_sur_les_lignes_nouvelles(env, tmp_path):
    faux_claude(tmp_path)
    note(env, "learn", "a")
    revue(env)
    note(env, "learn", "b")
    revue(env)
    args = (tmp_path / "claude.args").read_text()
    assert "portée JOURNAL" in args and "lignes 2 à 2" in args and "ne modifie aucune règle" in args
    assert "--add-dir" in args and "Read" in args and "Edit" not in args and "Write" not in args


def test_sortie_vide_de_claude_journal_non_marque(env, tmp_path):
    faux_claude(tmp_path, sortie="")
    note(env, "learn", "a")
    r = revue(env)
    assert r.returncode == 1 and "rien rendu" in r.stderr
    assert not (Path(env["XDG_STATE_HOME"]) / "agentkit" / "journal-skills.relu").exists()
