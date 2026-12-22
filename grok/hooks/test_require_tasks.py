"""Tests of the PreToolUse hook that denies a tool while the request has no task."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

DIR = Path(__file__).parent
HOOK = DIR / "require-tasks.py"
REMINDER = DIR / "task-reminder.py"


def run_cmd(script, tmp_path, env=None, **entry):
    entry.setdefault("session_id", "s1")
    e = {"XDG_STATE_HOME": str(tmp_path / "state"), "CLAUDE_CONFIG_DIR": str(tmp_path), "PATH": "", **(env or {})}
    r = subprocess.run([sys.executable, str(script)], input=json.dumps(entry), capture_output=True, text=True, env=e)
    assert r.returncode == 0
    return r.stdout.strip()


def tool(tmp_path, name="Bash", **kw):
    return run_cmd(HOOK, tmp_path, hook_event_name="PreToolUse", tool_name=name, **kw)


def message(tmp_path, **kw):
    return run_cmd(REMINDER, tmp_path, hook_event_name="UserPromptSubmit", prompt="do x", **kw)


def task_list(tmp_path, tasks, ident="s1"):
    d = tmp_path / "tasks" / ident
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.json"):
        f.unlink()
    for i, t in enumerate(tasks, 1):
        (d / f"{i}.json").write_text(json.dumps({"id": str(i), **t}), encoding="utf-8")


def denied(output):
    if not output:
        return False
    sp = json.loads(output)["hookSpecificOutput"]
    assert sp["hookEventName"] == "PreToolUse" and sp["permissionDecision"] == "deny"
    assert "select:TaskCreate,TaskUpdate" in sp["permissionDecisionReason"]
    return True


def test_denial_without_task_explains_what_to_do(tmp_path):
    message(tmp_path)
    assert denied(tool(tmp_path))


def test_open_task_lets_through(tmp_path):
    message(tmp_path)
    task_list(tmp_path, [{"subject": "a", "status": "in_progress"}])
    assert tool(tmp_path) == ""


def test_tools_never_denied(tmp_path):
    message(tmp_path)
    for name in ["ToolSearch", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskStop", "AskUserQuestion",
                "Skill", "EndConversation"]:
        assert tool(tmp_path, name) == "", name
    assert denied(tool(tmp_path, "Read"))


def test_subagent_is_exempt(tmp_path):
    message(tmp_path)
    assert tool(tmp_path, agent_id="a1") == ""


def test_headless_session_exempt_but_not_cli_nor_orca(tmp_path):
    message(tmp_path)
    for ep in ["sdk-cli", "sdk-ts", "sdk-py"]:
        assert tool(tmp_path, env={"CLAUDE_CODE_ENTRYPOINT": ep}) == "", ep
    for ep in ["cli", "orca", ""]:
        assert denied(tool(tmp_path, env={"CLAUDE_CODE_ENTRYPOINT": ep})), ep


def test_kill_switch_variable_and_file(tmp_path):
    message(tmp_path)
    assert tool(tmp_path, env={"AGENTKIT_TASKS_FREE": "1"}) == ""
    assert denied(tool(tmp_path))
    (tmp_path / "state" / "agentkit" / "tasks" / "free").touch()
    assert tool(tmp_path) == ""


def test_denial_cap_per_request_then_lets_through(tmp_path):
    message(tmp_path)
    responses = [denied(tool(tmp_path)) for _ in range(14)]
    assert responses == [True] * 10 + [False] * 4
    time.sleep(0.01)
    message(tmp_path)  # new request: the counter restarts
    assert denied(tool(tmp_path))


def test_task_opened_and_closed_in_request_lets_last_calls_pass(tmp_path):
    message(tmp_path)
    assert denied(tool(tmp_path))
    time.sleep(0.02)
    task_list(tmp_path, [{"subject": "a", "status": "completed"}])  # created then closed since the message
    assert tool(tmp_path) == ""


def test_new_message_after_closed_request_requires_task(tmp_path):
    message(tmp_path)
    time.sleep(0.02)
    task_list(tmp_path, [{"subject": "a", "status": "completed"}])
    assert tool(tmp_path) == ""
    time.sleep(0.02)
    message(tmp_path)
    assert denied(tool(tmp_path))
    time.sleep(0.02)
    task_list(tmp_path, [{"subject": "a", "status": "completed"}, {"subject": "b", "status": "pending"}])
    assert tool(tmp_path) == ""


def test_blocked_task_not_open_but_changed_since_message_passes(tmp_path):
    task_list(tmp_path, [{"subject": "a", "status": "pending", "metadata": {"blocked": "2FA"}}])
    time.sleep(0.02)
    message(tmp_path)
    assert denied(tool(tmp_path))


def test_fails_open(tmp_path):
    r = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True,
                       env={"XDG_STATE_HOME": str(tmp_path), "PATH": ""})
    assert r.returncode == 0 and r.stdout == ""
    assert tool(tmp_path, session_id="") == ""
    # unreadable state folder: lets through
    (tmp_path / "state").write_text("a file, not a folder", encoding="utf-8")
    assert tool(tmp_path) == ""


def test_parallel_call_batch_consumes_several_denials(tmp_path):
    message(tmp_path)
    e = {**os.environ, "XDG_STATE_HOME": str(tmp_path / "state"), "CLAUDE_CONFIG_DIR": str(tmp_path),
         "CLAUDE_CODE_ENTRYPOINT": "cli", "AGENTKIT_TASKS_FREE": ""}
    entry = json.dumps({"session_id": "s1", "tool_name": "Bash", "hook_event_name": "PreToolUse"})
    procs = [subprocess.Popen([sys.executable, str(HOOK)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, env=e) for _ in range(12)]
    outputs = [p.communicate(entry)[0].strip() for p in procs]
    assert sum(1 for s in outputs if s) == 10


# --- Granularity: denial of a title with 3 actions or more ---

TOO_MANY = "Fixes, tests, after screenshots, Orca tab, review, commit and push"


def title_denial(output):
    if not output:
        return None
    sp = json.loads(output)["hookSpecificOutput"]
    assert sp["permissionDecision"] == "deny"
    return sp["permissionDecisionReason"]


def title(tmp_path, subject, name="TaskCreate", **kw):
    return tool(tmp_path, name, tool_input={"subject": subject}, **kw)


def test_three_action_title_denied_with_parts_and_example(tmp_path):
    message(tmp_path)
    reason = title_denial(title(tmp_path, "Fix, test and commit"))
    assert reason and "3 actions" in reason
    assert '"Fix"' in reason and '"test"' in reason and '"commit"' in reason
    assert "3.1 Fix the gaps" in reason and "3.4 Commit and push" in reason
    assert "unchanged" in reason


def test_french_connectors_still_split_titles(tmp_path):
    message(tmp_path)
    # French user input
    assert "3 actions" in title_denial(title(tmp_path, "Corriger, tester et commiter"))


def test_seven_action_title_from_capture_is_denied(tmp_path):
    message(tmp_path)
    assert "7 actions" in title_denial(title(tmp_path, TOO_MANY))


def test_title_with_2_actions_accepted(tmp_path):
    message(tmp_path)
    assert title(tmp_path, "Check then install the plugin") == ""
    assert title(tmp_path, "Read the hook and test it") == ""


def test_parentheses_quotes_code_and_numbers_are_ignored(tmp_path):
    message(tmp_path)
    # « » quotes are user input (French quoting)
    for subject in ["Fix (the gaps, the tests, the screenshots)", "Rename « a, b, c »", 'Read "a, b, c"',
                  "Run `a, b, c`", "3.2 Run the tests", "3. Fix the Watch page"]:
        assert title(tmp_path, subject) == "", subject


def test_identical_resend_accepted_but_not_another_title(tmp_path):
    message(tmp_path)
    assert title_denial(title(tmp_path, "Delete the data, caches and settings"))
    assert title(tmp_path, "Delete the data, caches and settings") == ""
    assert title_denial(title(tmp_path, "Delete the data, caches, cookies and settings"))


def test_taskupdate_changing_the_title_is_denied(tmp_path):
    message(tmp_path)
    assert title_denial(title(tmp_path, TOO_MANY, name="TaskUpdate"))
    assert title(tmp_path, TOO_MANY, name="TaskUpdate") == ""


def test_taskupdate_without_title_never_denied(tmp_path):
    message(tmp_path)
    assert tool(tmp_path, "TaskUpdate", tool_input={"taskId": "1", "status": "in_progress"}) == ""
    assert tool(tmp_path, "TaskUpdate") == ""
    assert tool(tmp_path, "TaskCreate", tool_input={"description": "no title"}) == ""


def test_taskcreate_is_never_denied_for_missing_task(tmp_path):
    message(tmp_path)
    assert title(tmp_path, "Fix the Watch page") == ""


def test_too_long_title_in_another_tool_ignored(tmp_path):
    message(tmp_path)
    assert denied(tool(tmp_path, "Bash", tool_input={"subject": TOO_MANY}))


def test_title_exemptions_and_circuit_breaker(tmp_path):
    message(tmp_path)
    assert title(tmp_path, TOO_MANY, agent_id="a1") == ""
    for ep in ["sdk-cli", "sdk-ts", "sdk-py"]:
        assert title(tmp_path, TOO_MANY, env={"CLAUDE_CODE_ENTRYPOINT": ep}) == "", ep
    assert title(tmp_path, TOO_MANY, env={"AGENTKIT_TASKS_FREE": "1"}) == ""
    (tmp_path / "state" / "agentkit" / "tasks").mkdir(parents=True, exist_ok=True)
    (tmp_path / "state" / "agentkit" / "tasks" / "free").touch()
    assert title(tmp_path, TOO_MANY) == ""


def test_title_fails_open(tmp_path):
    message(tmp_path)
    assert title(tmp_path, TOO_MANY, session_id="") == ""
    assert tool(tmp_path, "TaskCreate", tool_input="not a dict") == ""
    assert tool(tmp_path, "TaskCreate", tool_input={"subject": 42}) == ""
    import shutil
    shutil.rmtree(tmp_path / "state")
    (tmp_path / "state").write_text("a file, not a folder", encoding="utf-8")
    assert title(tmp_path, TOO_MANY) == ""
