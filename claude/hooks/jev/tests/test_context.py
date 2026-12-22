import json
from pathlib import Path

from fakes import Network, payload, noul

from jev import context
from jev.context import Context

Q = {"n": {"type": "noul", "instructions": "?"}}


def make(tmp_path, network):
    (tmp_path / "jev").mkdir(exist_ok=True)
    (tmp_path / "jev" / "typesafe.key").write_text("k")
    return Context(folder=tmp_path, open_url=network, clock=lambda: 0.0)


def lines(ctx):
    return [json.loads(l) for l in ctx.ledger.read_text().splitlines()] if ctx.ledger.exists() else []


def test_paths_under_dot_claude(tmp_path):
    ctx = Context(folder=tmp_path)
    assert ctx.key == tmp_path / "jev" / "typesafe.key"
    assert ctx.state == tmp_path / "jev" / "state"
    assert ctx.ledger == tmp_path / "jev" / "decisions.jsonl"
    assert ctx.agents == Path(context.__file__).resolve().parents[2] / "agents"
    assert Context(folder=tmp_path, agents_dir=tmp_path / "a").agents == tmp_path / "a"


def test_answer_obtained(tmp_path):
    ctx = make(tmp_path, Network(payload(noul(n=0.2))))
    result = ctx.query("loop", "s1", {"a": 1}, Q)
    assert result.responses["n"]["noul"] == 0.2
    assert lines(ctx) == []


def test_failure_records_an_error_in_the_ledger(tmp_path):
    ctx = make(tmp_path, Network(error=OSError("x")))
    assert ctx.query("loop", "s1", {}, Q) is None
    assert lines(ctx)[0]["error"] == "OSError" and lines(ctx)[0]["hook"] == "loop"


def test_open_circuit_breaker_adds_no_line(tmp_path):
    ctx = make(tmp_path, Network(error=OSError("x")))
    ctx.query("loop", "s1", {}, Q)
    assert ctx.query("loop", "s1", {}, Q) is None
    assert len(lines(ctx)) == 1
