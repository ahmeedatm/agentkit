"""Hook bridge and installer: agy and opencode adapter tables, v1 manifest (Claude payload) and v2 (normalized
payload), wait guard. Complements test_sync_config_cli.py, left as is."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "claude"
sys.path.insert(0, str(PLUGIN / "bin"))
import sync_lib  # noqa: E402


def load_module(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


bridge = load_module("host_bridge", PLUGIN / "bin" / "agentkit-hook-bridge")

PUSH = "git push --" + "force origin feat"   # the command guard-bash denies
AGY_PUSH = {"conversationId": "c1", "cwd": "/tmp", "toolCall": {"name": "run_command", "args": {"CommandLine": PUSH}}}
OC_PUSH = {"sessionID": "s1", "cwd": "/tmp", "tool": "bash", "args": {"command": PUSH}}
AGY_OK = {**AGY_PUSH, "toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}}


def manifest(tmp_path, version, **entry):
    guard = PLUGIN / "hooks" / "guard-bash.py"
    e = {"plugin": "agentkit", "plugin_root": str(PLUGIN), "event": "PreToolUse", "matcher": "Bash",
         "command": f'python3 "{guard}"', "timeout": 5}
    e.update(entry)
    path = tmp_path / f"manifest-v{version}-{len(list(tmp_path.iterdir()))}.json"
    path.write_text(json.dumps({"version": version, "hooks": [e]}), encoding="utf-8")
    return path


def test_agy_and_opencode_deny_alike_with_v1_and_v2_manifests(tmp_path):
    v1 = manifest(tmp_path, 1)
    v2 = manifest(tmp_path, 2, matcher="*", family=["shell"])   # the hook reads the normalized entry
    for path in (v1, v2):
        agy = bridge.execute("agy", "PreToolUse", path, AGY_PUSH)
        oc = bridge.execute("opencode", "PreToolUse", path, OC_PUSH)
        assert agy["decision"] == oc["decision"] == "deny", path
        assert "force-with-lease" in agy["reason"] and "force-with-lease" in oc["reason"], path
        assert bridge.execute("agy", "PreToolUse", path, AGY_OK) == {}, path


def test_v2_manifest_filters_by_family_and_keeps_claude_payload(tmp_path):
    other_family = manifest(tmp_path, 2, family=["edition"])
    assert bridge.execute("agy", "PreToolUse", other_family, AGY_PUSH) == {}
    claude = manifest(tmp_path, 2, payload="claude")   # entry of a Claude plugin (atm, qa): Claude payload, Claude matcher
    assert bridge.execute("opencode", "PreToolUse", claude, OC_PUSH)["decision"] == "deny"


def test_adapter_tables_give_back_previous_names():
    assert bridge.map_agy_tool("write_file", {"Path": "/a", "Content": "x"}) == ("Write", {"file_path": "/a", "content": "x"})
    assert bridge.map_agy_tool("invoke_subagent", {"TypeName": "t", "Role": "r", "Prompt": "p", "Model": "m"}) == (
        "Agent", {"subagent_type": "t", "description": "r", "prompt": "p", "model": "m"})
    assert bridge.map_opencode_tool("write", {"filePath": "/a", "content": "x"}) == ("Write", {"file_path": "/a", "content": "x"})
    assert bridge.map_opencode_tool("task", {"agent": "t", "description": "d", "task": "p"}) == (
        "Agent", {"subagent_type": "t", "description": "d", "prompt": "p", "model": ""})
    assert bridge.map_opencode_tool("unknown-tool", {"a": 1}) == ("unknown-tool", {"a": 1})


def test_sync_lib_reads_agy_tools_from_adapter():
    assert sync_lib.AGY_TOOLS["Bash"] == ["run_command", "manage_task"]
    assert sync_lib.AGY_TOOLS["MultiEdit"] == ["edit_file"] and sync_lib.AGY_TOOLS["Write"] == ["write_file"]
    assert sync_lib.AGY_TOOLS["LS"] == ["read_file"]
    assert sync_lib.ALL_AGY_TOOLS == ["read_file", "edit_file", "write_file", "run_command", "manage_task", "search_web"]
    text = sync_lib.adaptation(sync_lib.ADAPTATION_AGY, "agy", plugins="p", agents="a")
    assert "`invoke_subagent`" in text and "`Bash` → `run_command` + `manage_task`" in text
    assert "`task` / `subagent`" in sync_lib.adaptation(sync_lib.ADAPTATION_OPENCODE, "opencode", plugins="p", agents="a")


def test_wait_guard_comes_from_plugin(tmp_path):
    m = sync_lib.build_hook_manifest(tmp_path / ".claude", [("agentkit", PLUGIN)])
    guard = [h for h in m["hooks"] if "guard-unbounded-wait" in h["command"]]
    assert len(guard) == 1 and str(PLUGIN / "hooks") in guard[0]["command"] and guard[0]["plugin_root"] == str(PLUGIN)


def test_wait_guard_denies_background_on_agy_via_bridge(tmp_path):
    path = tmp_path / "m.json"
    path.write_text(json.dumps({"version": 1, "hooks": [{
        "plugin": "local", "plugin_root": str(PLUGIN), "event": "PreToolUse", "matcher": "Bash|Monitor",
        "command": f'python3 "{PLUGIN / "hooks" / "guard-unbounded-wait.py"}"', "timeout": 5}]}), encoding="utf-8")
    loop = {"conversationId": "c1", "cwd": "/tmp", "toolCall": {"name": "run_command", "args": {
        "CommandLine": "while true; do sleep 1; done", "IsDaemon": True}}}
    assert "maximum delay" in bridge.execute("agy", "PreToolUse", path, loop)["reason"]
    foreground = {**loop, "toolCall": {"name": "run_command", "args": {"CommandLine": "while true; do sleep 1; done", "WaitMsBeforeAsync": 5000}}}
    assert bridge.execute("agy", "PreToolUse", path, foreground) == {}


def test_wait_guard_has_agy_and_opencode_as_hosts():
    source = json.loads((ROOT / ".rulesync" / "hooks-manifest.json").read_text(encoding="utf-8"))
    guard = [h for g in source["groups"] for h in g["hooks"] if h["script"].endswith("guard-unbounded-wait.py")]
    assert guard and set(guard[0]["hosts"]) == {"agy", "opencode"}   # neither Claude (no Monitor in hooks.json) nor Grok


def test_adapter_for_shell_scripts():
    def call(*args):
        return subprocess.run([sys.executable, str(PLUGIN / "bin" / "adapter"), *args], capture_output=True, text=True, env={"PATH": ""})
    assert call("claude", "agent_command").stdout.startswith("claude -p {instruction}")
    assert call("-", "agent_command").stdout.startswith("claude -p")   # detected host: the default
    assert call("agy", "agent_command").returncode == 1               # no declared command
    assert call("unknown", "name").returncode == 1
