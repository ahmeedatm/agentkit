"""pi target: settings installed without overwriting anything, package shipped by claude/ only."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def installer():
    spec = importlib.util.spec_from_file_location("installer_pi", ROOT / "claude" / "bin" / "installer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def agent(home, settings=None, keybindings=None):
    d = home / ".pi" / "agent"
    d.mkdir(parents=True)
    if settings is not None:
        (d / "settings.json").write_text(settings)
    if keybindings is not None:
        (d / "keybindings.json").write_text(keybindings)
    return d


def test_adds_package_and_keeps_settings(tmp_path):
    d = agent(tmp_path, '{"theme": "x", "packages": ["npm:a"]}', '{"app.thinking.cycle": "f5"}')
    mod = installer()
    for _ in range(2):   # two passes: a single addition
        mod.install_pi(tmp_path, False, [], stable=Path("/s"))
    assert json.loads((d / "settings.json").read_text()) == {"theme": "x", "packages": ["npm:a", "/s/pi"]}
    keybindings = json.loads((d / "keybindings.json").read_text())
    assert keybindings["app.thinking.cycle"] == "f5" and keybindings["app.thinking.toggle"] == "ctrl+alt+t"


def test_unreadable_json_left_as_is(tmp_path):
    d = agent(tmp_path, "{broken")
    journal = []
    installer().install_pi(tmp_path, False, journal, stable=Path("/s"))
    assert (d / "settings.json").read_text() == "{broken"
    assert any("left as is" in l for l in journal)


def test_dry_run_and_missing_pi_write_nothing(tmp_path):
    mod = installer()
    mod.install_pi(tmp_path, False, [])
    assert not (tmp_path / ".pi").exists()
    d = agent(tmp_path)
    mod.install_pi(tmp_path, True, [])
    assert list(d.iterdir()) == []


def test_default_target_when_pi_installed(tmp_path, monkeypatch):
    mod = installer()
    monkeypatch.setattr(mod.shutil, "which", lambda _n: None)
    assert "pi" not in mod.default_targets(tmp_path).split(",")
    agent(tmp_path)
    assert "pi" in mod.default_targets(tmp_path).split(",")
    assert "pi" in mod.VALID_TARGETS


def test_package_in_claude_only():
    assert json.loads((ROOT / "claude" / "pi" / "package.json").read_text())["pi"]["extensions"]
    assert not (ROOT / "grok" / "pi").exists()
