"""Tests du hook guard-delegation (stdlib unittest). Tout se passe dans un SF_HOME temporaire,
avec un faux `sf` dans le PATH : rien ne touche au vrai ~/.sf."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOOK = Path(__file__).with_name("guard-delegation.py")
SESSION = "sess-1"
TABLE = {"code-scout": "chercher", "implementer": "ecrire", "code-reviewer": "relire",
         "researcher": "rechercher"}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        faux_sf = self.bin / "sf"
        faux_sf.write_text("#!/bin/sh\nexit 0\n")
        faux_sf.chmod(0o755)
        self.sf_home = self.tmp / "sf"
        self.base = self.sf_home / "deleguer"
        self.env = {"PATH": f"{self.bin}:/usr/bin:/bin", "SF_HOME": str(self.sf_home),
                    "CLAUDE_CODE_SESSION_ATTENDED": "1", "HOME": str(self.tmp)}

    def lancer(self, agent, session=SESSION, env=None, brut=None, outil="Agent"):
        entree = brut if brut is not None else json.dumps({
            "tool_name": outil, "session_id": session, "cwd": "/w/arbre",
            "tool_input": {"subagent_type": agent, "prompt": "cherche X"}})
        p = subprocess.run([sys.executable, str(HOOK)], input=entree, capture_output=True, text=True,
                           env=self.env if env is None else env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None

    def poser_jeton(self, ident="abc", role="chercher", session=SESSION, journal=True, age=0, issue="repli"):
        dossier = self.base / "repli" / session
        dossier.mkdir(parents=True, exist_ok=True)
        jeton = dossier / f"{ident}.json"
        jeton.write_text(json.dumps({"id": ident, "role": role}))
        if age:
            vieux = time.time() - age
            os.utime(jeton, (vieux, vieux))
        if journal:
            with open(self.base / "journal.jsonl", "a") as f:
                f.write(json.dumps({"id": ident, "role": role, "issue": issue}) + "\n")
        return jeton

    def carnet(self):
        chemin = self.base / "hook.jsonl"
        return [json.loads(x) for x in chemin.read_text().splitlines()] if chemin.exists() else []


class Refus(Base):
    def test_chaque_agent_route_est_refuse_avec_son_role(self):
        for agent, role in TABLE.items():
            for nom in (agent, "agentkit:" + agent):
                with self.subTest(nom=nom):
                    sortie = self.lancer(nom)
                    self.assertEqual(sortie["permissionDecision"], "deny")
                    self.assertIn(f"sf deleguer {role} --dossier /w/arbre --brief", sortie["permissionDecisionReason"])
                    self.assertIn("REPLI", sortie["permissionDecisionReason"])
                    self.assertIn("sf preuve", sortie["permissionDecisionReason"])

    def test_outil_task_est_refuse_aussi(self):
        self.assertEqual(self.lancer("agentkit:code-scout", outil="Task")["permissionDecision"], "deny")

    def test_refus_ecrit_au_carnet_sans_texte(self):
        self.lancer("agentkit:code-scout")
        (ligne,) = self.carnet()
        self.assertEqual((ligne["role"], ligne["session"], ligne["decision"]), ("chercher", SESSION, "refus"))
        self.assertEqual(set(ligne), {"ts", "role", "session", "decision"})


class Passe(Base):
    def test_agent_non_route_passe(self):
        for agent in ("debugger", "agentkit:planner", "designkit:autre", "agentkit:security-reviewer", "", "inconnu"):
            with self.subTest(agent=agent):
                self.assertIsNone(self.lancer(agent))
        self.assertEqual(self.carnet(), [])

    def test_autre_outil_passe(self):
        self.assertIsNone(self.lancer("agentkit:code-scout", outil="Bash"))

    def test_sf_absent_passe(self):
        env = dict(self.env, PATH="/usr/bin:/bin")
        self.assertIsNone(self.lancer("agentkit:code-scout", env=env))
        self.assertFalse(self.base.exists())

    def test_session_non_interactive_passe(self):
        for valeur in ("0", ""):
            with self.subTest(valeur=valeur):
                self.assertIsNone(self.lancer("agentkit:code-scout", env=dict(self.env, CLAUDE_CODE_SESSION_ATTENDED=valeur)))
        env = {k: v for k, v in self.env.items() if k != "CLAUDE_CODE_SESSION_ATTENDED"}
        self.assertIsNone(self.lancer("agentkit:code-scout", env=env))

    def test_fichier_desactive_passe(self):
        self.base.mkdir(parents=True)
        (self.base / "desactive").write_text("")
        self.assertIsNone(self.lancer("agentkit:code-scout"))
        self.assertEqual(self.carnet(), [])

    def test_entree_illisible_passe(self):
        self.assertIsNone(self.lancer(None, brut="pas du json"))
        self.assertIsNone(self.lancer(None, brut="[1, 2]"))
        self.assertIsNone(self.lancer(None, brut=json.dumps({"tool_name": "Agent", "tool_input": "x"})))

    def test_erreur_de_lecture_passe(self):
        self.poser_jeton()
        (self.base / "journal.jsonl").write_bytes(b"\xff\xfe pas de l'utf-8\n")
        self.assertIsNone(self.lancer("agentkit:code-scout"))


class Jeton(Base):
    def test_jeton_valide_passe_une_fois_puis_refus(self):
        jeton = self.poser_jeton()
        self.assertIsNone(self.lancer("agentkit:code-scout"))
        self.assertFalse(jeton.exists())
        self.assertTrue(jeton.with_suffix(".utilise").exists())
        self.assertEqual(self.lancer("agentkit:code-scout")["permissionDecision"], "deny")
        self.assertEqual([c["decision"] for c in self.carnet()], ["repli", "refus"])

    def test_jeton_sans_ligne_de_journal_ne_passe_pas(self):
        jeton = self.poser_jeton(journal=False)
        self.assertEqual(self.lancer("agentkit:code-scout")["permissionDecision"], "deny")
        self.assertTrue(jeton.exists())

    def test_journal_dont_l_issue_n_est_pas_repli_ne_passe_pas(self):
        self.poser_jeton(issue="ok")
        self.assertEqual(self.lancer("agentkit:code-scout")["permissionDecision"], "deny")

    def test_jeton_d_un_autre_role_ne_passe_pas(self):
        self.poser_jeton(role="relire")
        self.assertEqual(self.lancer("agentkit:code-scout")["permissionDecision"], "deny")
        self.assertIsNone(self.lancer("agentkit:code-reviewer"))

    def test_jeton_perime_ne_passe_pas(self):
        self.poser_jeton(age=31 * 60)
        self.assertEqual(self.lancer("agentkit:code-scout")["permissionDecision"], "deny")

    def test_jeton_d_une_autre_session_ne_passe_pas(self):
        self.poser_jeton(session="autre")
        self.assertEqual(self.lancer("agentkit:code-scout")["permissionDecision"], "deny")

    def test_session_sans_id_utilise_l_environnement(self):
        self.poser_jeton(session="env-7")
        entree = json.dumps({"tool_name": "Agent", "tool_input": {"subagent_type": "agentkit:code-scout"}})
        env = dict(self.env, CLAUDE_CODE_SESSION_ID="env-7")
        self.assertIsNone(self.lancer(None, brut=entree, env=env))

    def test_identifiant_de_session_hostile_est_refuse(self):
        # jeton valide posé dans repli/ lui-même : seul le contrôle du nom de session l'écarte
        self.poser_jeton(session=".")
        self.assertEqual(self.lancer("agentkit:code-scout", session="..")["permissionDecision"], "deny")
        self.assertEqual(self.lancer("agentkit:code-scout", session="../repli/.")["permissionDecision"], "deny")

    def test_jeton_qui_n_est_pas_un_objet_est_ignore(self):
        jeton = self.poser_jeton()
        jeton.write_text("[]")
        self.assertEqual(self.lancer("agentkit:code-scout")["permissionDecision"], "deny")
        self.assertTrue(jeton.exists())

    def test_role_pris_dans_le_journal_si_le_jeton_n_en_a_pas(self):
        jeton = self.poser_jeton()
        jeton.write_text("{}")
        self.assertIsNone(self.lancer("agentkit:code-scout"))

    def test_role_du_jeton_contredit_par_le_journal_ne_passe_pas(self):
        jeton = self.poser_jeton(role="relire")
        jeton.write_text(json.dumps({"role": "chercher"}))
        self.assertEqual(self.lancer("agentkit:code-scout")["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
