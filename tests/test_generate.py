"""tools/generate.py: the plugin front matter (on-demand, if-path) does not reach the other CLIs."""
import importlib.util
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("generate", ROOT / "tools" / "generate.py")
generate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generate)


def test_copy_ignores_test_caches(tmp_path):
    for name in ("kept.py", "__pycache__/a.pyc", ".pytest_cache/README.md"):
        f = tmp_path / "src" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("x", encoding="utf-8")
    generate.copy_tree(tmp_path / "src", tmp_path / "dst")
    assert [p.name for p in (tmp_path / "dst").rglob("*")] == ["kept.py"]


def test_plugin_header_strips_front_matter():
    header, body = generate.plugin_header("---\non-demand: When\nif-path: /srv/x\n---\n# Title\ntext\n")
    assert "on-demand: When" in header and "if-path: /srv/x" in header
    assert body == "# Title\ntext\n"


def test_text_without_front_matter_is_returned_as_is():
    assert generate.plugin_header("# Title\n---\nmore\n") == ("", "# Title\n---\nmore\n")


def test_rulesync_rules_have_one_front_matter_and_no_machine_rule():
    with tempfile.TemporaryDirectory() as t:
        rules = generate.input_tree(Path(t)) / ".rulesync" / "rules"
        for f in rules.glob("*.md"):
            text = f.read_text(encoding="utf-8")
            assert text.count("\n---\n") == 1, f.name
            assert "on-demand:" not in text and "if-path:" not in text, f.name
        assert not (rules / "nas.md").exists()


def test_rule_with_if_path_is_not_sent_to_other_clis(monkeypatch):
    with tempfile.TemporaryDirectory() as t:
        extras = Path(t) / "extras"
        (extras / "rules" / "common").mkdir(parents=True)
        (extras / "rules" / "personal").mkdir()
        (extras / ".claude-plugin").mkdir()
        (extras / ".claude-plugin" / "plugin.json").write_text('{"name": "trial"}', encoding="utf-8")
        (extras / "rules" / "common" / "role.md").write_text("---\nif-path: /srv/x\n---\n# machine\nTHIS_MACHINE_ONLY\n", encoding="utf-8")
        (extras / "rules" / "common" / "ok.md").write_text("---\non-demand: When\n---\n# ok\nTEXT_OK\n", encoding="utf-8")
        monkeypatch.setattr(generate, "EXTRAS", extras)
        with tempfile.TemporaryDirectory() as e:
            rules = generate.input_tree(Path(e)) / ".rulesync" / "rules"
            assert not (rules / "role.md").exists()
            assert "TEXT_OK" in (rules / "ok.md").read_text(encoding="utf-8")
            assert "on-demand" not in (rules / "ok.md").read_text(encoding="utf-8")


# --- A2: agents and hooks.json generated from adapters, models.json and the hooks manifest

import copy
import json

import pytest

AGENT = "---\nname: x\ndescription: d\naccess: [read, search, shell, web_read]\ntier: medium\ncolor: blue\n---\nbody\n"
SRC_AGENTS = ROOT / ".rulesync" / "subagents"


def test_claude_column_restores_original_agents():
    adapters, models = generate.load_adapters(), generate.load_json(ROOT / ".rulesync" / "models.json")
    assert generate.render_agent(AGENT, adapters["claude"], models) == (
        "---\nname: x\ndescription: d\ntools: Read, Grep, Glob, Bash, WebFetch\nmodel: sonnet\ncolor: blue\n---\nbody\n")
    fast = AGENT.replace("medium", "fast")
    assert "model: haiku\n" in generate.render_agent(fast, adapters["claude"], models)


def test_trial_grok_column_returns_its_ids():
    grok = {"name": "grok", "model_column": "grok",
            "agents": {"model": "model", "color": None, "tools": "tools", "tools_sep": ",", "access": {"read": ["read_file"]}}}
    models = {"tiers": ["fast", "medium", "strong"], "columns": {"grok": {"fast": "g-mini", "medium": "grok-4.6", "strong": "g-max"}}}
    output = generate.render_agent("---\nname: x\naccess: [read]\ntier: strong\ncolor: red\n---\n", grok, models)
    assert output == "---\nname: x\ntools: read_file\nmodel: g-max\n---\n"


def test_other_outputs_have_no_neutral_or_claude_field():
    output = generate.render_agent(AGENT, None, None)
    assert output == "---\nname: x\ndescription: d\n---\nbody\n"


def test_source_agents_render_with_no_neutral_field_left_for_claude():
    adapters, models = generate.load_adapters(), generate.load_json(ROOT / ".rulesync" / "models.json")
    for f in SRC_AGENTS.glob("*.md"):
        rendered = generate.render_agent(f.read_text(encoding="utf-8"), adapters["claude"], models)
        assert "\naccess:" not in rendered and "\ntier:" not in rendered, f.name
        assert "\ntools: " in rendered and "\nmodel: " in rendered and "\ncolor: " in rendered, f.name


def _manifest():
    return generate.load_json(ROOT / ".rulesync" / "hooks-manifest.json")


def test_shipped_manifest_is_valid_and_times_out_every_hooks_json_entry():
    adapters = generate.load_adapters()
    output = json.loads(generate.build_hooks_json(_manifest(), adapters["claude"]))
    entries = [h for gs in output["hooks"].values() for g in gs for h in g["hooks"]]
    assert entries and all(isinstance(h["timeout"], int) and h["timeout"] > 0 for h in entries)
    assert output["modules"] == ["./register.tsx"]


def test_hook_entry_without_timeout_is_denied():
    m = _manifest()
    del m["groups"][3]["hooks"][0]["timeout"]
    with pytest.raises(SystemExit, match="without an explicit timeout"):
        generate.build_hooks_json(m, generate.load_adapters()["claude"])


def test_guard_under_10_seconds_is_refused():
    for script, args in (("hooks/guard-bash.py", None), ("hooks/jev", "branch")):
        m = copy.deepcopy(_manifest())
        h = next(h for g in m["groups"] for h in g["hooks"] if h["script"] == script and h.get("args") == args)
        h["timeout"] = 9
        with pytest.raises(SystemExit, match="guard under"):
            generate.validate_manifest(m)


# --- E: "untried" Grok output (written from Grok's public code, never run with `grok`)

import re


def _build_grok(tmp_path):
    generate.build_grok(tmp_path / "grok")
    return tmp_path / "grok"


def test_grok_hooks_json_filters_tasks_on_todo_write_and_no_claude_tool(tmp_path):
    """Grok has no alias for TaskCreate/TaskUpdate (xai-grok-tools/src/types/claude_alias.rs:61: only TodoWrite -> todo_write):
    the matcher must be the native name. The plugin reads ${GROK_PLUGIN_ROOT} (09-plugins.md:431-438)."""
    raw = (_build_grok(tmp_path) / "hooks" / "hooks.json").read_text(encoding="utf-8")
    assert "TaskCreate" not in raw and "TaskUpdate" not in raw and "CLAUDE_PLUGIN_ROOT" not in raw
    hooks = json.loads(raw)["hooks"]
    posts = {g.get("matcher"): [h["command"] for h in g["hooks"]] for g in hooks["PostToolUse"]}
    assert any("task-reminder" in c for c in posts["todo_write"])
    # the "all other tools" group does not include todo_write: the hook does not run twice on the same call
    others = [m for m in posts if m != "todo_write"]
    assert others and all("todo_write" not in m.split("|") for m in others)
    assert all(h["command"].startswith('python3 "${GROK_PLUGIN_ROOT}/hooks/') for gs in hooks.values() for g in gs for h in g["hooks"])


def test_grok_guardrails_have_at_least_10_seconds(tmp_path):
    """Default timeout of a Grok hook: 5 s, and a too slow hook lets the call through (xai-grok-hooks/src/config.rs:122; 10-hooks.md:166)."""
    hooks = json.loads((_build_grok(tmp_path) / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    entries = [h for gs in hooks.values() for g in gs for h in g["hooks"]]
    assert entries and all(isinstance(h["timeout"], int) and h["timeout"] > 0 for h in entries)
    guards = [h for h in entries if re.search(r"/(guard-bash|guard-test-weaken|require-tasks|stop-tasks)\.py", h["command"])]
    assert len(guards) == 4 and all(h["timeout"] >= 10 for h in guards)


def test_grok_plugin_has_no_workflows_style_or_foreign_agent_field(tmp_path):
    grok = _build_grok(tmp_path)
    assert not (grok / "workflows").exists() and not (grok / "output-styles").exists()
    assert (grok / ".claude-plugin" / "plugin.json").is_file()   # Grok reads the .claude-plugin/ folder (09-plugins.md:185)
    agents = sorted((grok / "agents").glob("*.md"))
    assert agents
    for f in agents:
        header = f.read_text(encoding="utf-8").split("---")[1]
        assert not re.search(r"(?m)^(tools|model|color|tier|access):", header), f.name
    assert "modules" not in json.loads((grok / "hooks" / "hooks.json").read_text(encoding="utf-8"))   # .tsx panel: Claude only


def test_claude_keeps_modules_and_matchers_after_adding_grok():
    claude = json.loads(generate.build_hooks_json(_manifest(), generate.load_adapters()["claude"]))
    assert claude["modules"] == ["./register.tsx"]
    assert "todo_write" not in json.dumps(claude["hooks"]["PostToolUse"])   # Grok-only group


def test_published_plugin_also_names_tools_grok_calls():
    """The marketplace publishes ./claude, and Grok loads that plugin.
    A matcher limited to Bash, Edit or Agent never fires the hook on
    run_terminal_command, search_replace or spawn_subagent."""
    hooks = json.loads(generate.build_hooks_json(_manifest(), generate.load_adapters()["claude"]))["hooks"]
    pre = hooks["PreToolUse"]

    def names(script):
        return next(g["matcher"].split("|") for g in pre if any(script in h["command"] for h in g["hooks"]))

    assert {"TaskCreate", "TaskUpdate", "todo_write"} <= set(names("require-tasks.py"))
    assert "Bash" in names("guard-bash.py") and "run_terminal_command" in names("guard-bash.py")
    assert {"Edit", "Write", "search_replace", "write", "hashline_edit"} <= set(names("guard-test-weaken.py"))
