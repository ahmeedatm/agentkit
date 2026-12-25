import os

import pytest

from jev import branch
from jev.context import Context

WT = "/Users/test/orca/workspaces/proj/feat-proj-nas"


@pytest.fixture(autouse=True)
def orca_channel(monkeypatch):
    """The existing tests describe the guidance under Orca; the other channels have their test below."""
    for key in [k for k in os.environ if k.startswith(("ORCA_", "T3CODE_"))]:
        monkeypatch.delenv(key)
    monkeypatch.delenv("CLAUDE_CODE_ENTRYPOINT", raising=False)
    monkeypatch.delenv("TERM_PROGRAM", raising=False)
    monkeypatch.setenv("ORCA_CLI_COMMAND", "orca")


@pytest.fixture
def ctx(tmp_path):
    return Context(folder=tmp_path)


def entry(command, cwd=WT):
    return {"session_id": "s1", "hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": cwd,
            "tool_input": {"command": command}}


def denial(output):
    assert output is not None, "the hook should have denied"
    hso = output["hookSpecificOutput"]
    assert hso["permissionDecision"] == "deny"
    return hso["permissionDecisionReason"]


# --- the session saws off the branch it sits on: denied ---

def test_orca_rm_of_current_worktree_is_denied(ctx):
    cmd = (f"cd /Users/test/orca/proj && /Applications/Orca.app/Contents/Resources/bin/orca worktree rm "
           f"--worktree path:{WT} --json")
    reason = denial(branch.run(entry(cmd), ctx))
    # new guidance (2026-12-11): do not remove, report, card set to completed
    assert "--workspace-status completed" in reason
    assert "cleanup pass" in reason
    assert "very last" not in reason  # the old instruction killed a session
    # the script is only quoted after the user's approval
    assert reason.index("it's fine") < reason.index("clean-worktree.sh")


def test_unknown_denial_does_not_suggest_deferred_cleanup(ctx):
    reason = denial(branch.run(entry("orca worktree rm --worktree name:feat-proj-nas"), ctx))
    assert "very last" not in reason
    assert "completed" in reason


def test_orca_rm_with_equals_and_quotes_is_denied(ctx):
    denial(branch.run(entry(f"orca worktree rm --worktree='path:{WT}/'"), ctx))


def test_orca_rm_active_is_denied(ctx):
    denial(branch.run(entry("orca worktree rm --worktree active --json"), ctx))


def test_git_worktree_remove_of_current_is_denied(ctx):
    denial(branch.run(entry(f"git -C /Users/test/orca/proj worktree remove --force {WT}"), ctx))


def test_relative_git_worktree_remove_denied(ctx):
    denial(branch.run(entry("git worktree remove ."), ctx))


def test_session_in_a_subdir_denied(ctx):
    denial(branch.run(entry(f"orca worktree rm --worktree path:{WT}", cwd=f"{WT}/src"), ctx))


# --- everything else passes ---

def test_other_worktree_allowed(ctx):
    other = "/Users/test/orca/workspaces/proj/feat-other"
    assert branch.run(entry(f"orca worktree rm --worktree path:{other}"), ctx) is None


def test_shared_prefix_without_being_inside_is_allowed(ctx):
    assert branch.run(entry(f"git worktree remove {WT}-bis"), ctx) is None


def test_deferred_script_is_allowed(ctx):
    assert branch.run(entry(f"~/.local/share/agentkit/scripts/clean-worktree.sh {WT}"), ctx) is None


def test_command_without_deletion_allowed(ctx):
    assert branch.run(entry("orca worktree list --json"), ctx) is None


def test_other_tool_is_ignored(ctx):
    e = {**entry("orca worktree rm --worktree active"), "tool_name": "Read"}
    assert branch.run(e, ctx) is None


def test_without_cwd_is_ignored(ctx):
    assert branch.run(entry("orca worktree rm --worktree active", cwd=""), ctx) is None


def test_orca_rm_by_id_with_path_denied(ctx):
    denial(branch.run(entry(f"orca worktree rm --worktree id:c2f0::{WT}"), ctx))


def test_orca_rm_by_name_is_denied_and_asks_for_path(ctx):
    assert "path:" in denial(branch.run(entry("orca worktree rm --worktree name:feat-proj-nas"), ctx))


def test_orca_rm_by_current_branch_denied(tmp_path, ctx):
    import subprocess
    subprocess.run(["git", "init", "-q", "-b", "feat/x", str(tmp_path / "wt")], check=True)
    denial(branch.run(entry("orca worktree rm --worktree branch:feat/x", cwd=str(tmp_path / "wt")), ctx))


def test_orca_rm_by_another_branch_allowed(tmp_path, ctx):
    import subprocess
    subprocess.run(["git", "init", "-q", "-b", "feat/x", str(tmp_path / "wt")], check=True)
    assert branch.run(entry("orca worktree rm --worktree branch:feat/y", cwd=str(tmp_path / "wt")), ctx) is None


def test_symlink_is_denied(tmp_path, ctx):
    (tmp_path / "real_dir").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "real_dir")
    denial(branch.run(entry(f"git worktree remove {tmp_path / 'real_dir'}", cwd=str(tmp_path / "link")), ctx))


# --- the guidance follows the channel: no `orca worktree set` outside Orca ---

@pytest.mark.parametrize("env", [
    {},
    {"T3CODE_THREAD_ID": "th", "ORCA_CLI_COMMAND": "orca"},  # T3 started from an Orca terminal
    {"CLAUDE_CODE_ENTRYPOINT": "t3-code"},
])
def test_no_orca_guidance_outside_orca_channel(ctx, monkeypatch, env):
    monkeypatch.delenv("ORCA_CLI_COMMAND")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    for cmd in (f"git worktree remove {WT}", f"orca worktree rm --worktree path:{WT}",
                "orca worktree rm --worktree name:x"):
        reason = denial(branch.run(entry(cmd), ctx))
        assert "orca worktree set" not in reason
        assert "Orca would close" not in reason
        assert "report" in reason
        assert "bin/ide clean" in reason
