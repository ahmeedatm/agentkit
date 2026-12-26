"""Shell mistakes that kept coming back in 30 days of real sessions (about 22,000 commands), rewritten with neutral names.

Each case gives a command and says whether a guard must refuse it: what was refused by mistake counts as much as what got
through. The numbers in the comments are how often the pattern came up.
"""
import importlib.util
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


# Another program runs the command: a shell with grouped options or fed by its input, a container, xargs.
@pytest.mark.parametrize("command", [
    "bash -ce 'date; killall node'",
    "bash -ec 'date; killall node'",
    "bash -lc 'date; killall node'",
    "bash -c -e 'killall node'",
    "bash -euo pipefail -c 'killall node'",
    "bash --norc -co pipefail 'killall node'",
    "/bin/sh -xc 'killall node' > out.log 2>&1",
    "> out.log bash -c 'killall node'",
    "bash -s -- one two <<'EOF'\nkillall node\nEOF",
    "bash > out.log 2>&1 <<'EOF'\nkillall node\nEOF",
    "bash /dev/stdin <<'EOF'\nkillall node\nEOF",
    "bash <<< 'killall node'",
    "echo 'date; killall node' | bash",
    "cat <<'EOF' | sh\nkillall node\nEOF",
    "ssh host 'bash -s' <<'EOF'\nkillall node\nEOF",
    "docker exec box killall node",
    "docker exec -it -u root -e A=1 --workdir /app box sh -c 'date; killall node'",
    "docker exec -i box bash <<'EOF'\nkillall node\nEOF",
    "docker --context far container exec box killall node",
    "docker compose -f dev.yml exec -T web killall node",
    "docker run --rm -v /a:/b --name x image sh -ce 'killall node'",
    "podman exec -itu root box killall node",
    "kubectl -n dev exec -it pod -c main -- sh -c 'killall node'",
    "kubectl exec --stdin pod -- env A=1 killall node",
    "sudo -u root killall node",
    "command -p killall node",
    "echo node | xargs -n 1 killall",
])
def test_a_kill_run_by_another_program_is_refused(command):
    assert "PID" in (refusal(BASH, command) or "")


@pytest.mark.parametrize("command", [
    "docker exec box git push --force",
    "docker exec box bash -lc 'cd /app && git push -f'",
    "podman exec box git push --force",
    "kubectl exec pod -- git push --force",
    "tart exec vm git push --force",   # a virtual machine has its own processes, but the remote is shared
    "git -C /a -c user.name=x push -uf origin me",
    "git --git-dir /a/.git push origin me --force",
    "timeout -k 5 60 git push --force",
])
def test_a_bare_force_push_is_refused_wherever_it_runs(command):
    assert "force" in (refusal(BASH, command) or "")


# 2 times, a kill by name ran in a virtual machine: the sessions of this computer are out of its reach.
@pytest.mark.parametrize("command", [
    "tart exec vm sh -c 'date; killall node'",
    "limactl shell --workdir /a vm killall node",
    "multipass exec vm -- sudo pkill -f server.py",
])
def test_a_kill_inside_a_virtual_machine_passes(command):
    assert refusal(BASH, command) is None


@pytest.mark.parametrize("command", [
    "command -v killall",
    "command -v killall >/dev/null && echo yes",
    "sudo command -V killall",
    "type killall; which killall",
    "bash -n -c 'killall node'",
    "bash -nc 'killall node'",
    "sh -n <<'EOF'\nkillall node\nEOF",
    "bash -o noexec -c 'killall node'",
    "bash run.sh <<'EOF'\nkillall node\nEOF",
    "git log -- push -f",
    "git log --grep push -f",
    "git -C push log -f",
    "git stash push -f",
    "git push origin me -- -f",
    "git push -o force origin me",
    "docker exec box git log -- push -f",
    "docker logs -f box",
])
def test_a_lookup_a_syntax_check_or_another_git_command_passes(command):
    assert refusal(BASH, command) is None


# What runs inside another shell does not change what comes just before the `rmdir`.
@pytest.mark.parametrize("command", [
    "mkdir lock && sh -c 'echo ok'; rmdir lock",
    "mkdir lock && docker exec box make; rmdir lock",
    "mkdir lock && echo $(date; ls); rmdir lock",
    "mkdir lock && (make; ls); rmdir lock",
    "mkdir lock && { make && ls; }; rmdir lock",
    "sh -c 'mkdir lock && make; rmdir lock'",
])
def test_a_lock_removed_after_a_failure_is_refused(command):
    assert "lock" in (refusal(BASH, command) or "")


@pytest.mark.parametrize("command", [
    "mkdir lock && sh -c 'date; echo ok' && rmdir lock",
    "mkdir lock && sh -c 'echo ok;' && rmdir lock",
    "mkdir lock && echo $(date; ls) && rmdir lock",
])
def test_a_lock_removed_only_on_success_passes(command):
    assert refusal(BASH, command) is None


# 38 pauses, 1.6 h of waiting: they come after a first command.
@pytest.mark.parametrize("command", [
    "tail -2 out.log; sleep 400; grep -c done out.log",
    "gh pr comment 1 --body ok && sleep 330 && gh pr view 1",
    "python3 bench.py > out.log 2>&1 & sleep 60; cat out.log",
    "sleep 60; kill -0 \"$pid\"",   # looks at the process, does not stop it
    "server & sleep 90; kill -s 0 $!",
    "server & sleep 90; kill -n 0 $!",
    "sleep 60; kill -l",
    "sleep 60; kill -USR1 $pid",
    "kill $old; sleep 60; ls",
    "timeout 300 sleep 600",
    "timeout 0 sleep 600",   # 0: no limit
    "sudo -u me sleep 600",
])
def test_a_long_pause_after_a_command_is_refused(command):
    assert "Fixed pause" in (refusal(WAIT, command) or "")


@pytest.mark.parametrize("command", [
    "(server --debug & p=$!; sleep 120; kill $p) | tail -4",   # a time limit, not a wait for a result
    "server & p=$!; sleep 90; kill $p",
    "server & p=$!; sleep 90; kill -9 $p",
    "server & p=$!; sleep 90; kill -s TERM $p",
    "server & p=$!; sleep 90; kill -SIGINT -- -$p",
    "server & p=$!; sleep 90; kill -0 $p && kill $p",
    "timeout 2 sleep 600",
    "timeout -k 5 --signal KILL 2s sleep 600; ls",
    "timeout 300 timeout 2 sleep 600",
    "timeout $limit sleep 600",
    "for i in 1 2 3; do curl -s localhost && break; sleep 60; done; ls",
    "while ! test -f done; do\n  sleep 60\ndone",
    "make; (sleep 600; touch late) &",
    "echo 'then; sleep 600; ls'",
    "cat > wait.sh <<'EOF'\nls\nsleep 600\nEOF",
])
def test_a_time_limit_or_a_loop_passes(command):
    assert refusal(WAIT, command) is None


def test_each_pause_does_not_read_the_rest_of_the_line_again():
    """The harness kills a slow hook and lets the command through. Counts the steps read, which a busy computer does not change."""
    assert "Fixed pause" in (refusal(WAIT, "sleep 60 &\n" * 500 + "wait") or "")
    spec = importlib.util.spec_from_file_location("guard_wait", HERE / WAIT)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    reads = []

    class Step:
        nested, looped, after, limit = False, False, "&", None

        @property
        def words(self):
            reads.append(1)
            return ["sleep", "600"]
    guard.commands = lambda line: [Step() for _ in range(500)]
    assert guard.long_pause("") is False
    assert len(reads) <= 500 * 5


@pytest.mark.parametrize("launcher", ["docker exec box ", "xargs "])
def test_a_long_chain_of_launchers_is_not_read_again_at_each_one(launcher):
    """Same reason: every launcher would read all the ones after it."""
    sys.path.insert(0, str(HERE))
    from shell_lex import commands
    assert len(list(commands(launcher * 1000 + "ls"))) < 10
