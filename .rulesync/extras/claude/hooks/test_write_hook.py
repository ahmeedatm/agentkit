"""Before and after write hooks: optional private script, never blocking."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("write-hook.py")


def run_cmd(user_config, moment, tool="Edit", path="/x/a.md"):
    entry = {"tool_name": tool, "tool_input": {"file_path": path, "command": "ls"}}
    env = dict(os.environ, AGENTKIT_CONFIG=str(user_config))
    r = subprocess.run([sys.executable, str(HOOK), moment], input=json.dumps(entry), capture_output=True, text=True, env=env)
    assert (r.returncode, r.stdout, r.stderr) == (0, "", "")


@pytest.fixture
def user_config(tmp_path):
    def install(moment, body):
        script = tmp_path / "bin" / ("%s-write" % moment)
        script.parent.mkdir(exist_ok=True)
        script.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
        script.chmod(0o755)
        return tmp_path
    return install


def test_before_hook_is_awaited_and_gets_the_path(user_config, tmp_path):
    p = user_config("before", 'sleep 0.3; echo "$1" > "%s/seen"' % tmp_path)
    run_cmd(p, "before")
    assert (tmp_path / "seen").read_text().strip() == "/x/a.md"


def test_after_runs_in_background(user_config, tmp_path):
    p = user_config("after", 'sleep 2; echo "$1" > "%s/seen"' % tmp_path)
    start = time.time()
    run_cmd(p, "after")
    assert time.time() - start < 1.8 and not (tmp_path / "seen").exists()
    limit = time.time() + 10
    while not (tmp_path / "seen").exists() and time.time() < limit:
        time.sleep(0.1)
    assert (tmp_path / "seen").exists()


def test_other_tool_missing_or_failing_script_does_nothing(user_config, tmp_path):
    p = user_config("before", 'echo x > "%s/seen"; echo noise; exit 1' % tmp_path)
    run_cmd(p, "before", tool="Bash")
    assert not (tmp_path / "seen").exists()
    run_cmd(p, "before")
    run_cmd(tmp_path / "absent", "before")
