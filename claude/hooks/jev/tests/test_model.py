import copy
import json
from pathlib import Path

import pytest
from fakes import Network, payload, choice

from jev import model
from jev.context import Context


@pytest.fixture
def ctx(tmp_path):
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("secret-key-123")
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "debugger.md").write_text("---\nname: debugger\nmodel: sonnet\n---\nbody\n")
    (tmp_path / "agents" / "free.md").write_text("---\nname: free\ndescription: no model\n---\nmodel: haiku\n")
    return Context(folder=tmp_path, agents_dir=tmp_path / "agents")


def with_network(ctx, network):
    return Context(folder=ctx.folder, agents_dir=ctx.agents, open_url=network, clock=lambda: 0.0)


def jev_says(kind, p):
    return Network(payload(choice("kind", kind, p, ["think" if kind == "search" else "search"])))


def entry(**tool):
    tool_input = {"description": "List the .sh files", "prompt": "List the .sh files in hooks", "subagent_type": "Explore", **tool}
    return {"session_id": "s1", "hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": tool_input}


def decisions(ctx):
    return [json.loads(l) for l in ctx.ledger.read_text().splitlines()]


def forced_model(output):
    return output["hookSpecificOutput"]["updatedInput"]["model"]


def test_search_gives_haiku(ctx):
    output = model.run(entry(), with_network(ctx, jev_says("search", 0.95)))
    sp = output["hookSpecificOutput"]
    assert sp["hookEventName"] == "PreToolUse"
    assert sp["updatedInput"] == {"description": "List the .sh files", "prompt": "List the .sh files in hooks",
                                  "subagent_type": "Explore", "model": "haiku"}
    assert "permissionDecision" not in sp
    assert decisions(ctx)[0]["choice"] == "search" and decisions(ctx)[0]["applied"] is True


def test_think_gives_sonnet(ctx):
    assert forced_model(model.run(entry(), with_network(ctx, jev_says("think", 0.9)))) == "sonnet"


def test_does_not_mutate_original_input(ctx):
    e = entry()
    before = copy.deepcopy(e)
    model.run(e, with_network(ctx, jev_says("search", 0.95)))
    assert e == before


def test_below_threshold_does_nothing(ctx):
    assert model.run(entry(), with_network(ctx, jev_says("search", 0.79))) is None
    assert decisions(ctx)[0]["applied"] is False


def test_threshold_is_inclusive(ctx):
    assert model.run(entry(), with_network(ctx, jev_says("search", 0.8))) is not None


@pytest.mark.parametrize("fixed", ["opus", "fable", "claude-opus-5-5", "Fable"])
def test_requested_opus_and_fable_are_kept(ctx, fixed):
    network = jev_says("search", 0.99)
    assert model.run(entry(model=fixed), with_network(ctx, network)) is None
    assert network.requests == []


def test_agent_pinning_its_model_keeps_it(ctx):
    network = jev_says("search", 0.99)
    assert model.run(entry(subagent_type="agentkit:debugger"), with_network(ctx, network)) is None
    assert network.requests == []


def test_prefixed_agent_that_sets_its_model_stays(ctx):
    network = jev_says("search", 0.99)
    assert model.run(entry(subagent_type="agentkit:debugger"), with_network(ctx, network)) is None
    assert network.requests == []


def test_prefixed_agent_without_model_is_classified(ctx):
    assert forced_model(model.run(entry(subagent_type="agentkit:free"), with_network(ctx, jev_says("search", 0.9)))) == "haiku"


def test_other_plugin_agent_does_not_open_our_agents(ctx):
    network = jev_says("search", 0.9)
    assert model.run(entry(subagent_type="other:debugger"), with_network(ctx, network)) is not None
    assert len(network.requests) == 1


def test_double_or_traversing_prefix_opens_nothing(ctx):
    for fakes in ("agentkit:agentkit:debugger", "agentkit:../secret", "agentkit:"):
        network = jev_says("search", 0.9)
        assert model.run(entry(subagent_type=fakes), with_network(ctx, network)) is not None
        assert len(network.requests) == 1


def test_agents_come_from_plugin_dir_by_default():
    root = Path(model.__file__).resolve().parents[2]
    assert Context().agents == root / "agents"
    assert (root / "agents").is_dir()



def test_agent_without_frontmatter_model_is_classified(ctx):
    assert forced_model(model.run(entry(subagent_type="free"), with_network(ctx, jev_says("search", 0.9)))) == "haiku"


def test_without_subagent_type_is_classified(ctx):
    e = entry()
    del e["tool_input"]["subagent_type"]
    assert forced_model(model.run(e, with_network(ctx, jev_says("think", 0.9)))) == "sonnet"


def test_agent_name_with_path_traversal_opens_nothing(ctx):
    (ctx.folder / "secret.md").write_text("---\nmodel: sonnet\n---\n")
    network = jev_says("search", 0.9)
    assert model.run(entry(subagent_type="../secret"), with_network(ctx, network)) is not None
    assert len(network.requests) == 1


def test_already_chosen_model_outputs_nothing(ctx):
    assert model.run(entry(model="haiku"), with_network(ctx, jev_says("search", 0.95))) is None
    assert decisions(ctx)[0]["applied"] is False


def test_sonnet_requested_but_search_task_switches_to_haiku(ctx):
    assert forced_model(model.run(entry(model="sonnet"), with_network(ctx, jev_says("search", 0.95)))) == "haiku"


def test_jev_down_does_nothing(ctx):
    assert model.run(entry(), with_network(ctx, Network(error=OSError("x")))) is None
    assert decisions(ctx)[0]["choice"] == "error"


def test_input_without_tool_input_dict(ctx):
    assert model.run({"session_id": "s1", "tool_input": "text"}, with_network(ctx, jev_says("search", 0.9))) is None


def test_task_is_sent_masked_and_truncated(ctx):
    network = jev_says("search", 0.95)
    model.run(entry(prompt="password=hunter2hunter2 " + "word " * 400), with_network(ctx, network))
    state = network.states()[0]
    assert "hunter2" not in state["task"] and len(state["task"]) <= 500 and state["description"] == "List the .sh files"
