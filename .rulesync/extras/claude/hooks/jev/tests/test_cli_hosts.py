"""The hooks' entry point on a made-up Grok payload (camelCase) and on a v2 payload; the native Claude payload
is covered by test_cli.py and each hook's tests. The trial Grok adapter lives in this test (no
grok.json in the source)."""
import json
import shutil
from pathlib import Path

import pytest
from fakes import Network, payload, choice

from jev import cli
from jev.context import Context

HOOKS = Path(__file__).resolve().parents[2]
WT = "/Users/test/orca/workspaces/proj/feat-proj-nas"
RM = f"orca worktree rm --worktree path:{WT} --json"
GROK = {
    "schema": 1, "name": "grok", "detection": {"env": [], "default": False}, "model_column": "grok",
    "tools": {"shell": ["run_terminal_command"], "subagent": ["spawn_subagent"]},
    "events": {"prompt": "UserPromptSubmit", "before_tool": "PreToolUse", "after_tool": "PostToolUse"},
    "entry": {"session": ["sessionId"], "folder": ["cwd"], "command": ["toolInput.command"], "prompt": ["prompt"],
               "tool": ["toolName"], "event": ["hookEventName"]},
    "output": {"deny": {"decision": "deny", "reason": "{reason}"},
               "note": {"hookSpecificOutput": {"hookEventName": "{event}", "additionalContext": "{note}"}}},
}


@pytest.fixture(autouse=True)
def grok(monkeypatch, tmp_path):
    root = tmp_path / "root"
    shutil.copytree(HOOKS.parent / "adapters", root / "adapters")
    (root / "adapters" / "grok.json").write_text(json.dumps(GROK), encoding="utf-8")
    monkeypatch.setenv("AGENTKIT_ROOT", str(root))
    monkeypatch.setenv("AGENTKIT_HOST", "grok")
    monkeypatch.setenv("ORCA_CLI_COMMAND", "orca")
    monkeypatch.delenv("CLAUDE_CODE_ENTRYPOINT", raising=False)
    monkeypatch.delenv("TERM_PROGRAM", raising=False)


def test_branch_denies_on_grok_payload(tmp_path):
    entry = {"sessionId": "s1", "hookEventName": "PreToolUse", "toolName": "run_terminal_command", "cwd": WT,
              "toolInput": {"command": RM}}
    code, output = cli.main(["branch"], json.dumps(entry), Context(folder=tmp_path))
    assert code == 0 and json.loads(output)["decision"] == "deny"
    other = {**entry, "toolName": "spawn_subagent"}
    assert cli.main(["branch"], json.dumps(other), Context(folder=tmp_path)) == (0, "")


def test_branch_denies_on_v2_payload(tmp_path, monkeypatch):
    monkeypatch.delenv("AGENTKIT_HOST")
    entry = {"v": 2, "host": "agy", "event": "before_tool", "session": "s1", "folder": WT, "tool": "run_command",
              "family": "shell", "command": RM}
    code, output = cli.main(["branch"], json.dumps(entry), Context(folder=tmp_path))
    output = json.loads(output)
    assert code == 0 and (output["v"], output["decision"]) == (2, "deny") and "worktree" in output["reason"]


def test_router_notes_on_grok_and_v2_payloads(tmp_path):
    ctx = Context(folder=tmp_path, open_url=Network(payload(choice("route", "workflow deliver", 0.9, ["other"]))), clock=lambda: 0.0)
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("secret-key-123")
    grok = {"sessionId": "s1", "hookEventName": "UserPromptSubmit", "prompt": "the build is crashing"}
    note = json.loads(cli.main(["router"], json.dumps(grok), ctx)[1])
    assert note["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert note["hookSpecificOutput"]["additionalContext"]
    v2 = {"v": 2, "host": "agy", "event": "prompt", "session": "s1", "prompt": "the build is crashing"}
    note2 = json.loads(cli.main(["router"], json.dumps(v2), ctx)[1])
    assert (note2["v"], note2["decision"]) == (2, "allow") and note2["note"]


def test_branch_denies_claude_payload_even_with_another_tool_host(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTKIT_HOST", "agy")
    entry = {"session_id": "s1", "hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": WT, "tool_input": {"command": RM}}
    code, output = cli.main(["branch"], json.dumps(entry), Context(folder=tmp_path))
    assert json.loads(output)["hookSpecificOutput"]["permissionDecision"] == "deny"
