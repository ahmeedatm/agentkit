"""Hosts: normalized v2 entry, host response, and each converted script on a fake Grok payload (camelCase)
and on a v2 payload. Native Claude payloads are covered by each script's existing tests.

Grok has no adapter in the source (it comes with the Grok output): the test adapter is written here, in a
fake plugin root (AGENTKIT_ROOT) that takes the real adapters and `models.json`.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import host  # noqa: E402

GROK = {
    "schema": 1, "name": "grok", "detection": {"env": ["GROK_HOOK_EVENT"], "default": False}, "model_column": "grok",
    "tools": {"shell": ["run_terminal_command"], "edition": ["search_replace", "write"], "reading": ["read_file"],
               "subagent": ["spawn_subagent"], "task": ["todo_write"], "question": ["ask_user_question"]},
    "never_denied": ["todo_write", "ask_user_question"],
    "events": {"session_start": "SessionStart", "prompt": "UserPromptSubmit", "before_tool": "PreToolUse",
                   "after_tool": "PostToolUse", "stop": "Stop"},
    "entry": {"session": ["sessionId", "session_id"], "folder": ["cwd"], "command": ["toolInput.command"],
               "path": ["toolInput.file_path"], "old": ["toolInput.old_string"], "new": ["toolInput.new_string"],
               "content": ["toolInput.content"], "subagent": ["subagentType"], "stop_in_progress": ["stopHookActive"],
               "end_of_turn": ["reason=end_turn"], "response": ["toolResult"], "prompt": ["prompt"],
               "tasks": ["toolInput.todos"], "merge": ["toolInput.merge"], "tool": ["toolName"],
               "event": ["hookEventName"]},
    "output": {"deny": {"decision": "deny", "reason": "{reason}"}, "block_stop": {"decision": "block", "reason": "{reason}"},
               "note": {"hookSpecificOutput": {"hookEventName": "{event}", "additionalContext": "{note}"}}},
    "session_variables": {"interactive": None, "headless": None},
    "instructions": {"load_tasks": "", "create_tasks": "`todo_write` (merge=false to rewrite the list)",
                  "tasks_update": "`todo_write` (merge=true, id + status)",
                  "tasks_block": "\"[blocked: reason]\" prefix in the title"},
    "forbidden_signatures": [],
}


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    """Fake plugin root: real adapters + models.json (grok column added) + test grok.json."""
    r = tmp_path_factory.mktemp("root")
    shutil.copytree(HERE.parent / "adapters", r / "adapters")
    (r / "adapters" / "grok.json").write_text(json.dumps(GROK), encoding="utf-8")
    models = json.loads((HERE.parent / "models.json").read_text(encoding="utf-8"))
    models["columns"]["grok"] = {"fast": None, "medium": "grok-test-medium", "strong": None}
    (r / "models.json").write_text(json.dumps(models), encoding="utf-8")
    return r


@pytest.fixture
def env_grok(root, tmp_path):
    return {"AGENTKIT_ROOT": str(root), "AGENTKIT_HOST": "grok", "HOME": str(tmp_path), "PATH": "",
            "XDG_STATE_HOME": str(tmp_path / "state"), "CLAUDE_CONFIG_DIR": str(tmp_path)}


@pytest.fixture
def env_claude(tmp_path):
    return {"HOME": str(tmp_path), "PATH": "", "XDG_STATE_HOME": str(tmp_path / "state"), "CLAUDE_CONFIG_DIR": str(tmp_path)}


def run_cmd(script, payload, env, *args):
    r = subprocess.run([sys.executable, str(HERE / script), *args], input=json.dumps(payload), capture_output=True,
                       text=True, env=env, cwd=env["HOME"])
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else None


def open_task(tmp_path, ident="g1"):
    d = tmp_path / "tasks" / ident
    d.mkdir(parents=True, exist_ok=True)
    (d / "1.json").write_text(json.dumps({"id": "1", "subject": "To do", "status": "pending"}), encoding="utf-8")


# --- the library

def test_native_claude_payload_normalized():
    n = host.read(json.dumps({"hook_event_name": "PreToolUse", "session_id": "s", "cwd": "/w", "agent_id": "a",
                              "tool_name": "Bash", "tool_input": {"command": "ls", "run_in_background": True}}))
    assert (n["v"], n["host"], n["event"], n["family"], n["command"]) == (2, "claude", "before_tool", "shell", "ls")
    assert (n["session"], n["folder"], n["subagent"], n["background"]) == ("s", "/w", True, True)


def test_grok_camelcase_payload_is_normalized(root):
    env = {"AGENTKIT_ROOT": str(root), "AGENTKIT_HOST": "grok"}
    n = host.read(json.dumps({"hookEventName": "Stop", "sessionId": "g1", "stopHookActive": True, "reason": "end_turn",
                              "subagentType": "x", "toolName": "run_terminal_command", "toolInput": {"command": "ls"}}), env=env)
    assert (n["host"], n["event"], n["family"], n["command"], n["session"]) == ("grok", "stop", "shell", "ls", "g1")
    assert (n["stop_in_progress"], n["subagent"], n["end_of_turn"]) == (True, True, True)
    end = host.read(json.dumps({"hookEventName": "Stop", "reason": "session_end"}), env=env)
    assert end["end_of_turn"] is False


def test_v2_payload_is_taken_as_is():
    n = host.read(json.dumps({"v": 2, "host": "agy", "event": "before_tool", "family": "shell", "command": "ls"}))
    assert (n["payload"], n["host"], n["family"], n["command"], n["edits"]) == ("v2", "agy", "shell", "ls", [])


def test_payload_shape_decides_before_environment(root):
    base = {"AGENTKIT_ROOT": str(root)}
    claude = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}})
    grok = json.dumps({"hookEventName": "PreToolUse", "toolName": "run_terminal_command", "toolInput": {"command": "ls"}})
    for wanted in ("agy", "opencode", "grok"):   # a Claude session that inherits another tool's host stays Claude
        assert host.read(claude, env={**base, "AGENTKIT_HOST": wanted})["host"] == "claude"
    assert host.read(grok, env={**base, "GROK_HOOK_EVENT": "PreToolUse", "AGENTKIT_HOST": "agy"})["host"] == "grok"
    assert host.read(grok, env={**base, "AGENTKIT_HOST": "grok"})["family"] == "shell"
    assert host.read("{}", env={**base, "AGENTKIT_HOST": "agy"})["host"] == "agy"   # shape that says nothing: the environment decides


def test_host_detection(root):
    base = {"AGENTKIT_ROOT": str(root)}
    assert host.detect(base) == "claude"
    assert host.detect({**base, "GROK_HOOK_EVENT": "PreToolUse"}) == "grok"
    assert host.detect({**base, "GROK_HOOK_EVENT": "x", "AGENTKIT_HOST": "agy"}) == "agy"
    assert host.detect({**base, "AGENTKIT_HOST": "unknown"}) == "claude"


@pytest.mark.parametrize("inherited_host", ["agy", "opencode"])
def test_guards_deny_claude_payload_even_with_other_tool_host(env_claude, inherited_host):
    env = {**env_claude, "AGENTKIT_HOST": inherited_host}
    output = run_cmd("guard-bash.py", {"tool_name": "Bash", "tool_input": {"command": "pkill -f foo"}}, env)
    assert "PID" in output["hookSpecificOutput"]["permissionDecisionReason"]
    without_task = {"tool_name": "Bash", "session_id": "s7", "tool_input": {"command": "ls"}}
    assert "TaskCreate" in run_cmd("require-tasks.py", without_task, env)["hookSpecificOutput"]["permissionDecisionReason"]


@pytest.mark.parametrize("inherited_host", ["agy", "opencode"])
def test_stop_tasks_blocks_claude_payload_even_with_other_host(env_claude, tmp_path, inherited_host):
    open_task(tmp_path, "s1")
    output = run_cmd("stop-tasks.py", {"session_id": "s1", "hook_event_name": "Stop"}, {**env_claude, "AGENTKIT_HOST": inherited_host})
    assert output["decision"] == "block"


def test_without_adapters_a_guard_does_not_stay_silent(env_claude, tmp_path):
    env = {**env_claude, "AGENTKIT_ROOT": "/nonexistent"}
    output = run_cmd("guard-bash.py", {"tool_name": "Bash", "tool_input": {"command": "pkill -f foo"}}, env)
    assert "PID" in output["hookSpecificOutput"]["permissionDecisionReason"]
    sign = {"tool_name": "Bash", "tool_input": {"command": 'git commit -m "x\n\nCo-Authored-By: ' + 'Claude <a@b.c>"'}}
    assert "signature" in run_cmd("guard-bash.py", sign, env)["hookSpecificOutput"]["permissionDecisionReason"]
    weak = {"tool_name": "Edit", "tool_input": {"file_path": "/x/test_a.py", "old_string": "assert 1\n", "new_string": "pass\n"}}
    assert "assertion" in run_cmd("guard-test-weaken.py", weak, env)["hookSpecificOutput"]["permissionDecisionReason"]


def test_from_source_tree_guards_read_real_adapters(env_claude):
    source = HERE.parents[1] / ".rulesync" / "extras" / "claude" / "hooks"
    if not source.is_dir():
        pytest.skip("no source tree")
    r = subprocess.run([sys.executable, str(source / "guard-bash.py")], capture_output=True, text=True, env=env_claude, cwd=env_claude["HOME"],
                       input=json.dumps({"tool_name": "Bash", "tool_input": {"command": "pkill -f foo"}}))
    assert "PID" in json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"], r.stderr
    code = "import sys; sys.path.insert(0, sys.argv[1]); import host; print(sorted(host.adapters()))"
    names = subprocess.run([sys.executable, "-c", code, str(source)], capture_output=True, text=True, env=env_claude).stdout
    assert "'opencode'" in names   # a real file, not the embedded adapter


def test_to_claude_keeps_opencode_response_as_is():
    raw = {"sessionID": "s", "tool": "bash", "args": {"command": "ls"}, "response": "text output"}
    assert host.to_claude(host.normalize(raw, "opencode", "after_tool"))["tool_response"] == "text output"
    raw["response"] = {"ok": 1}
    assert host.to_claude(host.normalize(raw, "opencode", "after_tool"))["tool_response"] == {"ok": 1}
    agy = {"conversationId": "c", "toolCall": {"name": "run_command", "args": {}}, "error": "boom"}   # agy: the error is wrapped
    assert host.to_claude(host.normalize(agy, "agy", "after_tool"))["tool_response"] == {"error": "boom"}


@pytest.mark.parametrize("text", ["", "not json", "[1, 2]", "null", '{"tool_input": 3, "tool_name": 4}'])
def test_unreadable_payload_never_raises(text):
    n = host.read(text)
    assert n["v"] == 2 and n["command"] == "" and n["edits"] == []
    assert host.respond({"decision": "deny", "reason": "x"}, None) == {}


def test_responds_according_to_host_and_payload(root):
    denial = {"decision": "deny", "reason": "no"}
    claude = host.read(json.dumps({"tool_name": "Bash", "tool_input": {"command": "x"}}))
    assert host.respond(denial, claude) == {"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "no"}}
    grok = host.read(json.dumps({"toolName": "run_terminal_command"}), env={"AGENTKIT_ROOT": str(root), "AGENTKIT_HOST": "grok"})
    assert host.respond(denial, grok, env={"AGENTKIT_ROOT": str(root)}) == {"decision": "deny", "reason": "no"}
    v2 = host.read(json.dumps({"v": 2, "host": "agy"}))
    assert host.respond(denial, v2)["decision"] == "deny" and host.respond(denial, v2)["v"] == 2
    assert host.respond({"decision": "allow"}, claude) == {}


def test_adapters_are_found_in_an_installed_copy(tmp_path):
    """Same layout as the installed plugin: hooks/ beside adapters/, including behind a link (stable path)."""
    copy = tmp_path / "cache" / "abc123"
    shutil.copytree(HERE, copy / "hooks", ignore=shutil.ignore_patterns("__pycache__", "test_*", "jev"))
    shutil.copytree(HERE.parent / "adapters", copy / "adapters")
    (tmp_path / "stable").symlink_to(copy)
    payload = {"tool_name": "Bash", "tool_input": {"command": "pkill -f node"}}
    for root in (copy, tmp_path / "stable"):
        r = subprocess.run([sys.executable, str(root / "hooks" / "guard-bash.py")], input=json.dumps(payload),
                           capture_output=True, text=True, env={"PATH": "", "HOME": str(tmp_path)})
        assert "PID" in json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"], (root, r.stderr)


# --- guard-bash

def test_guard_bash_denies_grok_payload(env_grok):
    output = run_cmd("guard-bash.py", {"toolName": "run_terminal_command", "toolInput": {"command": "git push --force origin x"},
                                      "sessionId": "g1"}, env_grok)
    assert output["decision"] == "deny" and "force-with-lease" in output["reason"]
    assert run_cmd("guard-bash.py", {"toolName": "run_terminal_command", "toolInput": {"command": "git status"}}, env_grok) is None
    assert run_cmd("guard-bash.py", {"toolName": "read_file", "toolInput": {"command": "git push --force"}}, env_grok) is None


def test_guard_bash_denies_other_tool_signature_on_grok_payload(env_grok):
    output = run_cmd("guard-bash.py", {"toolName": "run_terminal_command", "toolInput": {
        "command": 'git commit -m "x\n\nCo-Authored-By: Claude <a@b.c>"'}}, env_grok)
    assert "signature" in output["reason"]


def test_guard_bash_with_v2_payload(env_claude):
    payload = {"v": 2, "host": "opencode", "event": "before_tool", "family": "shell", "command": "killall node"}
    output = run_cmd("guard-bash.py", payload, env_claude)
    assert (output["v"], output["decision"]) == (2, "deny") and "PID" in output["reason"]
    assert run_cmd("guard-bash.py", {**payload, "command": "ls"}, env_claude) is None
    assert run_cmd("guard-bash.py", {**payload, "family": "reading"}, env_claude) is None


# --- guard-test-weaken

def test_guard_test_weaken_with_grok_payload(env_grok):
    removed = {"toolName": "search_replace", "toolInput": {"file_path": "/x/test_a.py", "old_string": "assert a == 1\n", "new_string": "pass\n"}}
    assert "assertion" in run_cmd("guard-test-weaken.py", removed, env_grok)["reason"]
    kept = {**removed, "toolInput": {**removed["toolInput"], "new_string": "assert a == 2\n"}}
    assert run_cmd("guard-test-weaken.py", kept, env_grok) is None


def test_guard_test_weaken_with_v2_payload(env_claude):
    payload = {"v": 2, "host": "agy", "event": "before_tool", "family": "edition", "path": "/x/test_a.py",
              "edits": [{"old": "assert a\n", "new": ""}, {"old": "x\n", "new": "y\n"}]}
    output = run_cmd("guard-test-weaken.py", payload, env_claude)
    assert output["decision"] == "deny" and "1 assertion(s) removed" in output["reason"]
    assert run_cmd("guard-test-weaken.py", {**payload, "path": "/x/a.py"}, env_claude) is None


def test_guard_test_weaken_grok_rewrite_counts_existing_file(env_grok, tmp_path):
    file = tmp_path / "test_b.py"
    file.write_text("def test_a():\n    assert 1\n", encoding="utf-8")
    output = run_cmd("guard-test-weaken.py", {"toolName": "write", "toolInput": {"file_path": str(file), "content": "def test_a():\n    pass\n"}}, env_grok)
    assert "assertion" in output["reason"]


# --- require-tasks

def test_require_tasks_denies_without_task_on_grok_payload(env_grok):
    output = run_cmd("require-tasks.py", {"toolName": "run_terminal_command", "sessionId": "g1", "toolInput": {"command": "ls"}}, env_grok)
    assert output["decision"] == "deny" and "todo_write" in output["reason"] and "ToolSearch" not in output["reason"]
    assert run_cmd("require-tasks.py", {"toolName": "ask_user_question", "sessionId": "g1"}, env_grok) is None


def test_require_tasks_denies_three_action_title_on_grok_payload(env_grok):
    todos = [{"id": "1", "content": "Fix a, test b, ship c", "status": "pending"}]
    output = run_cmd("require-tasks.py", {"toolName": "todo_write", "sessionId": "g1", "toolInput": {"todos": todos}}, env_grok)
    assert "3 actions" in output["reason"]
    assert run_cmd("require-tasks.py", {"toolName": "todo_write", "sessionId": "g1", "toolInput": {"todos": todos}}, env_grok) is None  # 2nd attempt


def test_require_tasks_on_v2_payload(env_claude):
    payload = {"v": 2, "host": "claude", "event": "before_tool", "session": "s9", "tool": "Bash", "family": "shell"}
    output = run_cmd("require-tasks.py", payload, env_claude)
    assert (output["v"], output["decision"]) == (2, "deny") and "TaskCreate" in output["reason"]
    assert run_cmd("require-tasks.py", {**payload, "subagent": True}, env_claude) is None


# --- task-reminder

def test_task_reminder_on_message_with_grok_payload(env_grok):
    output = run_cmd("task-reminder.py", {"hookEventName": "UserPromptSubmit", "sessionId": "g1", "prompt": "do x"}, env_grok)
    hso = output["hookSpecificOutput"]
    assert hso["hookEventName"] == "UserPromptSubmit" and "todo_write" in hso["additionalContext"]


def test_task_reminder_on_v2_payload(env_claude):
    output = run_cmd("task-reminder.py", {"v": 2, "host": "claude", "event": "prompt", "session": "s1"}, env_claude)
    assert (output["v"], output["decision"]) == (2, "allow") and "TaskCreate" in output["note"]


# --- stop-tasks

def test_stop_tasks_on_grok_payload(env_grok, tmp_path):
    open_task(tmp_path)
    end = {"hookEventName": "Stop", "sessionId": "g1", "stopHookActive": False, "reason": "end_turn"}
    output = run_cmd("stop-tasks.py", end, env_grok)
    assert output["decision"] == "block" and "#1 To do" in output["reason"] and "[blocked: reason]" in output["reason"]
    assert run_cmd("stop-tasks.py", {**end, "reason": "session_end"}, env_grok) is None   # end of session: no turn
    assert run_cmd("stop-tasks.py", {**end, "stopHookActive": True}, env_grok) is None
    assert run_cmd("stop-tasks.py", {**end, "subagentType": "x"}, env_grok) is None


def test_stop_tasks_on_v2_payload(env_claude, tmp_path):
    open_task(tmp_path, "s1")
    payload = {"v": 2, "host": "claude", "event": "stop", "session": "s1"}
    output = run_cmd("stop-tasks.py", payload, env_claude)
    assert (output["v"], output["decision"]) == (2, "block_stop") and "#1 To do" in output["reason"]
    assert run_cmd("stop-tasks.py", {**payload, "stop_in_progress": True}, env_claude) is None


# --- context (input: session and folder; output: the note)

def test_context_on_grok_and_v2_payload(env_grok, env_claude, tmp_path):
    grok = run_cmd("context.py", {"hookEventName": "SessionStart", "sessionId": "g1", "cwd": str(tmp_path)}, env_grok, "--chunk", "0")
    assert "Context:" in grok["hookSpecificOutput"]["additionalContext"]
    v2 = run_cmd("context.py", {"v": 2, "host": "agy", "event": "session_start", "session": "s", "folder": str(tmp_path)}, env_claude, "--chunk", "0")
    assert (v2["v"], v2["decision"]) == (2, "allow") and "Context:" in v2["note"]


# --- guard-unbounded-wait

def test_guard_unbounded_wait_on_grok_and_v2_payloads(env_grok, env_claude):
    loop = "while true; do sleep 1; done"
    output = run_cmd("guard-unbounded-wait.py", {"toolName": "run_terminal_command", "toolInput": {"command": loop}}, env_grok)
    assert output is None   # in the foreground: not watched
    v2 = {"v": 2, "host": "agy", "event": "before_tool", "family": "shell", "background": True, "command": loop}
    assert "maximum delay" in run_cmd("guard-unbounded-wait.py", v2, env_claude)["reason"]
    assert run_cmd("guard-unbounded-wait.py", {**v2, "command": "timeout 5 " + loop}, env_claude) is None


def test_guard_unbounded_wait_on_native_claude_payloads(env_claude):
    loop = "until curl -s localhost:8000; do sleep 2; done"
    bash = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": loop, "run_in_background": True}}
    out = run_cmd("guard-unbounded-wait.py", bash, env_claude)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    monitor = {"hook_event_name": "PreToolUse", "tool_name": "Monitor", "tool_input": {"command": loop}}
    assert run_cmd("guard-unbounded-wait.py", monitor, env_claude)["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert run_cmd("guard-unbounded-wait.py", {**bash, "tool_input": {"command": "ls", "run_in_background": True}}, env_claude) is None


def test_guard_unbounded_wait_denies_a_long_fixed_pause(env_claude):
    def denied(command, **extra):
        payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command, **extra}}
        out = run_cmd("guard-unbounded-wait.py", payload, env_claude)
        return out is not None and "Fixed pause" in out["hookSpecificOutput"]["permissionDecisionReason"]
    for command in ("sleep 60", "sleep 598; tail out.log", "sleep 10m && ls", "cd /tmp && sleep 120; ls",
                    "S=/tmp/x; sleep 90\nls $S", "# wait\nsleep 600", "set -e; export A=1; sleep 600",
                    "cd /a &&\n\n A=1 ;\n sleep 90", "sleep 300 & wait", "sleep 1d"):
        assert denied(command), command
    assert denied("sleep 300; ls", run_in_background=True)
    for command in ("sleep 45; curl -s localhost", "sleep 59", "sleep 0.5", "echo sleep 600", "ssh host 'sleep 90; ls'",
                    "wait-until.sh --timeout 300 --interval 60 -- ls", "for i in 1 2; do ls && break; sleep 60; done",
                    "sleep 3600 & echo $!", "sleep 600 >/dev/null 2>&1 &", "nohup sh -c 'sleep 900; ls' &"):
        assert not denied(command), command
    start = time.monotonic()
    assert not denied("a=1\n\n\n" * 3000 + "ls")   # many blank lines: no exponential matching
    assert time.monotonic() - start < 5


def test_guard_unbounded_wait_wired_to_bash_and_monitor_in_hooks_json():
    hooks = json.loads((Path(__file__).resolve().parent / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    matchers = [g.get("matcher", "") for g in hooks["PreToolUse"] for h in g["hooks"] if "guard-unbounded-wait" in h["command"]]
    assert matchers and {"Bash", "Monitor"} <= set(matchers[0].split("|"))
