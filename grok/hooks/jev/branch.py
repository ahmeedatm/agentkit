"""PreToolUse hook on Bash: a session does not delete the worktree it is running in.
Orca closes the agent's tab along with its folder: the session is cut off (code 137) before its report.
An agent that removes its worktree before delivering its analysis loses its work; a deferred removal can also
cut off a session the user is still talking to. So a session never removes its own worktree: report,
card set to completed, and the worktree goes at the cleanup pass or on the user's "it's fine"."""
import os
import shlex
import subprocess
from typing import List, Optional

from .context import Context

SCRIPT = "~/.local/share/agentkit/scripts/clean-worktree.sh"
CURRENT_SELECTORS = {"active", "current"}
UNKNOWN_TARGET = "?"  # Orca selector that cannot be mapped to a path (name:, identity:, issue:)
ORCA_GUIDANCE = (
    "Do not remove your worktree: end with your report (merged or not), then "
    "`orca worktree set --worktree active --workspace-status completed --json`. The user may still talk to you: "
    "the worktree is removed later, at the cleanup pass (~/.local/share/agentkit/rules/common/worktree-cleanup.md), or when the user says "
    "it's fine (only then `" + SCRIPT + " <path>`)."
)
NEUTRAL_CONDUCT = (
    "Do not remove your worktree: end with your report (merged or not). The user may still talk to you: "
    "the worktree is removed later, at the cleanup pass (~/.local/share/agentkit/rules/common/worktree-cleanup.md), or when the user says "
    "it's fine (only then `bin/ide clean <path>`)."
)
ORCA_REASON = (
    "Worktree guard: this command deletes the worktree your session is running in ({target}). Orca would close "
    "your tab right away and cut off the session. "
)
NEUTRAL_REASON = (
    "Worktree guard: this command deletes the worktree your session is running in ({target}). Your session would "
    "be cut off before your report. "
)
UNKNOWN_REASON = (
    "Worktree guard: cannot tell whether `orca worktree rm` targets the worktree your session is running in. "
    "Name the target by its path (`--worktree path:<absolute path>`). If it is yours: "
)


def channel(env=None) -> str:
    """t3, orca or terminal: same rule as hooks/context.py."""
    env = os.environ if env is None else env
    if env.get("T3CODE_THREAD_ID") or env.get("CLAUDE_CODE_ENTRYPOINT") == "t3-code":
        return "t3"
    if any(k.startswith("ORCA_") and v for k, v in env.items()) or env.get("TERM_PROGRAM") == "Orca":
        return "orca"
    return "terminal"


def _conduct() -> str:
    return ORCA_GUIDANCE if channel() == "orca" else NEUTRAL_CONDUCT


def _absolute(path: str, cwd: str) -> str:
    return os.path.realpath(os.path.join(cwd, os.path.expanduser(path)))


def _branch_of(cwd: str) -> str:
    try:
        output = subprocess.run(["git", "-C", cwd, "symbolic-ref", "--quiet", "--short", "HEAD"],
                                capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return ""
    return output.stdout.strip()


def _orca_target(value: str, cwd: str) -> str:
    if value in CURRENT_SELECTORS:
        return cwd
    kind, _, remainder = value.partition(":")
    if kind == "path":
        return _absolute(remainder, cwd)
    if kind == "id" and "::" in remainder:
        return _absolute(remainder.split("::", 1)[1], cwd)
    if kind == "branch":
        return cwd if remainder and remainder == _branch_of(cwd) else ""
    return UNKNOWN_TARGET


def _orca_targets(tokens: List[str], cwd: str) -> List[str]:
    targets = []
    for i, token in enumerate(tokens):
        if token.startswith("--worktree="):
            value = token.split("=", 1)[1]
        elif token == "--worktree" and i + 1 < len(tokens):
            value = tokens[i + 1]
        else:
            continue
        targets.append(_orca_target(value, cwd))
    return [c for c in targets if c]


def _targets(command: str, cwd: str) -> List[str]:
    try:
        tokens = shlex.split(command, posix=True)
    except ValueError:
        tokens = command.split()
    targets = []
    for i in range(len(tokens) - 2):
        first, second, third = tokens[i:i + 3]
        if first.endswith("orca") and second == "worktree" and third in ("rm", "remove", "delete"):
            targets += _orca_targets(tokens[i + 3:], cwd)
        elif first == "worktree" and second == "remove" and not tokens[i - 1].endswith("orca"):
            args = [j for j in tokens[i + 2:] if not j.startswith("-")]
            if args:
                targets.append(_absolute(args[0], cwd))
    return targets


def run(entry: dict, ctx: Context) -> Optional[dict]:
    tool, cwd = entry.get("tool_input"), str(entry.get("cwd") or "")
    if entry.get("tool_name") != "Bash" or not isinstance(tool, dict) or not cwd:
        return None
    command = tool.get("command")
    if not isinstance(command, str) or "worktree" not in command:
        return None
    here = os.path.realpath(cwd)
    for target in _targets(command, here):
        if target == UNKNOWN_TARGET:
            return _denial(UNKNOWN_REASON + _conduct())
        if here == target or here.startswith(target + os.sep):
            reason = ORCA_REASON if channel() == "orca" else NEUTRAL_REASON
            return _denial(reason.format(target=target) + _conduct())
    return None


def _denial(reason: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}
