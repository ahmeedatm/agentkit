"""End-to-end hook bridge, on the manifest the installer writes: an OpenCode session driven by real OpenCode payloads
(todowrite, edit), the task log on disk, agy without a task hook."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "claude"
sys.path.insert(0, str(PLUGIN / "bin"))
import sync_lib  # noqa: E402

loader = importlib.machinery.SourceFileLoader("task_bridge", str(PLUGIN / "bin" / "agentkit-hook-bridge"))
spec = importlib.util.spec_from_loader(loader.name, loader)
bridge = importlib.util.module_from_spec(spec)
loader.exec_module(bridge)


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "native"))
    for v in ("AGENTKIT_HOST", "AGENTKIT_TASKS_FREE", "CLAUDE_CODE_TASK_LIST_ID", "CLAUDE_CODE_ENTRYPOINT"):
        monkeypatch.delenv(v, raising=False)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(sync_lib.build_hook_manifest(tmp_path / "native", [("agentkit", PLUGIN)])), encoding="utf-8")
    return path


def oc(event, tool, args, **more):
    return {"sessionID": "oc1", "cwd": "/tmp", "tool": tool, "args": args, **more}


def journal(tmp_path):
    f = tmp_path / "state" / "agentkit" / "tasks" / "oc1.json"
    return [(t["id"], t["subject"], t["status"]) for t in json.loads(f.read_text(encoding="utf-8"))["tasks"]] if f.is_file() else []


EDIT = oc("PreToolUse", "edit", {"filePath": "/tmp/x.py", "oldString": "a", "newString": "b"})


def test_opencode_edit_needs_no_task_and_a_list_is_logged(manifest, tmp_path):
    assert bridge.execute("opencode", "PreToolUse", manifest, EDIT) == {}
    several = oc("PreToolUse", "todowrite", {"todos": [{"content": "Fix a, test b, ship c", "status": "pending", "priority": "high"}]})
    assert "3 actions" in bridge.execute("opencode", "PreToolUse", manifest, several)["reason"]
    todos = [{"content": "Fix x", "status": "in_progress", "priority": "high"},
             {"content": "Test x", "status": "pending", "priority": "medium"}]
    call = oc("PostToolUse", "todowrite", {"todos": todos}, response="ok")
    assert bridge.execute("opencode", "PreToolUse", manifest, {**call, "response": None}) == {}   # one action per title: accepted
    bridge.execute("opencode", "PostToolUse", manifest, call)
    assert journal(tmp_path) == [("1", "Fix x", "in_progress"), ("2", "Test x", "pending")]
    # each send replaces the list (no id in OpenCode)
    bridge.execute("opencode", "PostToolUse", manifest, oc("PostToolUse", "todowrite", {"todos": [
        {"content": "Fix x", "status": "completed", "priority": "high"}]}, response="ok"))
    assert journal(tmp_path) == [("1", "Fix x", "completed")]


def test_stop_with_open_task_blocks_on_bridge_v2_payload(manifest, tmp_path):
    """The bridge has no stop event (OpenCode has none): the hook receives the normalized payload it would receive."""
    bridge.execute("opencode", "PostToolUse", manifest, oc("PostToolUse", "todowrite", {"todos": [
        {"content": "Deliver", "status": "in_progress", "priority": "high"}]}, response="ok"))
    payload = {"v": 2, "host": "opencode", "event": "stop", "session": "oc1"}
    r = subprocess.run([sys.executable, str(PLUGIN / "hooks" / "stop-tasks.py")], input=json.dumps(payload), capture_output=True, text=True)
    output = json.loads(r.stdout)
    assert output["decision"] == "block_stop" and "#1 Deliver" in output["reason"] and "todowrite" in output["reason"]


def test_agy_has_no_task_hook_and_other_guards_remain(manifest, tmp_path):
    edition = {"conversationId": "a1", "cwd": "/tmp", "toolCall": {"name": "edit_file", "args": {"Path": "/tmp/x.py", "Target": "a", "Replacement": "b"}}}
    assert bridge.execute("agy", "PreToolUse", manifest, edition) == {}   # no "without a task" denial
    push = {"conversationId": "a1", "cwd": "/tmp", "toolCall": {"name": "run_command", "args": {"CommandLine": "git push --" + "force origin x"}}}
    assert bridge.execute("agy", "PreToolUse", manifest, push).get("decision") == "deny"
