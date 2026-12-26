"""Shell mistakes that kept coming back in 30 days of real sessions (about 22,000 commands), rewritten with neutral names.

Each case gives a command and says whether a guard must refuse it: what was refused by mistake counts as much as what got
through. The numbers in the comments are how often the pattern came up.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
BASH, WAIT = "guard-bash.py", "guard-unbounded-wait.py"


def refusal(hook, command):
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
    out = subprocess.run([sys.executable, str(HERE / hook)], input=json.dumps(payload), capture_output=True, text=True,
                         check=True).stdout.strip()
    return json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"] if out else None


# 277 times, zsh took `--include=*.py` for a wildcard, found no file of that name and dropped the rest of the line: the agent
# read "no result" where the search never ran. 284 times it worked, because the tool sometimes quotes the wildcard itself:
# a refusal would be wrong half the time, so the rule loaded at session start says it. These tests keep it true and in sight.
@pytest.mark.skipif(not shutil.which("zsh"), reason="zsh absent")
def test_an_unquoted_wildcard_drops_the_line_in_zsh(tmp_path):
    (tmp_path / "a.py").write_text("total\n")

    def zsh(command):
        # grep is a function in the tool's shell: the failure then stops the whole line, not grep alone
        return subprocess.run(["zsh", "-fc", 'grep() { command grep "$@"; }; ' + command], cwd=tmp_path, capture_output=True, text=True).stdout.split()
    assert zsh("grep -rl total . --include=*.py; echo end") == []
    assert zsh("grep -rl total . --include='*.py'; echo end") == ["./a.py", "end"]


def test_the_wildcard_rule_is_loaded_at_session_start(tmp_path):
    out = subprocess.run([sys.executable, str(HERE / "context.py"), "--all"], input=json.dumps({"cwd": str(tmp_path)}),
                         capture_output=True, text=True, check=True, env={**os.environ, "HOME": str(tmp_path)}).stdout
    assert "--include='*.py'" in out


# The words of a rule inside a text (regex, heredoc, commit message) stop nobody's process.
@pytest.mark.parametrize("command", [
    "grep -nE 'pkill|killall|kill ' hooks.json",
    "python3 - <<'EOF'\nimport re\nRULE = re.compile(r'(pkill -f|killall)')\nEOF",
    "git commit -m 'docs: why; killall is refused'",
    "git commit -m 'docs: git push --force is refused' && git push",
])
def test_a_rule_quoted_in_a_text_passes(command):
    assert refusal(BASH, command) is None


@pytest.mark.parametrize("command", [
    "cd /tmp\npkill -f server.py",
    "if true; then pkill -f server.py; fi",
    "pkill -TERM -f server.py",
    "sudo killall node",
    "ssh host 'date; pkill -f server.py'",
    "bash -c 'cd /tmp; killall node'",
    "bash <<'EOF'\nkillall node\nEOF",
])
def test_a_kill_by_name_is_refused_wherever_it_runs(command):
    assert "PID" in (refusal(BASH, command) or "")


# 45 more pauses, 1.6 h of waiting: they come after a first command.
@pytest.mark.parametrize("command", [
    "tail -2 out.log; sleep 400; grep -c done out.log",
    "gh pr comment 1 --body ok && sleep 330 && gh pr view 1",
    "python3 bench.py > out.log 2>&1 & sleep 60; cat out.log",
])
def test_a_long_pause_after_a_command_is_refused(command):
    assert "Fixed pause" in (refusal(WAIT, command) or "")


@pytest.mark.parametrize("command", [
    "(server --debug & p=$!; sleep 120; kill $p) | tail -4",   # a time limit, not a wait for a result
    "server & p=$!; sleep 90; kill $p",
    "for i in 1 2 3; do curl -s localhost && break; sleep 60; done; ls",
    "while ! test -f done; do\n  sleep 60\ndone",
    "make; (sleep 600; touch late) &",
    "echo 'then; sleep 600; ls'",
    "cat > wait.sh <<'EOF'\nls\nsleep 600\nEOF",
])
def test_a_time_limit_or_a_loop_passes(command):
    assert refusal(WAIT, command) is None
