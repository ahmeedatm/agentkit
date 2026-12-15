"""Tests du hook SessionStart qui active la liste de tâches native."""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).with_name("activer-taches-natives.py")


def lancer(tmp_path):
    r = subprocess.run([sys.executable, str(HOOK)], input="{}", capture_output=True, text=True,
                       env={"CLAUDE_CONFIG_DIR": str(tmp_path), "PATH": ""})
    assert r.returncode == 0 and r.stdout == ""


def test_ajoute_la_variable_sans_toucher_au_reste(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"model": "x", "env": {"A": "1"}}), encoding="utf-8")
    lancer(tmp_path)
    d = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert d == {"model": "x", "env": {"A": "1", "CLAUDE_CODE_ENABLE_TODO_TOOLS": "1"}}


def test_deja_la_fichier_intact(tmp_path):
    brut = '{"env": {"CLAUDE_CODE_ENABLE_TODO_TOOLS": "1"}}'
    (tmp_path / "settings.json").write_text(brut, encoding="utf-8")
    lancer(tmp_path)
    assert (tmp_path / "settings.json").read_text(encoding="utf-8") == brut


def test_json_casse_laisse_le_fichier(tmp_path):
    (tmp_path / "settings.json").write_text("{casse", encoding="utf-8")
    lancer(tmp_path)
    assert (tmp_path / "settings.json").read_text(encoding="utf-8") == "{casse"


def test_variable_a_zero_respectee(tmp_path):
    brut = '{"env": {"CLAUDE_CODE_ENABLE_TODO_TOOLS": "0"}}'
    (tmp_path / "settings.json").write_text(brut, encoding="utf-8")
    lancer(tmp_path)
    assert (tmp_path / "settings.json").read_text(encoding="utf-8") == brut


def test_lien_symbolique_suivi_et_droits_gardes(tmp_path):
    vrai = tmp_path / "source.json"
    vrai.write_text("{}", encoding="utf-8")
    vrai.chmod(0o600)
    (tmp_path / "settings.json").symlink_to(vrai)
    lancer(tmp_path)
    assert (tmp_path / "settings.json").is_symlink()
    assert json.loads(vrai.read_text(encoding="utf-8"))["env"]["CLAUDE_CODE_ENABLE_TODO_TOOLS"] == "1"
    assert vrai.stat().st_mode & 0o777 == 0o600
