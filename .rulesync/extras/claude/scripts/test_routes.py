import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import routes

START, END = "<!-- routes:start -->", "<!-- routes:end -->"
CATALOG = [
    {"id": "skill research", "type": "skill", "target": "research", "when": "In-depth research.", "instruction": "x", "sub_guides": []},
    {"id": "workflow deliver", "type": "workflow", "target": "deliver", "when": "3 files.", "instruction": "y", "sub_guides": []},
    {"id": "skill debug", "type": "skill", "target": "debug", "when": "Bug | or failing test.", "instruction": "z", "sub_guides": []},
]


@pytest.fixture
def files(tmp_path):
    cat = tmp_path / "routes.json"
    cat.write_text(json.dumps(CATALOG))
    target = tmp_path / "agents.md"
    target.write_text(f"before\n{START}\nstale\n{END}\nafter\n")
    return cat, target


def test_table_only_contains_skills(files):
    cat, target = files
    routes.write(cat, target)
    text = target.read_text()
    assert "| Need | Skill |" in text
    assert "| In-depth research. | `research` |" in text
    assert "deliver" not in text and "old_file" not in text
    assert text.startswith("before\n") and text.endswith("after\n")


def test_pipe_is_escaped_in_table(files):
    cat, target = files
    routes.write(cat, target)
    assert "Bug \\| or failing test." in target.read_text()


def test_check_fails_when_stale_and_passes_after_write(files):
    cat, target = files
    assert routes.is_current(cat, target) is False
    routes.write(cat, target)
    assert routes.is_current(cat, target) is True


def test_missing_markers_give_a_clear_error(files):
    cat, target = files
    target.write_text("nothing here\n")
    with pytest.raises(ValueError, match="markers"):
        routes.write(cat, target)


def test_cli_check_exit_code(files):
    cat, target = files
    cmd = [sys.executable, str(Path(routes.__file__)), "--catalog", str(cat), str(target)]
    assert subprocess.run(cmd + ["--check"]).returncode == 1
    assert subprocess.run(cmd).returncode == 0
    assert subprocess.run(cmd + ["--check"]).returncode == 0


def test_default_catalog_is_the_plugin_one():
    assert routes.CATALOG == Path(routes.__file__).resolve().parent.parent / "routes.json"
    assert routes.CATALOG.is_file()


def test_table_outputs_targets_as_the_catalog_writes_them(files):
    cat, target = files
    cat.write_text(json.dumps([{"id": "skill debug", "type": "skill", "target": "agentkit:debug", "when": "Bug.", "instruction": "z", "sub_guides": []}]))
    routes.write(cat, target)
    assert "| Bug. | `agentkit:debug` |" in target.read_text()


def test_plugin_catalog_table_has_prefixed_targets():
    lines = routes.table(routes.CATALOG).splitlines()[2:]
    assert lines and all(re.search(r"\| `agentkit:[a-z-]+` \|$", l) for l in lines)


def test_every_plugin_skill_route_targets_a_shipped_skill():
    skills = routes.CATALOG.parent / "skills"
    targets = [p["target"].removeprefix("agentkit:") for p in json.loads(routes.CATALOG.read_text()) if p["type"] == "skill"]
    assert targets and [c for c in targets if not (skills / c / "SKILL.md").is_file()] == []
