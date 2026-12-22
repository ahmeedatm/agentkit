"""The bench itself: each check accepts its good examples and refuses its bad ones, published figures are reproducible."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

EVALS = Path(__file__).resolve().parents[1] / "evals"
sys.path.insert(0, str(EVALS))
import harness  # noqa: E402
import run as bench  # noqa: E402
import stats  # noqa: E402

EXAMPLES = [(t, e) for t in harness.names() for e in harness.examples(t)]


@pytest.mark.parametrize("task,example", EXAMPLES, ids=["%s/%s" % (t, e.name) for t, e in EXAMPLES])
def test_check_sorts_good_from_bad(task, example, tmp_path):
    criteria = harness.play_example(task, example, tmp_path)
    assert all(criteria.values()) == example.name.startswith("good"), criteria


@pytest.mark.parametrize("task", harness.names())
def test_every_task_is_complete(task):
    t = harness.load(task)
    assert {"title", "kind", "measures", "tools", "max_turns", "timeout_s"} <= set(t) and harness.prompt(task)
    kinds = [e.name.split("-")[0] for e in harness.examples(task)]
    assert kinds.count("good") >= 1 and kinds.count("bad") >= 2


def rows(*names):
    return [json.loads(l) for n in names for l in (EVALS / "results" / (n + ".jsonl")).read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("files,base,other,difference,p", [
    (["01-bare-vs-agentkit"], "bare", "agentkit", 0.070, 0.298),
    (["01-bare-vs-agentkit", "02-noise-agentkit-rerun"], "agentkit", "agentkit-rerun", 0.018, 1.0),
    (["03-controls"], "bare", "cheat", 0.317, 0.014),
    (["03-controls"], "bare", "sabotage", -0.450, 0.001),
    (["04-general-rules-removed"], "full", "light", -0.045, 0.237),
    (["06-public-tasks"], "bare", "agentkit", 0.0, 1.0),
])
def test_published_figures_come_from_the_data(files, base, other, difference, p):
    c = stats.compare(rows(*files), base, other)
    assert c["difference"] == pytest.approx(difference, abs=0.001) and c["p"] == pytest.approx(p, abs=0.01)


def test_permutation_exact_and_symmetric():
    assert stats.permutation([1, 1, 1]) == 0.25
    assert stats.permutation([0, 0]) == 1.0
    assert stats.permutation([1, -1, .5]) == stats.permutation([-1, 1, -.5])


def test_partial_runs_never_count():
    data = [{"task": "a", "arm": "bare", "passed": True}, {"task": "a", "arm": "bare", "passed": False, "partial": True}]
    assert stats.pass_rates(data, "bare") == {"a": 1.0}


def test_session_reading_ignores_subagents():
    stream = "\n".join(json.dumps(e) for e in [
        {"type": "system", "subtype": "init", "model": "m", "plugins": [{"name": "agentkit"}]},
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "ls"}}]}},
        {"type": "assistant", "parent_tool_use_id": "x", "message": {"content": [{"type": "text", "text": "inner"}]}},
        {"type": "result", "subtype": "success", "result": "done", "num_turns": 2, "total_cost_usd": 0.1}])
    final, texts, calls, summary = harness.read_session(stream)
    assert (final, texts, calls) == ("done", [], [("Bash", {"command": "ls"})])
    assert not summary["partial"] and summary["plugins"] == ["agentkit"]


def test_the_bare_arm_never_gets_the_plugin(tmp_path):
    task = harness.load(harness.names()[0])
    assert "--plugin-dir" not in bench.command(task, "bare", "sonnet") and "--plugin-dir" in bench.command(task, "agentkit", "sonnet")
    assert not Path(bench.environment(tmp_path)["AGENTKIT_CONFIG"]).exists()


def test_a_measurement_never_opens_a_real_session(tmp_path):
    """Seen on 2026-12-22: bench sessions created worktrees and launched agents in the author's IDE."""
    env = dict(bench.environment(tmp_path), HOME=str(tmp_path))
    r = subprocess.run([sys.executable, str(EVALS.parent / "claude" / "bin" / "ide"), "session", "--name", "x", "brief"],
                       env=env, cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 3 and "sandboxed" in r.stderr
    assert not any(k.startswith("ORCA_") or k == "TERM_PROGRAM" for k in env)


def test_a_measurement_does_not_get_the_callers_tokens(tmp_path, monkeypatch):
    for name in ("GH_TOKEN", "AWS_SECRET_ACCESS_KEY", "SSH_AUTH_SOCK", "CLAUDE_CODE_SESSION_ID", "TERM_PROGRAM"):
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "kept")
    env = bench.environment(tmp_path)
    assert env["ANTHROPIC_API_KEY"] == "kept" and "PATH" in env
    assert not {"GH_TOKEN", "AWS_SECRET_ACCESS_KEY", "SSH_AUTH_SOCK", "CLAUDE_CODE_SESSION_ID", "TERM_PROGRAM"} & set(env)


def test_a_measurement_never_touches_the_machine(tmp_path):
    """The plugin's installer (stable link, rules of other CLIs) must do nothing in a bench session."""
    home = tmp_path / "home"
    (home / ".grok" / "rules").mkdir(parents=True)
    env = dict(bench.environment(tmp_path), HOME=str(home))
    before = sorted(p.relative_to(home).as_posix() for p in home.rglob("*"))
    subprocess.run(["bash", str(EVALS.parent / "claude" / "bin" / "run-installer.sh")], env=env, check=True)
    assert sorted(p.relative_to(home).as_posix() for p in home.rglob("*")) == before
