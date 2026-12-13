"""Tests du garde Bash des règles mécaniques (stdlib unittest : pas de pytest sur le Mac)."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).with_name("guard-bash.py")


def lancer(commande):
    sortie = subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps({"tool_name": "Bash", "tool_input": {"command": commande}}),
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    return json.loads(sortie)["hookSpecificOutput"]["permissionDecisionReason"] if sortie else None


class GardeBash(unittest.TestCase):
    def test_signature_claude_dans_un_commit_est_refusee(self):
        self.assertIn("signature", lancer('git commit -m "fix: x\n\nCo-Authored-By: Claude Opus <noreply@anthropic.com>"'))

    def test_generated_with_dans_une_pr_est_refuse(self):
        self.assertIn("signature", lancer('gh pr create --body "ok\n\n🤖 Generated with [Claude Code](https://claude.com)"'))

    def test_commit_normal_passe(self):
        self.assertIsNone(lancer('git commit -m "feat: ajoute le garde"'))

    def test_pkill_f_est_refuse(self):
        self.assertIn("PID", lancer("pkill -f node"))

    def test_killall_est_refuse(self):
        self.assertIn("PID", lancer("sleep 1 && killall python3"))

    def test_kill_par_pid_passe(self):
        self.assertIsNone(lancer("kill 1234"))

    def test_force_push_nu_est_refuse(self):
        self.assertIn("force", lancer("git push --force origin ma-branche"))
        self.assertIn("force", lancer("git push -f"))

    def test_force_with_lease_passe(self):
        self.assertIsNone(lancer("git push --force-with-lease origin ma-branche"))

    def test_verrou_mkdir_point_virgule_rmdir_est_refuse(self):
        self.assertIn("verrou", lancer("mkdir /tmp/l && faire_un_truc ; rmdir /tmp/l"))

    def test_verrou_if_mkdir_passe(self):
        self.assertIsNone(lancer("if mkdir /tmp/l; then faire; rmdir /tmp/l; fi"))

    def test_mot_dans_une_chaine_grep_passe(self):
        self.assertIsNone(lancer("grep -rn 'pkill' docs/"))

    def test_jeton_de_repli_touche_a_la_main_est_refuse(self):
        for cmd in ("touch ~/.sf/deleguer/repli/s/x.json", "echo '{}' > $HOME/.sf/deleguer/repli/s/x.json",
                    "cd /tmp && cp a ~/.sf/deleguer/repli/s/", "mv x ~/.sf/deleguer/repli/s/y.json"):
            with self.subTest(cmd=cmd):
                self.assertIn("sf deleguer", lancer(cmd))

    def test_lire_ou_citer_deleguer_repli_passe(self):
        self.assertIsNone(lancer("grep -rn deleguer/repli hooks/"))
        self.assertIsNone(lancer('git commit -m "doc deleguer/repli"'))

    def test_sf_qui_nomme_deleguer_repli_passe(self):
        self.assertIsNone(lancer("sf deleguer chercher --dossier ~/w --brief b.md"))
        self.assertIsNone(lancer("  sf bilan --session"))

    def test_autre_outil_ignore(self):
        sortie = subprocess.run([sys.executable, str(HOOK)],
                                input=json.dumps({"tool_name": "Edit", "tool_input": {}}),
                                capture_output=True, text=True, check=True).stdout
        self.assertEqual(sortie, "")


if __name__ == "__main__":
    unittest.main()
