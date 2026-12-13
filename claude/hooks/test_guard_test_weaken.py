"""Tests du garde anti-affaiblissement de test (stdlib unittest : pas de pytest sur le Mac)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).with_name("guard-test-weaken.py")


def lancer(data):
    sortie = subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(data),
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return json.loads(sortie)["hookSpecificOutput"] if sortie else None


def edit(chemin, avant, apres):
    return {"tool_name": "Edit", "tool_input": {
        "file_path": str(chemin), "old_string": avant, "new_string": apres}}


class GardeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.racine = Path(self.tmp.name)
        (self.racine / ".git").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_retirer_une_assertion_python_est_refuse(self):
        r = lancer(edit(self.racine / "tests/test_x.py",
                        "    assert a == 1\n    assert b == 2\n", "    assert a == 1\n"))
        self.assertEqual(r["permissionDecision"], "deny")
        self.assertIn("tests/test_x.py", r["permissionDecisionReason"])

    def test_ajouter_un_skip_est_refuse(self):
        r = lancer(edit(self.racine / "src/app.test.ts",
                        "it('marche', () => {", "it.skip('marche', () => {"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_pytest_mark_skip_est_refuse(self):
        r = lancer(edit(self.racine / "test_y.py", "def test_a():", "@pytest.mark.skip\ndef test_a():"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_skip_robot_est_refuse(self):
        r = lancer(edit(self.racine / "tests/a.robot",
                        "    Should Be Equal    ${a}    1", "    Skip    flaky"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_ajouter_une_assertion_passe(self):
        self.assertIsNone(lancer(edit(self.racine / "tests/test_x.py",
                                      "    assert a\n", "    assert a\n    assert b\n")))

    def test_changer_la_valeur_attendue_passe(self):
        self.assertIsNone(lancer(edit(self.racine / "test_x.py", "assert a == 1", "assert a == 2")))

    def test_fichier_hors_test_passe(self):
        self.assertIsNone(lancer(edit(self.racine / "src/app.py", "assert a\n", "")))

    def test_write_qui_vide_un_test_existant_est_refuse(self):
        f = self.racine / "tests/test_z.py"
        f.parent.mkdir()
        f.write_text("def test_a():\n    assert 1\n    assert 2\n")
        r = lancer({"tool_name": "Write", "tool_input": {
            "file_path": str(f), "content": "def test_a():\n    pass\n"}})
        self.assertEqual(r["permissionDecision"], "deny")

    def test_write_nouveau_fichier_passe(self):
        self.assertIsNone(lancer({"tool_name": "Write", "tool_input": {
            "file_path": str(self.racine / "tests/test_neuf.py"), "content": "def test_a():\n    pass\n"}}))

    def test_chemin_declare_passe(self):
        (self.racine / ".claude").mkdir()
        (self.racine / ".claude/test-weaken-ok").write_text("tests/test_x.py\n")
        self.assertIsNone(lancer(edit(self.racine / "tests/test_x.py", "assert a\nassert b\n", "assert a\n")))

    def test_test_scope_du_garde_qa_n_exempte_pas(self):
        (self.racine / ".claude").mkdir()
        (self.racine / ".claude/test-scope").write_text("tests/test_x.py\n")
        r = lancer(edit(self.racine / "tests/test_x.py", "assert a\nassert b\n", "assert a\n"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_renommer_un_test_should_passe(self):
        self.assertIsNone(lancer(edit(self.racine / "a.test.ts",
                                      "it('should add', () => { expect(a).toBe(1) })",
                                      "it('adds', () => { expect(a).toBe(1) })")))

    def test_retirer_un_commentaire_passe(self):
        self.assertIsNone(lancer(edit(self.racine / "test_a.py",
                                      "# this should fail, assert later\nx = 1\n", "x = 1\n")))

    def test_docstring_skip_en_python_passe(self):
        self.assertIsNone(lancer(edit(self.racine / "test_a.py", "def f():\n",
                                      'def f():\n    """\n    skip header rows, then parse\n    """\n')))

    def test_skip_bats_est_refuse(self):
        r = lancer(edit(self.racine / "t/a.bats", "@test 'x' {\n  run f\n", "@test 'x' {\n  skip\n  run f\n"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_chemin_windows_est_protege(self):
        r = lancer(edit("C:\\proj\\tests\\test_a.py", "assert a == 1", "pass"))
        self.assertEqual(r["permissionDecision"], "deny")

    def test_multiedit_est_controle(self):
        r = lancer({"tool_name": "MultiEdit", "tool_input": {
            "file_path": str(self.racine / "test_a.py"),
            "edits": [{"old_string": "assert a", "new_string": ""}]}})
        self.assertEqual(r["permissionDecision"], "deny")

    def test_entree_illisible_ne_bloque_pas(self):
        sortie = subprocess.run([sys.executable, str(HOOK)], input="pas du json",
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(sortie, "")


if __name__ == "__main__":
    unittest.main()
