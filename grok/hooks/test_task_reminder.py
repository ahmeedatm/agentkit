"""Tests of the hook that reminds about the native task list and displays it (Orca card)."""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).with_name("task-reminder.py")


def call(tmp_path, env=None, **entry):
    entry.setdefault("session_id", "s1")
    e = {"XDG_STATE_HOME": str(tmp_path / "state"), "CLAUDE_CONFIG_DIR": str(tmp_path), "PATH": "", **(env or {})}
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(entry), capture_output=True, text=True, env=e)
    assert r.returncode == 0
    return r.stdout.strip()


def task_list(tmp_path, tasks, ident="s1"):
    d = tmp_path / "tasks" / ident
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.json"):
        f.unlink()
    for i, t in enumerate(tasks, 1):
        (d / f"{i}.json").write_text(json.dumps({"id": str(i), **t}), encoding="utf-8")


def reminders(tmp_path, n, **entry):
    return [i for i in range(1, n + 1) if call(tmp_path, **entry)]


def context(output):
    return json.loads(output)["hookSpecificOutput"]


def open_list(tmp_path):
    task_list(tmp_path, [{"subject": "a", "status": "in_progress"}])


def test_unchanged_open_list_reminds_at_call_12_then_every_20(tmp_path):
    open_list(tmp_path)
    assert reminders(tmp_path, 35) == [12, 32]


def test_reminder_asks_for_a_taskupdate(tmp_path):
    open_list(tmp_path)
    for _ in range(11):
        call(tmp_path)
    ctx = context(call(tmp_path))
    assert ctx["hookEventName"] == "PostToolUse" and "TaskUpdate" in ctx["additionalContext"]
    assert "permissionDecision" not in ctx


def test_taskupdate_resets_counter_to_zero(tmp_path):
    open_list(tmp_path)
    for _ in range(8):
        call(tmp_path)
    call(tmp_path, tool_name="TaskUpdate")
    assert reminders(tmp_path, 11) == []


def test_no_open_task_no_midway_reminder(tmp_path):
    assert reminders(tmp_path, 15) == []
    task_list(tmp_path, [{"subject": "a", "status": "completed"}])
    assert reminders(tmp_path, 15) == []


def test_subagent_and_invalid_input_ignored(tmp_path):
    open_list(tmp_path)
    assert reminders(tmp_path, 14, agent_id="a1") == []
    r = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True,
                       env={"XDG_STATE_HOME": str(tmp_path), "PATH": ""})
    assert r.returncode == 0 and r.stdout == ""


def test_user_message_without_open_task_reminds_before_first_tool(tmp_path):
    ctx = context(call(tmp_path, hook_event_name="UserPromptSubmit", prompt="do x"))
    assert ctx["hookEventName"] == "UserPromptSubmit" and "TaskCreate" in ctx["additionalContext"]
    assert "2 steps" not in ctx["additionalContext"] and "ignore" not in ctx["additionalContext"]


def test_user_message_with_open_task_is_silent(tmp_path):
    task_list(tmp_path, [{"subject": "a", "status": "in_progress"}])
    assert call(tmp_path, hook_event_name="UserPromptSubmit", prompt="do x") == ""


def test_user_message_does_not_count_as_a_tool(tmp_path):
    open_list(tmp_path)
    for _ in range(11):
        call(tmp_path, hook_event_name="UserPromptSubmit", prompt="x")
    assert reminders(tmp_path, 12) == [12]


def test_user_message_sets_the_request_marker(tmp_path):
    call(tmp_path, hook_event_name="UserPromptSubmit", prompt="x")
    assert float((tmp_path / "state" / "agentkit" / "tasks" / "s1.landmark").read_text()) > 0


def test_headless_session_is_ignored(tmp_path):
    open_list(tmp_path)
    assert reminders(tmp_path, 14, env={"CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}) == []


def card(tmp_path, **entry):
    """Runs the hook under Orca with a fake `orca`; returns what the card received (empty: nothing set)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    trace = tmp_path / "orca.log"
    fake = bin_dir / "orca"
    fake.write_text(f'#!/bin/sh\necho "$@" >> "{trace}"\necho "{{}}"\n', encoding="utf-8")
    fake.chmod(0o755)
    env = {"ORCA_WORKTREE_ID": "w1", "PATH": f"{bin_dir}:/usr/bin:/bin", **entry.pop("env", {})}
    assert call(tmp_path, env=env, **entry) == ""
    return trace.read_text(encoding="utf-8") if trace.exists() else ""


def test_orca_sets_counter_only_when_it_changes(tmp_path):
    task_list(tmp_path, [{"subject": "a", "status": "completed"}, {"subject": "b", "status": "pending"},
                     {"subject": "c", "status": "pending"}])
    assert "--comment [2/3] b" in card(tmp_path, tool_name="TaskUpdate")
    before = card(tmp_path, tool_name="TaskUpdate")
    task_list(tmp_path, [{"subject": "a", "status": "completed"}, {"subject": "b", "status": "in_progress"},
                     {"subject": "c", "status": "pending"}])
    assert card(tmp_path, tool_name="TaskUpdate") == before  # in_progress: same counter, no new call


def test_orca_finished_list(tmp_path):
    task_list(tmp_path, [{"subject": "a", "status": "completed"}])
    assert "[1/1] done" in card(tmp_path, tool_name="TaskUpdate")


def test_orca_reads_the_list_by_its_id(tmp_path):
    task_list(tmp_path, [{"subject": "a", "status": "pending"}], ident="mcp-x")
    trace = card(tmp_path, tool_name="TaskCreate", env={"CLAUDE_CODE_TASK_LIST_ID": "mcp:x"})
    assert "[1/1]" in trace


def test_orca_puts_counter_on_card(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    trace = tmp_path / "orca.log"
    fake = bin_dir / "orca"
    fake.write_text(f'#!/bin/sh\necho "$@" >> "{trace}"\necho "{{}}"\n', encoding="utf-8")
    fake.chmod(0o755)
    task_list(tmp_path, [{"subject": "a", "status": "pending"}])
    env = {"ORCA_WORKTREE_ID": "w1", "PATH": f"{bin_dir}:/usr/bin:/bin"}
    assert call(tmp_path, tool_name="TaskCreate", env=env) == ""
    assert "--comment [1/1] a" in trace.read_text(encoding="utf-8")


def test_only_a_blocked_task_left_counter_says_so(tmp_path):
    task_list(tmp_path, [{"subject": "a", "status": "completed"}, {"subject": "b", "status": "pending",
                                                               "metadata": {"blocked": "2FA"}}])
    assert "[2/2]" in card(tmp_path, tool_name="TaskUpdate")
    import importlib.util
    spec = importlib.util.spec_from_file_location("native_list", HOOK.with_name("native_list.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.counter([{"status": "completed"}, {"status": "pending", "subject": "b", "metadata": {"blocked": "x"}}]) \
        == "[2/2] blocked: b"


def test_empty_list_with_nothing_announced_is_silent(tmp_path):
    assert card(tmp_path, tool_name="TaskUpdate") == ""


def test_reminder_asks_to_split_the_current_task(tmp_path):
    task_list(tmp_path, [{"subject": "a", "status": "in_progress"}])
    for _ in range(11):
        call(tmp_path)
    text = context(call(tmp_path))["additionalContext"]
    assert "sub-steps" in text and "3.1" in text
