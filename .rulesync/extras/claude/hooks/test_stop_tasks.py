"""Tests of the Stop hook of the native task list."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("stop-tasks.py")


@pytest.fixture
def task_list(tmp_path):
    def write(tasks, ident="s1"):
        d = tmp_path / "tasks" / ident
        d.mkdir(parents=True, exist_ok=True)
        for i, t in enumerate(tasks, 1):
            (d / f"{i}.json").write_text(json.dumps({"id": str(i), **t}), encoding="utf-8")
    return write


def run_cmd(tmp_path, entry, **env):
    r = subprocess.run([sys.executable, str(HOOK)], input=entry if isinstance(entry, str) else json.dumps(entry),
                       capture_output=True, text=True, env={"CLAUDE_CONFIG_DIR": str(tmp_path), "PATH": "", **env})
    assert r.returncode == 0
    return r.stdout.strip()


def test_blocks_and_lists_open_tasks(tmp_path, task_list):
    task_list([{"subject": "A", "status": "completed"}, {"subject": "B", "status": "in_progress"},
           {"subject": "C", "status": "pending"}])
    output = json.loads(run_cmd(tmp_path, {"session_id": "s1"}))
    assert output["decision"] == "block"
    assert "#2 B" in output["reason"] and "#3 C" in output["reason"] and "A" not in output["reason"]


def test_passes_if_everything_is_done_or_blocked(tmp_path, task_list):
    task_list([{"subject": "A", "status": "completed"}, {"subject": "B", "status": "pending", "metadata": {"blocked": "2FA"}}])
    assert run_cmd(tmp_path, {"session_id": "s1"}) == ""


def test_reads_t3_list_by_its_id(tmp_path, task_list):
    task_list([{"subject": "A", "status": "pending"}], ident="mcp-thread-1")
    assert run_cmd(tmp_path, {"session_id": "s1"}, CLAUDE_CODE_TASK_LIST_ID="mcp:thread:1")


def test_passes_if_stop_hook_active_subagent_or_no_list(tmp_path, task_list):
    task_list([{"subject": "A", "status": "pending"}])
    assert run_cmd(tmp_path, {"session_id": "s1", "stop_hook_active": True}) == ""
    assert run_cmd(tmp_path, {"session_id": "s1", "agent_id": "a"}) == ""
    assert run_cmd(tmp_path, {"session_id": "other"}) == ""
    assert run_cmd(tmp_path, "not json") == ""
