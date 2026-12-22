"""Tests of the Bash guard for mechanical rules (stdlib unittest: no pytest on the Mac)."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).with_name("guard-bash.py")


def run_cmd(command):
    output = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return json.loads(output)["hookSpecificOutput"]["permissionDecisionReason"] if output else None


class BashGuard(unittest.TestCase):
    def test_claude_signature_in_a_commit_is_denied(self):
        self.assertIn("signature", run_cmd('git commit -m "fix: x\n\nCo-Authored-By: Claude Opus <noreply@anthropic.com>"'))

    def test_generated_with_in_a_pr_is_denied(self):
        self.assertIn("signature", run_cmd('gh pr create --body "ok\n\n🤖 Generated with [Claude Code](https://claude.com)"'))

    def test_normal_commit_passes(self):
        self.assertIsNone(run_cmd('git commit -m "feat: add the guard"'))

    def test_pkill_f_is_denied(self):
        self.assertIn("PID", run_cmd("pkill -f node"))

    def test_killall_is_denied(self):
        self.assertIn("PID", run_cmd("sleep 1 && killall python3"))

    def test_kill_by_pid_passes(self):
        self.assertIsNone(run_cmd("kill 1234"))

    def test_bare_force_push_is_denied(self):
        self.assertIn("force", run_cmd("git push --force origin my-branch"))
        self.assertIn("force", run_cmd("git push -f"))

    def test_force_with_lease_passes(self):
        self.assertIsNone(run_cmd("git push --force-with-lease origin my-branch"))

    def test_mkdir_semicolon_rmdir_lock_is_denied(self):
        self.assertIn("lock", run_cmd("mkdir /tmp/l && do_something ; rmdir /tmp/l"))

    def test_if_mkdir_lock_passes(self):
        self.assertIsNone(run_cmd("if mkdir /tmp/l; then run; rmdir /tmp/l; fi"))

    def test_word_inside_a_grep_string_passes(self):
        self.assertIsNone(run_cmd("grep -rn 'pkill' docs/"))

    def test_other_tool_is_ignored(self):
        output = subprocess.run([sys.executable, str(HOOK)],
                                input=json.dumps({"tool_name": "Edit", "tool_input": {}}),
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(output, "")


if __name__ == "__main__":
    unittest.main()
