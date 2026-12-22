"""Tests of the guard against weakening tests (stdlib unittest: no pytest on the Mac)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).with_name("guard-test-weaken.py")


def run_cmd(data):
    output = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(data),
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return json.loads(output)["hookSpecificOutput"] if output else None


def edit(path, before, after):
    return {"tool_name": "Edit", "tool_input": {
        "file_path": str(path), "old_string": before, "new_string": after}}


class GuardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".git").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_removing_a_python_assertion_is_denied(self):
        r = run_cmd(edit(self.root / "tests/test_x.py",
                        "    assert a == 1\n    assert b == 2\n", "    assert a == 1\n"))
        self.assertEqual(r["permissionDecision"], "deny")
        self.assertIn("tests/test_x.py", r["permissionDecisionReason"])

    def test_adding_a_skip_is_denied(self):
        r = run_cmd(edit(self.root / "src/app.test.ts",
                        "it('works', () => {", "it.skip('works', () => {"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_pytest_mark_skip_is_denied(self):
        r = run_cmd(edit(self.root / "test_y.py", "def test_a():", "@pytest.mark.skip\ndef test_a():"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_robot_skip_is_denied(self):
        r = run_cmd(edit(self.root / "tests/a.robot",
                        "    Should Be Equal    ${a}    1", "    Skip    flaky"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_adding_an_assertion_passes(self):
        self.assertIsNone(run_cmd(edit(self.root / "tests/test_x.py",
                                      "    assert a\n", "    assert a\n    assert b\n")))

    def test_changing_the_expected_value_passes(self):
        self.assertIsNone(run_cmd(edit(self.root / "test_x.py", "assert a == 1", "assert a == 2")))

    def test_non_test_file_passes(self):
        self.assertIsNone(run_cmd(edit(self.root / "src/app.py", "assert a\n", "")))

    def test_write_emptying_an_existing_test_is_denied(self):
        f = self.root / "tests/test_z.py"
        f.parent.mkdir()
        f.write_text("def test_a():\n    assert 1\n    assert 2\n")
        r = run_cmd({"tool_name": "Write", "tool_input": {
            "file_path": str(f), "content": "def test_a():\n    pass\n"}})
        self.assertEqual(r["permissionDecision"], "deny")

    def test_write_of_a_new_file_passes(self):
        self.assertIsNone(run_cmd({"tool_name": "Write", "tool_input": {
            "file_path": str(self.root / "tests/test_new.py"), "content": "def test_a():\n    pass\n"}}))

    def test_declared_path_passes(self):
        (self.root / ".claude").mkdir()
        (self.root / ".claude/test-weaken-ok").write_text("tests/test_x.py\n")
        self.assertIsNone(run_cmd(edit(self.root / "tests/test_x.py", "assert a\nassert b\n", "assert a\n")))

    def test_qa_guard_test_scope_does_not_exempt(self):
        (self.root / ".claude").mkdir()
        (self.root / ".claude/test-scope").write_text("tests/test_x.py\n")
        r = run_cmd(edit(self.root / "tests/test_x.py", "assert a\nassert b\n", "assert a\n"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_renaming_a_should_test_passes(self):
        self.assertIsNone(run_cmd(edit(self.root / "a.test.ts",
                                      "it('should add', () => { expect(a).toBe(1) })",
                                      "it('adds', () => { expect(a).toBe(1) })")))

    def test_removing_a_comment_passes(self):
        self.assertIsNone(run_cmd(edit(self.root / "test_a.py",
                                      "# this should fail, assert later\nx = 1\n", "x = 1\n")))

    def test_python_docstring_skip_passes(self):
        self.assertIsNone(run_cmd(edit(self.root / "test_a.py", "def f():\n",
                                      'def f():\n    """\n    skip header rows, then parse\n    """\n')))

    def test_bats_skip_is_denied(self):
        r = run_cmd(edit(self.root / "t/a.bats", "@test 'x' {\n  run f\n", "@test 'x' {\n  skip\n  run f\n"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_windows_path_is_protected(self):
        r = run_cmd(edit("C:\\proj\\tests\\test_a.py", "assert a == 1", "pass"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_multiedit_is_checked(self):
        r = run_cmd({"tool_name": "MultiEdit", "tool_input": {
            "file_path": str(self.root / "test_a.py"),
            "edits": [{"old_string": "assert a", "new_string": ""}]}})
        self.assertEqual(r["permissionDecision"], "deny")

    def test_unreadable_input_does_not_block(self):
        output = subprocess.run([sys.executable, str(HOOK)], input="not json",
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(output, "")


if __name__ == "__main__":
    unittest.main()
