"""Tests de sf_passeur.py avec un faux `sf` : python3 -m unittest .../test_sf_passeur.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sf_passeur.py")

FAUX_SF = """#!/bin/bash
# faux sf : SF_CODE = code de sortie, SF_ACTION = commande jouée dans le dossier, SF_RAPPORT = texte du rapport
echo "$@" >> "$SF_LOG"
if [ "$1" = preuve ]; then exit 0; fi
if [ "$1" = deleguer ]; then
  while [ $# -gt 0 ]; do case "$1" in --dossier) D="$2";; --brief) B="$2";; esac; shift; done
  cat "$B" >> "$SF_LOG.brief"
  [ -n "$SF_ACTION" ] && (cd "$D" && eval "$SF_ACTION")
  if [ "${SF_CODE:-0}" != 0 ]; then echo "REPLI quota" ; exit "$SF_CODE"; fi
  mkdir -p "$HOME/rap/42"; printf '%s\\n' "$SF_RAPPORT" > "$HOME/rap/42/rapport.md"
  echo "deleguer 42-x : role -> gemini-test, 3 s, rapport $HOME/rap/42/rapport.md"
fi
"""


def rapport(resume="fait", fait_cle="x", modele="gemini-test"):
    return f"# r 42\nmodèle : {modele} · durée : 3 s\nrésumé : {resume}\nfait clé : {fait_cle}\nlimites : aucune\nfichiers changés (0) :"


class Cas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.home = os.path.join(self.tmp, "home")
        self.bin = os.path.join(self.tmp, "bin")
        self.depot = os.path.join(self.tmp, "depot")
        for d in (self.home, self.bin, self.depot):
            os.makedirs(d)
        sf = os.path.join(self.bin, "sf")
        with open(sf, "w") as f:
            f.write(FAUX_SF)
        os.chmod(sf, 0o755)
        self.log = os.path.join(self.tmp, "sf.log")
        for c in (["init", "-q"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
            subprocess.run(["git", "-C", self.depot, *c], check=True)
        with open(os.path.join(self.depot, "a.py"), "w") as f:
            f.write("x = 1\ny = 2\nz = 3\n")
        subprocess.run(["git", "-C", self.depot, "add", "."], check=True)
        subprocess.run(["git", "-C", self.depot, "commit", "-qm", "init"], check=True)

    def lancer(self, role="relire", extra=(), brief="fais ceci", env=None, sans_sf=False, attendu="1"):
        e = {
            "PATH": ("" if sans_sf else self.bin + ":") + "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
            "HOME": self.home, "SF_LOG": self.log, "CLAUDE_CODE_SESSION_ATTENDED": attendu,
        }
        e.update(env or {})
        r = subprocess.run([sys.executable, SCRIPT, role, *extra], input=brief, capture_output=True, text=True, cwd=self.depot, env=e)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def journal(self):
        if not os.path.exists(self.log):
            return ""
        with open(self.log) as f:
            return f.read()

    # garde-fous
    def test_sf_absent(self):
        # `sf` du Mac de l'utilisateur absent du PATH réduit : on teste avec un PATH sans le faux sf ni le vrai
        r = self.lancer(sans_sf=True, env={"PATH": "/usr/bin:/bin"})
        self.assertEqual(r["statut"], "indisponible")

    def test_desactive(self):
        os.makedirs(os.path.join(self.home, ".sf", "deleguer"))
        open(os.path.join(self.home, ".sf", "deleguer", "desactive"), "w").close()
        r = self.lancer()
        self.assertEqual(r["statut"], "indisponible")
        self.assertNotIn("deleguer", self.journal())

    def test_session_non_interactive(self):
        r = self.lancer(attendu="")
        self.assertEqual(r["statut"], "indisponible")
        self.assertEqual(self.journal(), "")

    def test_brief_vide(self):
        self.assertEqual(self.lancer(brief="  \n")["statut"], "indisponible")

    def test_appel_faux(self):
        r = subprocess.run([sys.executable, SCRIPT, "nimporte"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    # codes de sf
    def test_repli(self):
        r = self.lancer(env={"SF_CODE": "3"})
        self.assertEqual(r["statut"], "repli")
        self.assertNotIn("preuve", self.journal())

    def test_code_2(self):
        r = self.lancer(env={"SF_CODE": "2"})
        self.assertEqual(r["statut"], "indisponible")

    def test_auteur_et_brief(self):
        self.lancer(extra=["--auteur", "google"], brief="BRIEF SECRET", env={"SF_RAPPORT": rapport(fait_cle="aucun défaut")})
        self.assertIn("--auteur google", self.journal())
        self.assertIn("BRIEF SECRET", open(self.log + ".brief").read())

    def test_auteur_inconnu_ecarte(self):
        self.lancer(extra=["--auteur", "x; rm -rf /"], env={"SF_RAPPORT": rapport(fait_cle="aucun défaut")})
        self.assertNotIn("--auteur", self.journal())

    # relire
    def test_relire_aucun_defaut(self):
        r = self.lancer(env={"SF_RAPPORT": rapport(fait_cle="aucun défaut trouvé")})
        self.assertEqual((r["statut"], r["findings"], r["modele"]), ("rapport", [], "gemini-test"))
        self.assertIn("preuve 42-x vert", self.journal())

    def test_relire_problemes_valides(self):
        fc = "a.py:2 | haute | bug | entrée 0 | corriger\n- a.py:3 | basse | style | s | "
        r = self.lancer(env={"SF_RAPPORT": rapport(fait_cle=fc)})
        self.assertEqual(r["statut"], "rapport")
        self.assertEqual([(f["fichier"], f["ligne"], f["gravite"]) for f in r["findings"]], [("a.py", 2, "haute"), ("a.py", 3, "basse")])
        self.assertEqual(r["findings"][0]["correction"], "corriger")

    def test_relire_fichier_inconnu_rouge(self):
        r = self.lancer(env={"SF_RAPPORT": rapport(fait_cle="zzz.py:1 | haute | bug | s | c")})
        self.assertEqual(r["statut"], "rouge")
        self.assertIn("preuve 42-x rouge", self.journal())

    def test_relire_ligne_hors_fichier_rouge(self):
        r = self.lancer(env={"SF_RAPPORT": rapport(fait_cle="a.py:99 | haute | bug | s | c")})
        self.assertEqual(r["statut"], "rouge")

    def test_relire_prose_rouge(self):
        r = self.lancer(env={"SF_RAPPORT": rapport(fait_cle="le code a des soucis à plusieurs endroits")})
        self.assertEqual(r["statut"], "rouge")

    # ecrire
    def test_ecrire_vert_avec_test(self):
        action = "printf 'def f(): return 1\\n' > b.py; printf 'import unittest\\nimport b\\nclass T(unittest.TestCase):\\n    def test_f(self): self.assertEqual(b.f(), 1)\\n' > test_b.py"
        r = self.lancer("ecrire", env={"SF_ACTION": action, "SF_RAPPORT": rapport()})
        self.assertEqual(r["statut"], "rapport", r)
        self.assertIn("tests verts", r["resume"])
        self.assertIn("preuve 42-x vert", self.journal())

    def test_ecrire_test_rouge(self):
        action = "printf 'import unittest\\nclass T(unittest.TestCase):\\n    def test_f(self): self.assertEqual(1, 2)\\n' > test_c.py"
        r = self.lancer("ecrire", env={"SF_ACTION": action, "SF_RAPPORT": rapport()})
        self.assertEqual(r["statut"], "rouge")
        self.assertIn("tests rouges", r["resume"])

    def test_ecrire_rien_change_rouge(self):
        r = self.lancer("ecrire", env={"SF_RAPPORT": rapport()})
        self.assertEqual(r["statut"], "rouge")
        self.assertIn("n'a pas changé", r["resume"])

    def test_ecrire_fichier_deja_non_suivi_modifie(self):
        # le faux rouge du 2026-12-12 : un fichier déjà non suivi dont le contenu change doit compter comme changé
        open(os.path.join(self.depot, "neuf.txt"), "w").write("v1\n")
        r = self.lancer("ecrire", env={"SF_ACTION": "echo v2 > neuf.txt", "SF_RAPPORT": rapport()})
        self.assertEqual(r["statut"], "rapport", r)

    def test_ecrire_teste_le_test_du_fichier_source(self):
        # a.py change, test_a.py existe déjà et n'a pas changé : il est lancé, et ici il échoue
        open(os.path.join(self.depot, "test_a.py"), "w").write("import unittest\nclass T(unittest.TestCase):\n    def test_a(self): self.fail('rouge')\nif __name__ == '__main__': unittest.main()\n")
        subprocess.run(["git", "-C", self.depot, "add", "."], check=True)
        subprocess.run(["git", "-C", self.depot, "commit", "-qm", "t"], check=True)
        r = self.lancer("ecrire", env={"SF_ACTION": "echo 'x = 9' >> a.py", "SF_RAPPORT": rapport()})
        self.assertEqual(r["statut"], "rouge", r)

    def test_ecrire_commande_de_tests_donnee(self):
        r = self.lancer("ecrire", extra=["--tests", "exit 1"], env={"SF_ACTION": "echo y >> a.py", "SF_RAPPORT": rapport()})
        self.assertEqual(r["statut"], "rouge")
        r = self.lancer("ecrire", extra=["--tests", "true"], env={"SF_ACTION": "echo y >> a.py", "SF_RAPPORT": rapport()})
        self.assertEqual(r["statut"], "rapport")


if __name__ == "__main__":
    unittest.main()
