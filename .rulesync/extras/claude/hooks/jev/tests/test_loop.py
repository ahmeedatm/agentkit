import json
import stat

import pytest
from fakes import Network, payload, noul

from jev import loop, state
from jev.context import Context


@pytest.fixture
def ctx(tmp_path):
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("secret-key-123")
    return Context(folder=tmp_path)


def with_network(ctx, network):
    return Context(folder=ctx.folder, open_url=network, clock=lambda: 0.0)


def jev_says(repeats, need):
    return Network(payload(noul(repeats=repeats, need=need)))


def call(n=0, transcript=None, **extra):
    return {"session_id": "s1", "hook_event_name": "PostToolUse", "tool_name": "Bash",
            "tool_input": {"command": f"ls {n}"}, "tool_response": {"stdout": f"output {n}"},
            "transcript_path": transcript, **extra}


def seed(ctx, calls, replanned=False, session="s1", agent=None):
    latest = [{"tool": "Bash", "args_fingerprint": f"a{i}", "result_size": 3, "result_fingerprint": f"r{i}"}
                for i in range(min(calls, 4))]
    state.write(state.path(ctx.state, session, agent), {"calls": calls, "replanned": replanned, "latest": latest})


def decisions(ctx):
    return [json.loads(l) for l in ctx.ledger.read_text().splitlines()] if ctx.ledger.exists() else []


def reload_state(ctx, agent=None):
    return state.read(state.path(ctx.state, "s1", agent))


@pytest.mark.parametrize("calls,expected", [(5, False), (6, True), (7, False), (8, False), (9, True), (12, True), (10, False)])
def test_should_ask(calls, expected):
    assert loop.should_ask(calls) is expected


@pytest.mark.parametrize("repeats,need,already,expected", [
    (None, 0.1, False, "continue"), (0.9, None, False, "continue"), (0.79, 0.1, False, "continue"),
    (0.8, 0.9, False, "replan"), (0.95, 0.1, False, "replan"),
    (0.9, 0.49, True, "hand_back"), (0.9, 0.5, True, "continue"), (0.5, 0.1, True, "continue")])
def test_policy(repeats, need, already, expected):
    assert loop.decide(repeats, need, already) == expected


def test_below_threshold_counts_without_calling_jev(ctx):
    network = jev_says(0.9, 0.1)
    assert loop.run(call(), with_network(ctx, network)) is None
    assert network.requests == []
    path = state.path(ctx.state, "s1")
    assert reload_state(ctx)["calls"] == 1 and stat.S_IMODE(path.stat().st_mode) == 0o600


def test_sixth_call_asks_jev_with_goal_and_actions(ctx, tmp_path):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": "fix the bug token=abcdef123456"}}))
    seed(ctx, 5)
    network = jev_says(0.1, 0.9)
    loop.run(call(5, str(transcript)), with_network(ctx, network))
    state = network.states()[0]
    assert "abcdef123456" not in state["goal"] and state["goal"].startswith("fix the bug")
    assert len(state["recent_actions"]) == 4
    assert set(state["recent_actions"][0]) == {"tool", "args_fingerprint", "result_size", "result_fingerprint"}
    assert "output 5" not in json.dumps(state) and "ls 5" not in json.dumps(state)


def test_the_two_questions_of_boucle_py(ctx):
    seed(ctx, 5)
    network = jev_says(0.1, 0.9)
    loop.run(call(), with_network(ctx, network))
    questions = json.loads(network.requests[0][0].data)["questions"]
    assert set(questions) == {"repeats", "need"} and all(q["type"] == "noul" for q in questions.values())
    assert "redo the same attempt" in questions["repeats"]["instructions"]


def test_repetition_replans_once(ctx):
    seed(ctx, 5)
    output = loop.run(call(), with_network(ctx, jev_says(0.9, 0.9)))
    assert output == {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": loop.REPLAN_NOTE}}
    assert reload_state(ctx)["replanned"] is True
    line = decisions(ctx)[0]
    assert line["hook"] == "loop" and line["choice"] == "replan" and line["applied"] is True and line["p"] == 0.9


def test_still_looping_hands_back(ctx):
    seed(ctx, 8, replanned=True)
    output = loop.run(call(), with_network(ctx, jev_says(0.9, 0.2)))
    assert output["hookSpecificOutput"]["additionalContext"] == loop.NOTE_HAND_BACK


def test_real_need_continues(ctx):
    seed(ctx, 8, replanned=True)
    assert loop.run(call(), with_network(ctx, jev_says(0.9, 0.8))) is None
    assert decisions(ctx)[0]["choice"] == "continue" and decisions(ctx)[0]["applied"] is False


def test_no_repetition_continues(ctx):
    seed(ctx, 5)
    assert loop.run(call(), with_network(ctx, jev_says(0.3, 0.9))) is None
    assert reload_state(ctx)["replanned"] is False


def test_no_call_between_two_questions(ctx):
    seed(ctx, 6)
    network = jev_says(0.9, 0.1)
    assert loop.run(call(), with_network(ctx, network)) is None
    assert network.requests == []


def test_jev_outage_continues_and_still_counts(ctx):
    seed(ctx, 5)
    assert loop.run(call(), with_network(ctx, Network(error=OSError("x")))) is None
    assert reload_state(ctx)["calls"] == 6
    assert decisions(ctx)[0]["choice"] == "error"


def test_subagent_has_its_own_counter(ctx):
    seed(ctx, 5)
    loop.run(call(agent_id="a1"), with_network(ctx, jev_says(0.9, 0.9)))
    assert reload_state(ctx, "a1")["calls"] == 1 and reload_state(ctx)["calls"] == 5


def test_deletes_old_states(ctx):
    import os
    ctx.state.mkdir(parents=True, exist_ok=True)
    old_file = ctx.state / "old_file.json"
    old_file.write_text("{}")
    os.utime(old_file, (1.0, 1.0))
    later = Context(folder=ctx.folder, open_url=jev_says(0.1, 0.1), clock=lambda: 1e9)
    loop.run(call(), later)
    assert not old_file.exists()


def test_input_without_tool_does_not_crash(ctx):
    assert loop.run({"session_id": "s1"}, with_network(ctx, jev_says(0.9, 0.9))) is None
