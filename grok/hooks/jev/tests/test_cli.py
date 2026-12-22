import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fakes import Network, payload, choice

from jev import router, loop, cli, model
from jev.context import Context

PACKAGE = Path(__file__).resolve().parents[1]


@pytest.fixture
def ctx(tmp_path):
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("secret-key-123")
    return Context(folder=tmp_path, open_url=Network(payload(choice("route", "workflow deliver", 0.9, ["other"]))),
                    clock=lambda: 0.0)


def stdin(**fields):
    return json.dumps({"session_id": "s1", "prompt": "the build is crashing", **fields})


def test_router_outputs_json_and_exits_0(ctx):
    code, output = cli.main(["router"], stdin(), ctx)
    assert code == 0
    assert json.loads(output)["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"


def test_silent_router_exits_0_with_no_output(tmp_path):
    code, output = cli.main(["router"], stdin(), Context(folder=tmp_path))
    assert (code, output) == (0, "")


@pytest.mark.parametrize("entry", ["", "not json", "[1, 2]", "null"])
def test_unreadable_input_fails_open(ctx, entry):
    assert cli.main(["router"], entry, ctx) == (0, "")
    assert cli.main(["model"], entry, ctx) == (0, "")
    assert cli.main(["loop"], entry, ctx) == (0, "")


@pytest.mark.parametrize("hook,module", [("router", router), ("model", model), ("loop", loop)])
def test_exception_stays_invisible(ctx, monkeypatch, hook, module):
    def boom(*_):
        raise RuntimeError("key=secret-key-123")
    monkeypatch.setattr(module, "run", boom)
    assert cli.main([hook], stdin(), ctx) == (0, "")


def test_unknown_or_missing_subcommand_does_not_block(ctx):
    assert cli.main(["anything"], stdin(), ctx)[0] == 1
    assert cli.main([], stdin(), ctx)[0] == 1


def test_model_without_change_writes_nothing(ctx):
    entry = json.dumps({"session_id": "s1", "tool_input": {"subagent_type": "x", "model": "opus", "prompt": "p"}})
    assert cli.main(["model"], entry, ctx) == (0, "")


def run_cmd(home, *args, entry=""):
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run([sys.executable, str(PACKAGE), *args], input=entry, capture_output=True, text=True, env=env, timeout=20)


def test_real_run_of_dir_without_key(tmp_path):
    finished = run_cmd(tmp_path, "router", entry=stdin())
    assert (finished.returncode, finished.stdout) == (0, "")


def test_real_model_and_loop_exit_0_even_without_key(tmp_path):
    for hook in ("model", "loop"):
        finished = run_cmd(tmp_path, hook, entry=json.dumps({"session_id": "s", "tool_name": "Bash", "tool_input": {}}))
        assert (finished.returncode, finished.stdout) == (0, "")


def test_non_utf8_stdin_does_not_crash(tmp_path):
    env = {**os.environ, "HOME": str(tmp_path), "PYTHONIOENCODING": "utf-8:strict"}
    for hook, expected in (("model", 0), ("loop", 0), ("router", 0)):
        finished = subprocess.run([sys.executable, str(PACKAGE), hook], input=b"\xff\xfe{", capture_output=True, env=env, timeout=20)
        assert (finished.returncode, finished.stdout, finished.stderr) == (expected, b"", b"")

