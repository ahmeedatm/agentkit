import json
import urllib.error
from pathlib import Path

import pytest
from fakes import Network, payload, choice

from jev import router, state
from jev.context import Context

EXPECTED_ROUTES = ["trivial", "skill scope (idea)", "workflow deliver",
                    "small-change", "skill debug", "skill research",
                    "skill learn", "other"]


@pytest.fixture
def ctx(tmp_path):
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("secret-key-123")
    return Context(folder=tmp_path)


def with_network(ctx, network):
    return Context(folder=ctx.folder, open_url=network, clock=lambda: 0.0)


def decisions(ctx):
    return [json.loads(l) for l in ctx.ledger.read_text().splitlines()]


def entry(prompt="the deployment crashes without any error message", session="s1"):
    return {"session_id": session, "hook_event_name": "UserPromptSubmit", "prompt": prompt}


def test_confident_route_gives_claude_one_line(ctx):
    network = Network(payload(choice("route", "workflow deliver", 0.91, ["other"])))
    output = router.run(entry(), with_network(ctx, network))
    sp = output["hookSpecificOutput"]
    assert sp["hookEventName"] == "UserPromptSubmit"
    text = sp["additionalContext"]
    assert text.startswith("Jev (router): workflow deliver (p=0.91). ")
    assert "workflow deliver" in text.split("(p=0.91). ")[1]
    assert "Ignore it if it does not fit." in text
    assert "every Agent call passes model (sonnet by default, haiku to search)" in text
    assert decisions(ctx)[0]["choice"] == "workflow deliver" and decisions(ctx)[0]["applied"] is True


def test_trivial_says_nothing_is_useful(ctx):
    network = Network(payload(choice("route", "trivial", 0.95, ["other"])))
    text = router.run(entry("what is git rebase?"), with_network(ctx, network))["hookSpecificOutput"]["additionalContext"]
    assert "No skill, agent or workflow is useful" in text


def test_below_threshold_does_nothing(ctx):
    network = Network(payload(choice("route", "skill debug", 0.59, ["other"])))
    assert router.run(entry(), with_network(ctx, network)) is None
    assert decisions(ctx)[0]["applied"] is False and decisions(ctx)[0]["choice"] == "skill debug"


def test_threshold_is_inclusive(ctx):
    network = Network(payload(choice("route", "skill debug", router.THRESHOLD, ["other"])))
    assert router.run(entry(), with_network(ctx, network)) is not None


def test_other_route_does_nothing(ctx):
    network = Network(payload(choice("route", "other", 0.99, ["trivial"])))
    assert router.run(entry(), with_network(ctx, network)) is None
    assert decisions(ctx)[0]["applied"] is False


def test_unknown_route_does_nothing(ctx):
    network = Network(payload(choice("route", "invented", 0.99, ["other"])))
    assert router.run(entry(), with_network(ctx, network)) is None
    assert decisions(ctx)[0]["choice"] == "error" and decisions(ctx)[0]["error"] == "unknown_route"


def test_jev_down_outputs_nothing_and_ledger_logs_error(ctx):
    network = Network(error=urllib.error.URLError("offline"))
    assert router.run(entry(), with_network(ctx, network)) is None
    assert decisions(ctx)[0]["choice"] == "error" and decisions(ctx)[0]["error"] == "URLError"


def test_empty_prompt_makes_no_call(ctx):
    network = Network(payload(choice("route", "trivial", 0.9)))
    assert router.run(entry("   "), with_network(ctx, network)) is None
    assert network.requests == []


def test_resets_session_counter(ctx):
    for name in ("s1.json", "s1--a1.json", "s2.json"):
        (ctx.state).mkdir(parents=True, exist_ok=True)
        (ctx.state / name).write_text("{}")
    router.run(entry(), with_network(ctx, Network(error=OSError("x"))))
    assert sorted(p.name for p in ctx.state.iterdir() if p.suffix == ".json") == ["s2.json"]


def test_message_is_sent_masked_and_truncated(ctx):
    network = Network(payload(choice("route", "trivial", 0.9, ["other"])))
    router.run(entry("my token=abcdef123456 " + "x " * 600), with_network(ctx, network))
    message = network.states()[0]["message"]
    assert "abcdef123456" not in message and len(message) <= 500


def test_question_covers_all_routes(ctx):
    network = Network(payload(choice("route", "trivial", 0.9, ["other"])))
    router.run(entry(), with_network(ctx, network))
    question = json.loads(network.requests[0][0].data)["questions"]["route"]
    assert question["type"] == "choice"
    assert set(EXPECTED_ROUTES) <= set(question["criteria"])
    assert all(question["criteria"].values())


def write_routes(tmp_path, monkeypatch, content):
    f = tmp_path / "routes.json"
    f.write_text(content)
    monkeypatch.setenv("JEV_ROUTES", str(f))


def test_catalog_contains_old_routes(ctx):
    network = Network(payload(choice("route", "trivial", 0.9, ["other"])))
    router.run(entry(), with_network(ctx, network))
    routes = list(json.loads(network.requests[0][0].data)["questions"]["route"]["criteria"])
    assert set(EXPECTED_ROUTES) <= set(routes) and len(EXPECTED_ROUTES) == 8
    assert "front" not in routes and "skill interface" not in routes


def test_default_catalog_is_the_plugin_one_with_prefixed_targets(monkeypatch):
    monkeypatch.delenv("JEV_ROUTES", raising=False)
    assert router.routes_path() == Path(router.__file__).resolve().parents[2] / "routes.json"
    entries = json.loads(router.routes_path().read_text(encoding="utf-8"))
    targets = [e["target"] for e in entries if e["type"] in ("skill", "agent", "workflow")]
    assert targets and all(c.startswith("agentkit:") for c in targets)


def test_unreadable_catalog_falls_back_to_safe_default(ctx, tmp_path, monkeypatch):
    write_routes(tmp_path, monkeypatch, "{not json")
    network = Network(payload(choice("route", "trivial", 0.95, ["other"])))
    text = router.run(entry("what is git?"), with_network(ctx, network))["hookSpecificOutput"]["additionalContext"]
    assert "No skill, agent or workflow is useful" in text
    assert set(json.loads(network.requests[0][0].data)["questions"]["route"]["criteria"]) == {"trivial", "other"}


def test_missing_catalog_breaks_nothing(ctx, tmp_path, monkeypatch):
    monkeypatch.setenv("JEV_ROUTES", str(tmp_path / "does-not-exist.json"))
    network = Network(payload(choice("route", "other", 0.9, ["trivial"])))
    assert router.run(entry(), with_network(ctx, network)) is None


def test_above_strong_threshold_jev_orders_loading_skill(ctx):
    network = Network(payload(choice("route", "skill scope (idea)", router.STRONG_THRESHOLD, ["other"])))
    text = router.run(entry("build me a screen"), with_network(ctx, network))["hookSpecificOutput"]["additionalContext"]
    assert "Load `agentkit:scope` with the Skill tool before answering." in text
    assert "Ignore it" not in text
    assert ".." not in text


def test_between_both_thresholds_gives_simple_advice(ctx):
    p = (router.THRESHOLD + router.STRONG_THRESHOLD) / 2
    network = Network(payload(choice("route", "skill scope (idea)", p, ["other"])))
    text = router.run(entry("build me a screen"), with_network(ctx, network))["hookSpecificOutput"]["additionalContext"]
    assert "Load `agentkit:scope` with the Skill tool" not in text
    assert "scope" in text


def test_strong_threshold_has_no_effect_on_a_workflow(ctx):
    network = Network(payload(choice("route", "workflow deliver", 0.99, ["other"])))
    text = router.run(entry(), with_network(ctx, network))["hookSpecificOutput"]["additionalContext"]
    assert "with the Skill tool" not in text and "workflow deliver" in text


def test_reserved_route_gives_instruction_without_forcing_skill(ctx, tmp_path, monkeypatch):
    catalog = tmp_path / "routes.json"
    catalog.write_text(json.dumps([
        {"id": "skill backlog", "type": "reserved", "target": "backlog", "sub_guides": [],
         "when": "Personal backlog.", "instruction": "Not built yet: see the issue"},
        {"id": "other", "type": "none", "target": "", "sub_guides": [], "when": "Nothing.", "instruction": ""},
    ]), encoding="utf-8")
    monkeypatch.setenv("JEV_ROUTES", str(catalog))
    network = Network(payload(choice("route", "skill backlog", 0.95, ["other"])))
    text = router.run(entry("add this to my backlog"), with_network(ctx, network))["hookSpecificOutput"]["additionalContext"]
    assert "Not built yet" in text
    assert "Load `" not in text


def test_routes_from_another_plugin_are_added(tmp_path, monkeypatch):
    base = tmp_path / "base.json"
    base.write_text(json.dumps([{"id": "a", "type": "skill", "target": "agentkit:a", "when": "x", "instruction": "c", "sub_guides": []}]))
    extra = tmp_path / "extra.json"
    extra.write_text(json.dumps([{"id": "b", "type": "skill", "target": "companion:b", "when": "y", "instruction": "c", "sub_guides": []}]))
    monkeypatch.setenv("JEV_ROUTES", str(base))
    monkeypatch.setenv("JEV_EXTRA_ROUTES", str(extra))
    assert set(router.load_routes()) == {"a", "b"}
    monkeypatch.setenv("JEV_EXTRA_ROUTES", str(tmp_path / "absent.json"))
    assert set(router.load_routes()) == {"a"}


def test_companion_plugin_catalog_adds_its_routes(ctx, tmp_path, monkeypatch):
    """A companion plugin ships a routes.json read through $JEV_EXTRA_ROUTES (or ~/.local/share/<plugin>/routes.json)."""
    extra = tmp_path / "companion-routes.json"
    extra.write_text(json.dumps([{"id": "skill interface", "type": "skill", "target": "companion:interface",
                                  "when": "Any interface deliverable.", "instruction": "x", "sub_guides": []}]), encoding="utf-8")
    monkeypatch.setenv("JEV_EXTRA_ROUTES", str(extra))
    network = Network(payload(choice("route", "skill interface", router.STRONG_THRESHOLD, ["other"])))
    text = router.run(entry("build me a screen"), with_network(ctx, network))["hookSpecificOutput"]["additionalContext"]
    assert "Load `companion:interface` with the Skill tool before answering." in text


def test_default_companion_catalogs_are_video(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("JEV_EXTRA_ROUTES", raising=False)
    monkeypatch.setattr(router.Path, "home", classmethod(lambda cls: Path("/does-not-exist")))
    assert router.extra_paths() == [Path("/does-not-exist/.local/share/videokit/routes.json")]


def write_private_dir_routes(tmp_path, monkeypatch, content):
    (tmp_path / "routes.json").write_text(content)
    monkeypatch.setenv("AGENTKIT_CONFIG", str(tmp_path))


def test_private_dir_route_wins_on_same_id(tmp_path, monkeypatch):
    write_private_dir_routes(tmp_path, monkeypatch, json.dumps([
        {"id": "trivial", "type": "none", "target": "", "when": "Replaced.", "instruction": "The private one wins.", "sub_guides": []},
    ]))
    routes = router.load_routes()
    assert routes["trivial"]["instruction"] == "The private one wins."


def test_private_dir_route_adds_a_new_id(tmp_path, monkeypatch):
    write_private_dir_routes(tmp_path, monkeypatch, json.dumps([
        {"id": "newcomer", "type": "none", "target": "", "when": "New.", "instruction": "Added.", "sub_guides": []},
    ]))
    assert "newcomer" in router.load_routes()


def test_private_dir_routes_with_broken_json_are_ignored(tmp_path, monkeypatch):
    write_private_dir_routes(tmp_path, monkeypatch, "{broken")
    routes = router.load_routes()
    assert "newcomer" not in routes
    assert routes["trivial"]["instruction"] == "No skill, agent or workflow is useful here: answer directly"


@pytest.mark.parametrize("content", ["{}", '"text"', '[{"id": "x"}]', '[{"when": "No id."}]', "[1, null]"])
def test_incomplete_private_dir_routes_are_ignored(tmp_path, monkeypatch, content):
    write_private_dir_routes(tmp_path, monkeypatch, content)
    assert router.private_routes() == []


def test_personal_plugin_catalog_read_while_enabled(tmp_path, monkeypatch):
    monkeypatch.delenv("JEV_EXTRA_ROUTES", raising=False)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    for active, expected in ((True, [router.user_config.PERSONAL_NAME, "videokit"]), (False, ["videokit"])):
        (tmp_path / "settings.json").write_text(json.dumps({"enabledPlugins": {router.user_config.PERSONAL_PLUGIN: active}}))
        assert [c.parent.name for c in router.extra_paths()] == expected
