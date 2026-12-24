"""Unit tests for agentkit-hook-bridge and sync_lib (sync-config-cli)."""
import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LIB_DIR = ROOT / "claude/bin"
BRIDGE_PATH = ROOT / "claude/bin/agentkit-hook-bridge"

sys.path.insert(0, str(LIB_DIR))
import sync_lib  # noqa: E402


def load_bridge():
    loader = importlib.machinery.SourceFileLoader("agentkit_hook_bridge", str(BRIDGE_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


bridge = load_bridge()


def test_map_agy_tool_run_command():
    name, inp = bridge.map_agy_tool("run_command", {"CommandLine": "git push --force", "WaitMsBeforeAsync": 500})
    assert name == "Bash"
    assert inp["command"] == "git push --force"
    assert inp["run_in_background"] is True


def test_map_agy_tool_edit_and_multiedit():
    name, inp = bridge.map_agy_tool("edit_file", {"Path": "/tmp/a.py", "Target": "old", "Replacement": "new"})
    assert name == "Edit"
    assert inp == {"file_path": "/tmp/a.py", "old_string": "old", "new_string": "new"}

    name2, inp2 = bridge.map_agy_tool(
        "edit_file", {"Path": "/tmp/a.py", "Edits": [{"Target": "x", "Replacement": "y"}]}
    )
    assert name2 == "MultiEdit"
    assert inp2 == {"file_path": "/tmp/a.py", "edits": [{"old_string": "x", "new_string": "y"}]}


def test_map_opencode_tool_bash_and_edit():
    name, inp = bridge.map_opencode_tool("bash", {"command": "pytest"})
    assert name == "Bash"
    assert inp["command"] == "pytest"

    name2, inp2 = bridge.map_opencode_tool("edit", {"filePath": "/tmp/x.py", "oldString": "a", "newString": "b"})
    assert name2 == "Edit"
    assert inp2["file_path"] == "/tmp/x.py"
    assert inp2["old_string"] == "a"
    assert inp2["new_string"] == "b"


def test_bridge_blocks_git_force_push_on_agy_and_opencode(tmp_path):
    guard_bash = ROOT / "claude/hooks/guard-bash.py"
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "version": 1,
        "hooks": [{
            "plugin": "agentkit",
            "plugin_root": str(guard_bash.parent.parent),
            "event": "PreToolUse",
            "matcher": "Bash",
            "command": f'python3 "{guard_bash}"',
            "timeout": 5,
        }],
    }), encoding="utf-8")

    # agy : deny
    res_agy = bridge.execute("agy", "PreToolUse", manifest, {
        "conversationId": "c1",
        "cwd": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "git push --force origin feat"}},
    })
    assert res_agy["decision"] == "deny"
    assert "force-with-lease" in res_agy["reason"]

    # opencode : deny
    res_oc = bridge.execute("opencode", "PreToolUse", manifest, {
        "sessionID": "s1",
        "cwd": str(tmp_path),
        "tool": "bash",
        "args": {"command": "git push --force origin feat"},
    })
    assert res_oc["decision"] == "deny"
    assert "force-with-lease" in res_oc["reason"]

    # safe command: nothing blocked
    ok = bridge.execute("agy", "PreToolUse", manifest, {
        "conversationId": "c1",
        "cwd": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}},
    })
    assert ok == {}


def test_bridge_preinvocation_debounce_and_posttool_pending(tmp_path):
    hook_script = tmp_path / "echo_ctx.py"
    hook_script.write_text(
        'import json, sys; d = json.load(sys.stdin); '
        'ev = d["hook_event_name"]; '
        'print(json.dumps({"hookSpecificOutput": {"hookEventName": ev, "additionalContext": f"note-{ev}"}}))',
        encoding="utf-8",
    )
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "version": 1,
        "hooks": [
            {"plugin": "t", "plugin_root": str(tmp_path), "event": "UserPromptSubmit", "matcher": "*",
             "command": f'python3 "{hook_script}"', "timeout": 5},
            {"plugin": "t", "plugin_root": str(tmp_path), "event": "PostToolUse", "matcher": "*",
             "command": f'python3 "{hook_script}"', "timeout": 5},
        ],
    }), encoding="utf-8")

    # invocationNum == 0: runs UserPromptSubmit
    r0 = bridge.execute("agy", "UserPromptSubmit", manifest, {
        "conversationId": "conv1", "artifactDirectoryPath": str(tmp_path),
        "invocationNum": 0, "lastUserInput": "hi", "cwd": str(tmp_path),
    })
    assert r0["injectSteps"][0]["systemMessage"]["systemMessage"] == "note-UserPromptSubmit"

    # PostToolUse saves the note for the next PreInvocation
    rp = bridge.execute("agy", "PostToolUse", manifest, {
        "conversationId": "conv1", "artifactDirectoryPath": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "ls"}}, "cwd": str(tmp_path),
    })
    assert rp == {}

    # invocationNum == 1: does not rerun UserPromptSubmit, but flushes the PostToolUse note
    r1 = bridge.execute("agy", "UserPromptSubmit", manifest, {
        "conversationId": "conv1", "artifactDirectoryPath": str(tmp_path),
        "invocationNum": 1, "lastUserInput": "hi", "cwd": str(tmp_path),
    })
    assert r1["injectSteps"][0]["systemMessage"]["systemMessage"] == "note-PostToolUse"

    # invocationNum == 2: nothing pending anymore
    r2 = bridge.execute("agy", "UserPromptSubmit", manifest, {
        "conversationId": "conv1", "artifactDirectoryPath": str(tmp_path),
        "invocationNum": 2, "lastUserInput": "hi", "cwd": str(tmp_path),
    })
    assert r2 == {}


def test_staging_multi_plugin_collision_and_plugin_root(tmp_path):
    claude_dir = tmp_path / ".claude"
    p_agentkit = claude_dir / "plugins-local/agentkit"
    p_qa = tmp_path / "qa-plugin"
    (p_agentkit / "rules/common").mkdir(parents=True)
    (p_agentkit / "skills/retro").mkdir(parents=True)
    (p_agentkit / "agents").mkdir(parents=True)
    (p_qa / "skills/retro").mkdir(parents=True)
    (p_qa / "agents").mkdir(parents=True)

    (p_agentkit / "rules/common/style.md").write_text("# Style\nConcise.\n", encoding="utf-8")
    (p_agentkit / "skills/retro/SKILL.md").write_text(
        "---\nname: retro\ndescription: Retro agentkit\n---\nSee ${CLAUDE_PLUGIN_ROOT}/scripts/x.sh\n", encoding="utf-8"
    )
    (p_qa / "skills/retro/SKILL.md").write_text(
        "---\nname: retro\ndescription: Retro qa\n---\nSee ${CLAUDE_PLUGIN_ROOT}/rules/r.md\n", encoding="utf-8"
    )
    (p_agentkit / "agents/scout.md").write_text(
        "---\nname: scout\ndescription: Searches\ntools: Read, Grep\n---\nSearch.\n", encoding="utf-8"
    )
    (p_qa / "agents/reviewer.md").write_text(
        "---\nname: reviewer\ndescription: Reviews QA\ntools: Read, Bash\n---\nReview.\n", encoding="utf-8"
    )

    src = tmp_path / "staging"
    journal = []
    counts = sync_lib.build_rulesync_staging(
        src, claude_dir, [("agentkit", p_agentkit), ("qa", p_qa)], journal
    )
    assert counts["skills"] == 2
    assert counts["agents"] == 2
    assert (src / ".rulesync/skills/retro/SKILL.md").is_file()
    assert (src / ".rulesync/skills/qa-retro/SKILL.md").is_file()
    assert str(p_qa) in (src / ".rulesync/skills/qa-retro/SKILL.md").read_text(encoding="utf-8")
    assert "${CLAUDE_PLUGIN_ROOT}" not in (src / ".rulesync/skills/retro/SKILL.md").read_text(encoding="utf-8")


def test_indent_yaml_lists():
    text = "---\nname: test\npermissions:\n- read\n- write\n---\n# Body\n- untouched\n"
    res = sync_lib.indent_yaml_lists(text)
    assert "permissions:\n  - read\n  - write\n" in res
    assert "# Body\n- untouched\n" in res


def test_map_agy_write_append_becomes_edit_addition():
    name, inp = bridge.map_agy_tool("write_file", {"Path": "/tmp/t.py", "Content": "assert True\n", "Append": True})
    assert name == "Edit"
    assert inp == {"file_path": "/tmp/t.py", "old_string": "", "new_string": "assert True\n"}


def test_detects_iban_pem_and_dummy_secrets():
    assert sync_lib.contains_secret("IBAN: FR76 3000 6000 0112 3456 7890")
    assert sync_lib.contains_secret("-----BEGIN OPENSSH PRIVATE KEY-----")
    assert not sync_lib.contains_secret('token = "xxxx-xxxx-xxxx"')
    assert not sync_lib.contains_secret('TOKEN="$GITLAB_TOKEN"')


def test_agent_name_path_traversal_is_denied(tmp_path):
    claude_dir = tmp_path / ".claude"
    p = claude_dir / "plugins-local/agentkit"
    (p / "agents").mkdir(parents=True)
    (p / "agents/bad.md").write_text("---\nname: ../../evil\ndescription: x\n---\nbody\n", encoding="utf-8")
    src = tmp_path / "staging"
    journal = []
    counts = sync_lib.build_rulesync_staging(src, claude_dir, [("agentkit", p)], journal)
    assert counts["agents"] == 0
    assert any("invalid name" in j for j in journal)


def test_convert_imports_never_recommends_a_secret(tmp_path):
    claude_dir = tmp_path / ".claude"
    private_dir = tmp_path / "user_config"
    private_dir.mkdir()
    note = private_dir / "bank.md"
    note.write_text("FR76 3000 6000 0112 3456 7890\n", encoding="utf-8")
    journal = []
    res = sync_lib.convert_imports(f"@{note}\n", claude_dir, private_dir, journal)
    assert "Read in full" not in res
    assert any("possible secret" in j for j in journal)


def test_converts_imports_only_under_private_dir(tmp_path):
    private_dir, neighbor = tmp_path / "user_config", tmp_path / "private-other"
    for d in (private_dir, neighbor):
        d.mkdir()
        (d / "note.md").write_text("safe content\n", encoding="utf-8")
    journal = []
    res = sync_lib.convert_imports(f"@{private_dir}/note.md\n", tmp_path / ".claude", private_dir, journal)
    assert res.startswith("@[note.md](") and journal == []
    res = sync_lib.convert_imports(f"@{neighbor}/note.md\n", tmp_path / ".claude", private_dir, journal)
    assert "@[" not in res
    assert any("outside the private folder" in j for j in journal)


def test_hook_manifest_skips_jev_model_and_keeps_plugin_root(tmp_path):
    claude_dir = tmp_path / ".claude"
    p = claude_dir / "plugins-local/agentkit"
    (p / "hooks").mkdir(parents=True)
    (p / "hooks/hooks.json").write_text(json.dumps({
        "hooks": {
            "SessionStart": [{"hooks": [{"type": "command", "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/context.py" --chunk 0'}]}],
            "PreToolUse": [
                {"matcher": "Agent|Task", "hooks": [{"type": "command", "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/jev" model'}]},
                {"matcher": "Bash", "hooks": [{"type": "command", "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/guard-bash.py"', "timeout": 60}]},
            ],
        }
    }), encoding="utf-8")
    m = sync_lib.build_hook_manifest(claude_dir, [("agentkit", p)])
    cmds = [h["command"] for h in m["hooks"]]
    assert not any("model" in c for c in cmds)
    assert any("--personal-only" in c for c in cmds)
    assert any("${CLAUDE_PLUGIN_ROOT}" in c for c in cmds)


def test_strip_jsonc_and_merge_refuses_invalid(tmp_path):
    cli_loader = importlib.machinery.SourceFileLoader(
        "sync_cli_mod", str(ROOT / "claude/bin/installer.py")
    )
    spec = importlib.util.spec_from_loader(cli_loader.name, cli_loader)
    cli = importlib.util.module_from_spec(spec)
    cli_loader.exec_module(cli)

    jsonc = '{\n  // comment\n  "msg": "a, }", /* block */\n  "arr": [1, 2,],\n}\n'
    parsed = json.loads(cli.strip_jsonc(jsonc))
    assert parsed == {"msg": "a, }", "arr": [1, 2]}

    bad = tmp_path / "opencode.jsonc"
    bad.write_text("{invalid", encoding="utf-8")
    journal = []
    assert cli.merge_opencode_jsonc(bad, ["a.md"], [], journal) is False
    assert bad.read_text(encoding="utf-8") == "{invalid"

    hjson = cli.agy_hooks_json("/usr/local/bin/agentkit-hook-bridge", {"hooks": [{"event": "PreToolUse", "timeout": 60}]})
    assert hjson["agentkit-bridge"]["PreToolUse"][0]["hooks"][0]["timeout"] == 70


def _load_installer():
    loader = importlib.machinery.SourceFileLoader("installer_name", str(ROOT / "claude/bin/installer.py"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_stable_agentkit_path(tmp_path, monkeypatch):
    """~/.local/share/agentkit points to the plugin: a link to an older cache is replaced, a second pass changes nothing."""
    cli = _load_installer()
    share = tmp_path / ".local" / "share"
    share.mkdir(parents=True)
    root = tmp_path / "cache" / "agentkit" / "abc"
    root.mkdir(parents=True)
    monkeypatch.setattr(cli, "STABLE", share / "agentkit")

    (share / "agentkit").symlink_to(tmp_path / "cache" / "older")
    cli.install_stable_path(root, False, [])
    assert (share / "agentkit").resolve() == root.resolve()

    journal = []
    cli.install_stable_path(root, False, journal)   # idempotent
    assert (share / "agentkit").resolve() == root.resolve() and journal == []


def test_old_agy_plugin_is_removed(tmp_path):
    """`claude-asif` (old name of the agy plugin) disappears: its hooks target a bridge that no longer exists."""
    cli = _load_installer()
    plugins = tmp_path / "plugins"
    old = plugins / cli.OLD_AGY_PLUGIN
    old.mkdir(parents=True)
    (old / "hooks.json").write_text("{}", encoding="utf-8")
    journal = []
    cli._remove_old_agy_plugin(old, "me", True, journal)
    assert not old.exists()
    assert cli.PLUGIN_AGY == "claude-agentkit"
    cli._remove_old_agy_plugin(old, "me", True, journal)   # idempotent
    assert len(journal) == 1


@pytest.mark.parametrize("cases", ["absent", "ok", "latin1", "error", "secret"])
def test_optional_private_dir_index(tmp_path, monkeypatch, cases):
    """<private>/bin/private-index is optional: missing, failing or carrying a secret => None; else frontmatter."""
    cli = _load_installer()
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("AGENTKIT_CONFIG", raising=False)
    script = home / ".config" / "agentkit" / "bin" / "private-index"
    if cases != "absent":
        script.parent.mkdir(parents=True)
        corps = {
            "ok": "#!/bin/sh\necho '# Index'\necho 'ouvre (Read) note.md'\necho 'open (Read) other.md'\n",   # user output: French or English
            "error": "#!/bin/sh\necho 'boom' >&2\nexit 1\n",
            "latin1": "#!/bin/sh\nprintf 'caf\\351\\n'\n",
            "secret": "#!/bin/sh\necho 'FR76 3000 6000 0112 3456 7890'\n",
        }[cases]
        script.write_text(corps, encoding="utf-8")
        script.chmod(0o755)
    journal = []
    res = cli.generate_index("personal", journal, home=home)
    if cases == "latin1":
        assert "caf" in res   # badly encoded note: the index gets through, the installer does not crash
    elif cases == "ok":
        assert res is not None
        assert 'trigger: "always_on"' in res
        assert "read (read_file or cat) note.md" in res
        assert "read (read_file or cat) other.md" in res
    else:
        assert res is None
        if cases == "error":
            assert any("code 1" in j for j in journal)
        elif cases == "secret":
            assert any("possible secret" in j for j in journal)


def test_stable_link_installed_without_rulesync_or_waiting(tmp_path):
    """Without rulesync and within an hour of the last pass, the stable link still follows the loaded plugin version."""
    import subprocess
    link = tmp_path / ".local" / "share" / "agentkit"
    link.parent.mkdir(parents=True)
    link.symlink_to(tmp_path / "old-version")
    state = tmp_path / "state" / "agentkit"
    state.mkdir(parents=True)
    (state / "installer-last").touch()
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "XDG_STATE_HOME": str(tmp_path / "state")}
    launched = ["bash", str(ROOT / "claude/bin/run-installer.sh")]
    subprocess.run(launched, env=env, check=True)
    assert link.is_symlink() and link.resolve() == (ROOT / "claude").resolve()
    # run through the link itself: it must not start pointing at itself
    subprocess.run(["bash", str(link / "bin/run-installer.sh")], env=env, check=True)
    assert link.resolve() == (ROOT / "claude").resolve()


def _cached_versions(tmp_path, records):
    """Claude Code's plugin cache with versions `old` and `new`, and its install record. Returns the plugin's folder."""
    import shutil
    plugin = tmp_path / ".claude" / "plugins" / "cache" / "agentkit" / "agentkit"
    for version in ("old", "new"):
        (plugin / version / "bin").mkdir(parents=True)
        shutil.copy2(ROOT / "claude/bin/run-installer.sh", plugin / version / "bin")
        (plugin / version / "bin" / "installer.py").write_text(
            "import pathlib, sys\npathlib.Path.home().joinpath('launched').write_text('%s')\n" % version, encoding="utf-8")
    (tmp_path / ".claude" / "plugins" / "installed_plugins.json").write_text(json.dumps({"plugins": {"agentkit@agentkit": [
        {"scope": scope, "installPath": "/another/config/path/%s" % version} for scope, version in records]}}), encoding="utf-8")
    return plugin


def _start_session(tmp_path, plugin, version):
    import subprocess
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "XDG_STATE_HOME": str(tmp_path / "state")}
    subprocess.run(["bash", str(plugin / version / "bin/run-installer.sh")], env=env, check=True)
    return (tmp_path / ".local" / "share" / "agentkit").resolve()


def test_an_old_session_does_not_move_the_stable_link_back(tmp_path):
    """A session keeps the version it was opened with: when it resumes, the link must stay on the installed one."""
    import time
    (tmp_path / ".pi" / "agent").mkdir(parents=True)
    plugin = _cached_versions(tmp_path, [("project", "old"), ("user", "new")])
    assert _start_session(tmp_path, plugin, "old") == (plugin / "new").resolve()
    record = tmp_path / ".claude" / "plugins" / "installed_plugins.json"
    entries = [{"scope": "project"}, {"scope": "project", "installPath": None}, {"scope": "user", "installPath": "/x/new"}]
    record.write_text(json.dumps({"plugins": {"agentkit@agentkit": entries}}), encoding="utf-8")
    assert _start_session(tmp_path, plugin, "old") == (plugin / "new").resolve()   # incomplete entries are skipped
    launched = tmp_path / "launched"
    deadline = time.time() + 10
    while not (launched.is_file() and launched.read_text()) and time.time() < deadline:
        time.sleep(0.05)
    assert launched.read_text() == "new"   # the installer that runs is the installed version's too


def test_stable_link_follows_the_session_without_a_usable_record(tmp_path):
    plugin = _cached_versions(tmp_path, [("user", "deleted-version")])
    assert _start_session(tmp_path, plugin, "old") == (plugin / "old").resolve()
    (tmp_path / ".claude" / "plugins" / "installed_plugins.json").write_text("{broken", encoding="utf-8")
    assert _start_session(tmp_path, plugin, "new") == (plugin / "new").resolve()


def test_stable_link_leaves_a_real_dir_alone(tmp_path):
    import subprocess
    real_dir = tmp_path / ".local" / "share" / "agentkit"
    real_dir.mkdir(parents=True)
    (real_dir / "work").write_text("x", encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "XDG_STATE_HOME": str(tmp_path / "state")}
    subprocess.run(["bash", str(ROOT / "claude/bin/run-installer.sh")], env=env, check=True)
    assert not real_dir.is_symlink() and [p.name for p in real_dir.iterdir()] == ["work"]


def test_installer_does_not_delete_a_real_dir(tmp_path, monkeypatch):
    cli = _load_installer()
    real_dir = tmp_path / "agentkit"
    real_dir.mkdir()
    (real_dir / "work").write_text("x", encoding="utf-8")
    monkeypatch.setattr(cli, "STABLE", real_dir)
    journal = []
    cli.install_stable_path(ROOT / "claude", False, journal)
    assert (real_dir / "work").is_file() and not real_dir.is_symlink()
    assert "left as is" in journal[0]


def test_task_hooks_manifest_for_hosts_with_a_task_tool(tmp_path):
    """OpenCode has `todowrite` and Codex `update_plan`: the task hooks are installed there. agy has no task tool
    (`tasks: false`): they would deny all its tools, the entry does not take it. Stop only reaches Codex's bridge.
    The hook that writes the native host's settings is installed nowhere."""
    m = sync_lib.build_hook_manifest(tmp_path, [("agentkit", ROOT / "claude")])
    cmds = [h["command"] for h in m["hooks"]]
    assert any("guard-bash.py" in c for c in cmds)
    assert not [c for c in cmds if "enable-native-tasks" in c]
    tasks = [h for h in m["hooks"] if any(n in h["command"] for n in ("require-tasks", "task-reminder", "stop-tasks"))]
    assert tasks and all(h["hosts"] == (["codex"] if h["event"] == "Stop" else ["opencode", "codex"]) for h in tasks)
    assert any(h["event"] == "Stop" and "stop-tasks" in h["command"] for h in tasks)
    assert all(h.get("hosts") == ["codex"] for h in m["hooks"] if h["event"] == "Stop")
    assert m["version"] == 2 and all(h.get("payload") != "claude" for h in m["hooks"])


def test_installer_dry_run_agy_opencode(tmp_path):
    """Non-regression: a --dry-run --targets agy,opencode pass on a fake HOME must not crash."""
    import subprocess
    home = tmp_path / "home"
    (home / ".gemini").mkdir(parents=True)
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fake_rulesync = fake_bin / "rulesync"
    fake_rulesync.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake_rulesync.chmod(0o755)
    fake_gitleaks = fake_bin / "gitleaks"
    fake_gitleaks.write_text(
        '#!/bin/sh\nwhile [ "$#" -gt 0 ]; do if [ "$1" = "-r" ]; then echo "[]" > "$2"; fi; shift; done\nexit 0\n',
        encoding="utf-8",
    )
    fake_gitleaks.chmod(0o755)
    env = {
        "PATH": f"{fake_bin}:/usr/bin:/bin",
        "HOME": str(home),
        "XDG_STATE_HOME": str(home / "state"),
        "AGENTKIT_ROOT": str(ROOT / "claude"),
    }
    r = subprocess.run(
        [sys.executable, str(ROOT / "claude/bin/installer.py"), "--dry-run", "--targets", "agy,opencode"],
        env=env, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stderr
    assert "dry run: would install" in r.stdout


def test_anti_leak_still_refuses_with_an_empty_allow_list(tmp_path):
    """An empty allow-list must not turn the grep lines into rules (awk NR == FNR trap): the leak is still refused."""
    import shutil
    import subprocess
    (tmp_path / "tests").mkdir()
    for name in ("leak-check.sh", "leak-check.patterns"):
        shutil.copy(ROOT / "tests" / name, tmp_path / "tests" / name)
    (tmp_path / "tests" / "leak-check.allow").write_text("", encoding="utf-8")
    ip = ".".join(("192", "168", "1", "10"))
    (tmp_path / "claude").mkdir()
    (tmp_path / "claude" / "x.py").write_text(f"ip = '{ip}'\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    r = subprocess.run(["bash", "tests/leak-check.sh"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 1 and "claude/x.py:1" in r.stdout


def test_anti_leak_exceptions_only_cover_their_pattern(tmp_path):
    """The real leak-check.sh, on a throwaway repository: an IP in an exempted file is still rejected."""
    import shutil
    import subprocess
    (tmp_path / "tests").mkdir()
    for name in ("leak-check.sh", "leak-check.patterns", "leak-check.allow"):
        shutil.copy(ROOT / "tests" / name, tmp_path / "tests" / name)
    with open(tmp_path / "tests" / "leak-check.allow", "a", encoding="utf-8") as allow:
        allow.write("^claude/scripts/fake\\.js$\t--" + "s" + "f\ttargeted exception of this test\n")
    ip = ".".join(("192", "168", "1", "10"))
    flag = "--" + "s" + "f"
    files = {
        "claude/bin/installer.py": f"ip = '{ip}'\n",
        "claude/scripts/fake.js": f"close {flag} yes\nip = '{ip}'\n",
    }
    for path, text in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    r = subprocess.run(["bash", "tests/leak-check.sh"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 1
    rejected = sorted(l.rsplit(":", 1)[0] for l in r.stdout.splitlines() if l.startswith("claude/"))
    assert rejected == ["claude/bin/installer.py:1", "claude/scripts/fake.js:2"]


def _fake_private(tmp_path, monkeypatch):
    """Fake HOME with an agentkit plugin of one common rule and a private folder (replacement, addition, personal)."""
    home = tmp_path / "home_dir"
    (home / ".claude").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    for name in ("AGENTKIT_CONFIG", "CLAUDE_CONFIG_DIR", "AGENTKIT_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    plugin = tmp_path / "plugin"
    (plugin / "rules" / "common").mkdir(parents=True)
    (plugin / "rules" / "common" / "style.md").write_text("public text\n", encoding="utf-8")
    return home, plugin


def _write_private(home):
    rules = home / ".config" / "agentkit" / "rules"
    (rules / "personal").mkdir(parents=True)
    (rules / "style.md").write_text("private text\n", encoding="utf-8")
    (rules / "new-rule.md").write_text("new rule\n", encoding="utf-8")
    (rules / "personal" / "autonomy.md").write_text("personal addition\n", encoding="utf-8")


def _staging(tmp_path, home, plugin):
    src = tmp_path / "src"
    sync_lib.build_rulesync_staging(src, home / ".claude", [("agentkit", plugin)], [])
    return {p.name: sync_lib.read_frontmatter(p.read_text(encoding="utf-8"))[1].strip()
            for p in (src / ".rulesync" / "rules").glob("[13]0-*.md")}


def test_staging_without_private_dir_keeps_only_public_rules(tmp_path, monkeypatch):
    home, plugin = _fake_private(tmp_path, monkeypatch)
    assert _staging(tmp_path, home, plugin) == {"10-agentkit-style.md": "public text"}


def test_staging_adds_private_rules_without_doubling_plugin(tmp_path, monkeypatch):
    home, plugin = _fake_private(tmp_path, monkeypatch)
    _write_private(home)
    expected = {
        "10-agentkit-style.md": "private text",
        "10-agentkit-new-rule.md": "new rule",
        f"{sync_lib.PERSONAL_PREFIX}autonomy.md": "personal addition",
    }
    assert _staging(tmp_path, home, plugin) == expected


def test_staging_without_agentkit_adds_no_private_rule(tmp_path, monkeypatch):
    home, _ = _fake_private(tmp_path, monkeypatch)
    _write_private(home)
    src = tmp_path / "src"
    sync_lib.build_rulesync_staging(src, home / ".claude", [], [])
    assert list((src / ".rulesync" / "rules").glob("[13]0-*.md")) == []


@pytest.mark.parametrize("profile", ["personal", "work"])
def test_personal_rules_installed_only_in_personal_profile(tmp_path, monkeypatch, profile):
    """agy (tree per profile) and OpenCode (AGENTKIT_PROFILE): outside the personal profile, the personal addition is removed."""
    cli = _load_installer()
    monkeypatch.setenv("AGENTKIT_PROFILE", profile)
    names = ["10-agentkit-style.md", f"{sync_lib.PERSONAL_PREFIX}autonomy.md"]
    wanted_ones = names if profile == "personal" else names[:1]
    for folder in (tmp_path / "prep" / "rules", tmp_path / "src" / ".rulesync" / "rules"):
        folder.mkdir(parents=True)
        for name in names:
            (folder / name).write_text("x\n", encoding="utf-8")

    tree = cli._prepare_agy_tree(tmp_path / "prep", tmp_path / "base", profile, True, None, {}, False)
    assert sorted(p.name for p in (tree / "rules").iterdir()) == wanted_ones

    seen = []
    monkeypatch.setattr(cli, "detect_opencode_target", lambda version: "opencode")
    monkeypatch.setattr(cli, "generate_and_install_opencode", lambda src, *a: seen.extend(
        sorted(p.name for p in (src / ".rulesync" / "rules").iterdir())))
    args = type("Args", (), {"opencode_version": "auto", "no_hooks": True, "dry_run": True})()
    cli._install_opencode(args, tmp_path / "src", tmp_path, {}, {}, [])
    assert seen == wanted_ones


@pytest.mark.parametrize("with_hooks", [False, True])
def test_static_personal_rules_are_removed_when_hooks_inject_them(tmp_path, monkeypatch, with_hooks):
    """The SessionStart hook `context.py --personal-only` already injects the personal rules: the static copy is removed
    from the agy tree and from the OpenCode staging. With --no-hooks, without this hook, the static copy stays."""
    cli = _load_installer()
    monkeypatch.delenv("AGENTKIT_PROFILE", raising=False)
    manifest = sync_lib.build_hook_manifest(tmp_path / ".claude", [("agentkit", ROOT / "claude")])
    assert sync_lib.manifest_injects_personal(manifest)
    installed_manifest = manifest if with_hooks else {}
    names = ["10-agentkit-style.md", f"{sync_lib.PERSONAL_PREFIX}autonomy.md"]
    wanted_ones = names[:1] if with_hooks else names

    prep = tmp_path / "prep" / "rules"
    prep.mkdir(parents=True)
    for name in names:
        (prep / name).write_text("x\n", encoding="utf-8")
    tree = cli._prepare_agy_tree(tmp_path / "prep", tmp_path / "base", "personal", True, None,
                                    installed_manifest, with_hooks)
    assert sorted(p.name for p in (tree / "rules").iterdir()) == wanted_ones
    assert (tree / "agentkit-hooks-manifest.json").is_file() is with_hooks

    src = tmp_path / "src"
    rules = src / ".rulesync" / "rules"
    rules.mkdir(parents=True)
    for name in names:
        (rules / name).write_text("x\n", encoding="utf-8")
    seen = []
    monkeypatch.setattr(cli, "detect_opencode_target", lambda version: "opencode")
    monkeypatch.setattr(cli, "generate_and_install_opencode", lambda src_arg, *a: seen.extend(
        sorted(p.name for p in (src_arg / ".rulesync" / "rules").iterdir())))
    args = type("Args", (), {"opencode_version": "auto", "no_hooks": not with_hooks, "dry_run": True})()
    cli._install_opencode(args, src, tmp_path, {}, installed_manifest, [])
    assert seen == wanted_ones


def test_old_personal_prefix_cleaned_by_remove_opencode_and_agy(tmp_path):
    """Files installed under the retired personal prefix are cleaned up by remove_personal_rules, OpenCode manifest
    cleanup and agy rsync."""
    cli = _load_installer()
    old_name = f"{sync_lib.OLD_PERSONAL_PREFIX}legacy.md"
    new_name = f"{sync_lib.PERSONAL_PREFIX}autonomy.md"

    # 1. remove_personal_rules removes both the current and the retired prefix
    rules_dir = tmp_path / "staging"
    rules_dir.mkdir()
    for name in ("10-agentkit-style.md", new_name, old_name):
        (rules_dir / name).write_text("x\n", encoding="utf-8")
    sync_lib.remove_personal_rules(rules_dir)
    assert sorted(p.name for p in rules_dir.iterdir()) == ["10-agentkit-style.md"]

    # 2. OpenCode manifest cleanup removes the retired rule file and its opencode.jsonc instruction
    oc_dest = tmp_path / "opencode"
    (oc_dest / "memories").mkdir(parents=True)
    (oc_dest / "memories" / old_name).write_text("old\n", encoding="utf-8")
    (oc_dest / "memories" / "10-agentkit-style.md").write_text("cur\n", encoding="utf-8")
    old_instr = f"~/.config/opencode/memories/{old_name}"
    cur_instr = "~/.config/opencode/memories/10-agentkit-style.md"
    cfg = oc_dest / "opencode.jsonc"
    cfg.write_text(json.dumps({"instructions": ["~/my-rule.md", cur_instr, old_instr]}), encoding="utf-8")
    old_manifest = {"files": [f"memories/{old_name}", "memories/10-agentkit-style.md"], "dirs": [],
                    "instructions": [cur_instr, old_instr]}
    cli._clean_stale_opencode(oc_dest, old_manifest, ["memories/10-agentkit-style.md"], [])
    assert cli.merge_opencode_jsonc(cfg, [cur_instr], old_manifest["instructions"], [])
    assert sorted(p.name for p in (oc_dest / "memories").iterdir()) == ["10-agentkit-style.md"]
    assert json.loads(cfg.read_text(encoding="utf-8"))["instructions"] == ["~/my-rule.md", cur_instr]

    # 3. agy rsync deletes the retired rule file from the installed plugin directory
    agy_tree = tmp_path / "agy-tree"
    agy_dest = tmp_path / "agy-dest"
    (agy_tree / "rules").mkdir(parents=True)
    (agy_dest / "rules").mkdir(parents=True)
    for name in ("10-agentkit-style.md", new_name):
        (agy_tree / "rules" / name).write_text("cur\n", encoding="utf-8")
    for name in ("10-agentkit-style.md", old_name):
        (agy_dest / "rules" / name).write_text("old\n", encoding="utf-8")
    cli._sync_agy_dir(agy_tree, agy_dest, "me", True, "personal", [])
    assert sorted(p.name for p in (agy_dest / "rules").iterdir()) == sorted(["10-agentkit-style.md", new_name])
