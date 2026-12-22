"""Neutral task log (task_log) and its readers: task-reminder feeds it, require-tasks and stop-tasks read it.

Grok has no adapter in the source (lot E): the trial adapter is written here, in a fake plugin root
(AGENTKIT_ROOT) that reuses the real adapters.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import task_log as j  # noqa: E402

GROK = {
    "schema": 1, "name": "grok", "detection": {"env": ["GROK_HOOK_EVENT"], "default": False}, "model_column": "grok",
    "tools": {"shell": ["run_terminal_command"], "task": ["todo_write"]},
    "never_denied": ["todo_write"],
    "events": {"prompt": "UserPromptSubmit", "before_tool": "PreToolUse", "after_tool": "PostToolUse", "stop": "Stop"},
    "entry": {"session": ["sessionId"], "command": ["toolInput.command"], "subagent": ["subagentType"],
               "stop_in_progress": ["stopHookActive"], "end_of_turn": ["reason=end_turn"], "response": ["toolResult"],
               "prompt": ["prompt"], "tasks": ["toolInput.todos"], "merge": ["toolInput.merge"], "tool": ["toolName"],
               "event": ["hookEventName"]},
    "output": {"deny": {"decision": "deny", "reason": "{reason}"}, "block_stop": {"decision": "block", "reason": "{reason}"},
               "note": {"hookSpecificOutput": {"hookEventName": "{event}", "additionalContext": "{note}"}}},
    "session_variables": {"interactive": None, "headless": None},
    "instructions": {"create_tasks": "`todo_write`", "tasks_update": "`todo_write`", "tasks_block": "title [blocked: reason]"},
    "forbidden_signatures": [],
}


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    monkeypatch.delenv("CLAUDE_CODE_TASK_LIST_ID", raising=False)
    return tmp_path


def todo(*elements, merge=None, host="grok"):
    """Normalized entry of a list call: element = (id, title, state)."""
    return {"v": 2, "host": host, "family": "task", "merge": merge,
            "tasks": [{"id": i, "title": t, "state": e} for i, t, e in elements]}


def summary(session="s"):
    return [(t["id"], t["subject"], t["status"], t.get("blocked", "")) for t in j.load(session)]


# --- list: todo_write merge (Grok)

def test_default_merge_updates_by_id_only():
    assert j.apply_event("s", todo(("1", "Reader", "to_do"), ("2", "Write", "to_do"), merge=False))
    j.apply_event("s", todo(("1", "", "done")))                 # id + status only: the title stays
    j.apply_event("s", todo(("3", "Deliver", "active_now")))      # unknown id: added
    assert summary() == [("1", "Reader", "completed", ""), ("2", "Write", "pending", ""), ("3", "Deliver", "in_progress", "")]


def test_non_merge_send_with_known_untitled_ids_is_promoted_to_merge():
    j.apply_event("s", todo(("1", "Reader", "to_do"), ("2", "Write", "to_do"), merge=False))
    j.apply_event("s", todo(("2", "", "done"), merge=False))   # without the promotion, the list would shrink to one task
    assert summary() == [("1", "Reader", "pending", ""), ("2", "Write", "completed", "")]


def test_merge_false_replaces_whole_list():
    j.apply_event("s", todo(("1", "Reader", "to_do"), ("2", "Write", "to_do"), merge=False))
    j.apply_event("s", todo(("9", "Other", "active_now"), merge=False))   # a title: no promotion
    assert summary() == [("9", "Other", "in_progress", "")]


def test_opencode_adapter_list_replaces_and_ids_are_ranks(state):
    j.apply_event("s", todo(("", "Reader", "to_do"), ("", "Write", "active_now"), host="opencode"))
    j.apply_event("s", todo(("", "Reader", "done"), ("", "Write", "active_now"), ("", "Deliver", "to_do"), host="opencode"))
    assert summary() == [("1", "Reader", "completed", ""), ("2", "Write", "in_progress", ""), ("3", "Deliver", "pending", "")]


def test_call_repeating_an_id_is_ignored():
    j.apply_event("s", todo(("1", "Reader", "to_do")))
    assert not j.apply_event("s", todo(("1", "a", "done"), ("1", "b", "done")))
    assert summary() == [("1", "Reader", "pending", "")]


def test_blocked_title_sets_blocked_field_and_clears_without_marker():
    # "[bloquée: ...]" is the French form of the marker: user input
    j.apply_event("s", todo(("1", "Deploy [blocked: waiting for the key]", "active_now"), ("2", "[bloquée: review] Proofread", "to_do")))
    assert summary() == [("1", "Deploy", "in_progress", "waiting for the key"), ("2", "Proofread", "pending", "review")]
    tasks = j.load("s")
    assert not any(j.is_open(t) for t in tasks) and j.counter(tasks) == "[1/2] blocked: Deploy"
    j.apply_event("s", todo(("1", "Deploy", "active_now")))
    assert summary()[0][3] == "" and j.is_open(j.load("s")[0])


# --- call: one task per call (the host's native tools)

def call(args, response=None, host="claude"):
    return {"v": 2, "host": host, "family": "task", "args": args, "response": response, "tasks": []}


def test_create_update_block_and_delete_calls():
    j.apply_event("s", call({"subject": "Reader"}, "Task #1 created"))
    j.apply_event("s", call({"subject": "Write"}))                     # response without id: next number
    j.apply_event("s", call({"taskId": "2", "status": "in_progress"}))
    j.apply_event("s", call({"taskId": "1", "metadata": {"blocked": "waiting"}}))
    assert summary() == [("1", "Reader", "pending", "waiting"), ("2", "Write", "in_progress", "")]
    j.apply_event("s", call({"taskId": "1", "metadata": {"blocked": ""}, "subject": "Read fast"}))
    j.apply_event("s", call({"taskId": "2", "status": "deleted"}))
    assert summary() == [("1", "Read fast", "pending", "")]
    assert not j.apply_event("s", call({"status": "completed"}))        # neither id nor title: nothing to record


def test_call_on_task_older_than_log_adds_a_substitute():
    j.apply_event("s", call({"taskId": "7", "status": "completed"}))
    assert summary() == [("7", "task 7", "completed", "")]


# --- concurrent calls

def test_concurrent_calls_lose_no_task(state):
    code = ("import sys; sys.path.insert(0, %r); import task_log as j; "
            "j.apply_event('s', {'v': 2, 'host': 'claude', 'family': 'task', 'args': {'subject': 'T' + sys.argv[1]}})" % str(HERE))
    procs = [subprocess.Popen([sys.executable, "-c", code, str(i)], env=os.environ.copy()) for i in range(12)]
    assert [p.wait() for p in procs] == [0] * 12
    tasks = j.load("s")
    assert sorted(t["subject"] for t in tasks) == sorted(f"T{i}" for i in range(12))
    assert len({t["id"] for t in tasks}) == 12


# --- reading: native list first, then the log

def test_read_prefers_native_list_and_falls_back_to_log(state):
    j.apply_event("s", todo(("1", "From the log", "to_do")))
    assert [t["subject"] for t in j.read("s")] == ["From the log"]
    d = state / "tasks" / "s"
    d.mkdir(parents=True)
    (d / "1.json").write_text(json.dumps({"id": "1", "subject": "Native", "status": "pending"}), encoding="utf-8")
    assert [t["subject"] for t in j.read("s")] == ["Native"]
    assert j.last_change("s") >= j.file("s").stat().st_mtime
    assert j.last_change("unknown") == 0.0


# --- the three hooks on a session without a native list (Grok)

@pytest.fixture
def env_grok(tmp_path):
    root = tmp_path / "root"
    shutil.copytree(HERE.parent / "adapters", root / "adapters")
    (root / "adapters" / "grok.json").write_text(json.dumps(GROK), encoding="utf-8")
    return {"AGENTKIT_ROOT": str(root), "AGENTKIT_HOST": "grok", "HOME": str(tmp_path), "PATH": "",
            "XDG_STATE_HOME": str(tmp_path / "state"), "CLAUDE_CONFIG_DIR": str(tmp_path)}


def run_cmd(script, payload, env):
    r = subprocess.run([sys.executable, str(HERE / script)], input=json.dumps(payload), capture_output=True, text=True, env=env, cwd=env["HOME"])
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else None


def write(todos, env, merge=None):
    payload = {"toolName": "todo_write", "sessionId": "g1", "hookEventName": "PostToolUse", "toolResult": "ok",
              "toolInput": {"todos": todos, **({} if merge is None else {"merge": merge})}}
    run_cmd("task-reminder.py", payload, env)


def test_todo_write_calls_then_stop_blocked_by_open_task(env_grok):
    write([{"id": "1", "content": "Reader", "status": "pending"}, {"id": "2", "content": "Write", "status": "pending"}], env_grok, merge=False)
    write([{"id": "1", "status": "completed"}], env_grok)
    write([{"id": "2", "status": "in_progress"}, {"id": "3", "content": "Ship [blocked: review]", "status": "pending"}], env_grok)
    end = {"hookEventName": "Stop", "sessionId": "g1", "stopHookActive": False, "reason": "end_turn"}
    output = run_cmd("stop-tasks.py", end, env_grok)
    assert output["decision"] == "block" and "#2 Write" in output["reason"]
    assert "#1" not in output["reason"] and "#3" not in output["reason"]   # done, blocked
    write([{"id": "2", "status": "completed"}], env_grok)
    assert run_cmd("stop-tasks.py", end, env_grok) is None


def test_require_tasks_reads_log_and_checks_only_new_titles(env_grok):
    long = "Fix a, test b and deliver c"
    write([{"id": "1", "content": long, "status": "in_progress"}], env_grok, merge=False)   # recorded without going through the check
    shell = {"toolName": "run_terminal_command", "sessionId": "g1", "toolInput": {"command": "ls"}}
    assert run_cmd("require-tasks.py", shell, env_grok) is None     # open task in the log
    resend = {"toolName": "todo_write", "sessionId": "g1", "toolInput": {"todos": [{"id": "1", "content": long, "status": "completed"}]}}
    assert run_cmd("require-tasks.py", resend, env_grok) is None    # unchanged title: no denial
    new_title = {**resend, "toolInput": {"todos": [{"id": "2", "content": "Proofread x, fix y and test z", "status": "pending"}]}}
    assert "3 actions" in run_cmd("require-tasks.py", new_title, env_grok)["reason"]
    mark = {**resend, "toolInput": {"todos": [{"id": "4", "content": "Wait [blocked: a, b and c]", "status": "pending"}]}}
    assert run_cmd("require-tasks.py", mark, env_grok) is None    # the blocking reason is not a title


def test_adapter_without_task_tool_denies_nothing(env_grok, tmp_path):
    without = {**GROK, "name": "without", "tasks": False, "never_denied": []}
    root = Path(env_grok["AGENTKIT_ROOT"])
    (root / "adapters" / "without.json").write_text(json.dumps(without), encoding="utf-8")
    env = {**env_grok, "AGENTKIT_HOST": "without"}
    shell = {"toolName": "run_terminal_command", "sessionId": "g2", "toolInput": {"command": "ls"}}
    assert run_cmd("require-tasks.py", shell, env_grok)["decision"] == "deny"   # same payload, adapter with a task tool
    assert run_cmd("require-tasks.py", shell, env) is None
    assert run_cmd("task-reminder.py", {"hookEventName": "UserPromptSubmit", "sessionId": "g2", "prompt": "x"}, env) is None
