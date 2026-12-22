"""Tests of the SessionStart hook that enables the native task list."""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).with_name("enable-native-tasks.py")


def run_cmd(tmp_path):
    r = subprocess.run([sys.executable, str(HOOK)], input="{}", capture_output=True, text=True,
                       env={"CLAUDE_CONFIG_DIR": str(tmp_path), "PATH": ""})
    assert r.returncode == 0 and r.stdout == ""


def test_adds_variable_without_touching_the_rest(tmp_path):
    (tmp_path / "settings.json").write_text(json.dumps({"model": "x", "env": {"A": "1"}}), encoding="utf-8")
    run_cmd(tmp_path)
    d = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert d == {"model": "x", "env": {"A": "1", "CLAUDE_CODE_ENABLE_TODO_TOOLS": "1"}}


def test_already_there_file_untouched(tmp_path):
    raw = '{"env": {"CLAUDE_CODE_ENABLE_TODO_TOOLS": "1"}}'
    (tmp_path / "settings.json").write_text(raw, encoding="utf-8")
    run_cmd(tmp_path)
    assert (tmp_path / "settings.json").read_text(encoding="utf-8") == raw


def test_broken_json_leaves_file(tmp_path):
    (tmp_path / "settings.json").write_text("{broken", encoding="utf-8")
    run_cmd(tmp_path)
    assert (tmp_path / "settings.json").read_text(encoding="utf-8") == "{broken"


def test_variable_set_to_zero_is_respected(tmp_path):
    raw = '{"env": {"CLAUDE_CODE_ENABLE_TODO_TOOLS": "0"}}'
    (tmp_path / "settings.json").write_text(raw, encoding="utf-8")
    run_cmd(tmp_path)
    assert (tmp_path / "settings.json").read_text(encoding="utf-8") == raw


def test_symlink_followed_and_permissions_kept(tmp_path):
    source_file = tmp_path / "source.json"
    source_file.write_text("{}", encoding="utf-8")
    source_file.chmod(0o600)
    (tmp_path / "settings.json").symlink_to(source_file)
    run_cmd(tmp_path)
    assert (tmp_path / "settings.json").is_symlink()
    assert json.loads(source_file.read_text(encoding="utf-8"))["env"]["CLAUDE_CODE_ENABLE_TODO_TOOLS"] == "1"
    assert source_file.stat().st_mode & 0o777 == 0o600
