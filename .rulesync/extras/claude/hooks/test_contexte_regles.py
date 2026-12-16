"""Tests de hooks/contexte.py : détection boulot/perso, découpe des règles en morceaux,
journal, fail-open. Stdlib unittest ; tout dans des dossiers temporaires."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("contexte.py")
PLUGIN = SCRIPT.parent.parent
os.environ["AGENTKIT_HOTE_BOULOT"] = "gitlab.exemple.test"   # l'hôte du contexte « boulot » vient de l'environnement
spec = importlib.util.spec_from_file_location("agentkit_contexte", SCRIPT)
contexte = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contexte)

GIT = shutil.which("git")


def git(dossier, *args):
    subprocess.run([GIT, "-C", str(dossier)] + list(args), check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.home = self.tmp / "home"
        self.home.mkdir()
        # mini plugin : le script copié, des règles connues, une liste de dossiers de travail
        self.plugin = self.tmp / "plugin"
        (self.plugin / "hooks").mkdir(parents=True)
        shutil.copy(str(SCRIPT), str(self.plugin / "hooks" / "contexte.py"))
        for ctx, noms in (("commun", ("a.md", "b.md")), ("perso", ("p.md",)), ("boulot", ("w.md",))):
            (self.plugin / "rules" / ctx).mkdir(parents=True)
            for n in noms:
                (self.plugin / "rules" / ctx / n).write_text("# %s/%s\nligne un\nligne deux\n" % (ctx, n), encoding="utf-8")
        (self.plugin / "rules" / "canal").mkdir()
        for c in ("orca", "terminal"):
            (self.plugin / "rules" / "canal" / ("%s.md" % c)).write_text("# canal/%s\nrègle du canal\n" % c, encoding="utf-8")
        (self.plugin / "contexte-boulot.txt").write_text("# dossiers de travail\n~/travail\n", encoding="utf-8")

    def depot(self, nom, remote=None):
        d = self.tmp / nom
        d.mkdir(parents=True, exist_ok=True)
        git(d, "init", "-q")
        if remote:
            git(d, "remote", "add", "origin", remote)
        return d

    def lancer(self, morceau, charge, plugin=None, cwd=None, env=None, args=()):
        # environnement maîtrisé : aucune variable d'IDE héritée du poste qui lance les tests
        base = {k: v for k, v in os.environ.items()
                if not (k.startswith("ORCA_") or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"))}
        env = dict(base, HOME=str(self.home), **(env or {}))
        p = subprocess.run([sys.executable, str((plugin or self.plugin) / "hooks" / "contexte.py"), "--morceau", str(morceau)] + list(args),
                           input=charge if isinstance(charge, str) else json.dumps(charge),
                           capture_output=True, text=True, env=env, cwd=str(cwd or self.tmp))
        sortie = json.loads(p.stdout)["hookSpecificOutput"] if p.stdout.strip() else None
        return p, sortie


class TestDetection(Base):
    def detecter(self, cwd):
        return contexte.detecter(str(cwd), self.plugin, home=str(self.home))

    def test_remote_exemple_https_et_ssh(self):
        for url in ("https://gitlab.exemple.test/softwares/products/uem", "git@gitlab.exemple.test:dev/robot-framework.git"):
            d = self.depot("r%d" % len(url), url)
            ctx, motif = self.detecter(d)
            self.assertEqual(ctx, "boulot", url)
            self.assertIn("gitlab.exemple.test", motif)

    def test_remote_exemple_depuis_un_sous_dossier(self):
        d = self.depot("r", "https://gitlab.exemple.test/x/y")
        (d / "src" / "a").mkdir(parents=True)
        self.assertEqual(self.detecter(d / "src" / "a")[0], "boulot")

    def test_remote_github_est_perso(self):
        d = self.depot("g", "https://github.com/exemple/x.git")
        self.assertEqual(self.detecter(d)[0], "perso")

    def test_hote_qui_ressemble_a_exemple_est_perso(self):
        d = self.depot("l", "https://gitlab.exemple.test.example.com/x/y")
        self.assertEqual(self.detecter(d)[0], "perso")

    def test_depot_sans_remote_est_perso(self):
        self.assertEqual(self.detecter(self.depot("n"))[0], "perso")

    def test_dossier_connu_et_ses_sous_dossiers_sont_boulot(self):
        connu = self.home / "travail"
        (connu / "projet" / "src").mkdir(parents=True)
        for d in (connu, connu / "projet" / "src"):
            ctx, motif = self.detecter(d)
            self.assertEqual(ctx, "boulot")
            self.assertIn("travail", motif)

    def test_dossier_voisin_du_dossier_connu_est_perso(self):
        autre = self.home / "travail-perso"
        autre.mkdir()
        self.assertEqual(self.detecter(autre)[0], "perso")

    def test_dossier_inconnu_sans_git_est_perso(self):
        self.assertEqual(self.detecter(self.tmp)[0], "perso")

    def test_liste_absente_est_vide(self):
        (self.plugin / "contexte-boulot.txt").unlink()
        self.assertEqual(self.detecter(self.tmp)[0], "perso")


class TestCanal(Base):
    CAS = (({"ORCA_TERMINAL_HANDLE": "h"}, "orca"),
           ({"ORCA_CLI_COMMAND": "/x/orca"}, "orca"),
           ({"TERM_PROGRAM": "Orca"}, "orca"),
           ({"TERM_PROGRAM": "iTerm.app", "ORCA_TERMINAL_HANDLE": ""}, "terminal"),
           ({}, "terminal"))

    def charge(self, **extra):
        return dict({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(self.tmp)}, **extra)

    def test_detection_du_canal(self):
        for env, attendu in self.CAS:
            self.assertEqual(contexte.detecter_canal(env)[0], attendu, env)

    def test_seule_la_regle_du_canal_est_injectee_apres_commun_et_perso(self):
        for env, canal in self.CAS:
            p, out = self.lancer(0, self.charge(), env=env)
            texte = out["additionalContext"]
            self.assertTrue(texte.startswith("Contexte : perso ("), texte[:60])
            self.assertIn(" \u00b7 canal %s \u00b7 partie 01/01\n" % canal, texte.splitlines()[0] + "\n")
            self.assertIn("# canal/%s\n" % canal, texte, env)
            for autre in {"orca", "terminal"} - {canal}:
                self.assertNotIn("# canal/%s\n" % autre, texte, env)
            self.assertLess(texte.index("# perso/p.md"), texte.index("## Règles : canal/%s.md" % canal))

    def test_perso_seul_n_injecte_pas_de_canal(self):
        p, out = self.lancer(0, self.charge(), env={"ORCA_CLI_COMMAND": "/x/orca"}, args=("--perso-seul",))
        self.assertIn("# perso/p.md", out["additionalContext"])
        self.assertNotIn("# canal/", out["additionalContext"])
        self.assertNotIn("# commun/", out["additionalContext"])

    def test_le_journal_porte_le_canal(self):
        self.lancer(0, self.charge(), env={"ORCA_CLI_COMMAND": "/x/orca"})
        e = json.loads((self.home / ".local/state/agentkit/contexte.jsonl").read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(e["canal"], "orca")

    def test_regle_de_canal_absente_ne_casse_rien(self):
        (self.plugin / "rules" / "canal" / "orca.md").unlink()
        p, out = self.lancer(0, self.charge(), env={"ORCA_CLI_COMMAND": "/x/orca"})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("canal orca", out["additionalContext"])
        self.assertIn("# commun/a.md", out["additionalContext"])

    def test_le_dossier_canal_n_est_pas_un_contexte(self):
        noms = [n for n, _ in contexte.regles(self.plugin, ("commun", "perso"))]
        self.assertFalse(any(n.startswith("canal/") for n in noms))


class TestRacineDuPlugin(unittest.TestCase):
    def test_la_variable_est_remplacee_par_la_racine(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "rules" / "commun").mkdir(parents=True)
            (Path(d) / "rules" / "commun" / "a.md").write_text("Lance ${CLAUDE_PLUGIN_ROOT}/scripts/x.sh\n", encoding="utf-8")
            (nom, texte), = contexte.regles(d, ("commun",))
            self.assertEqual(texte, "Lance %s/scripts/x.sh\n" % d)

    def test_aucune_regle_du_plugin_ne_garde_de_variable_apres_injection(self):
        for nom, texte in contexte.regles(PLUGIN, ("commun",)):
            self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", texte, nom)


class TestDecoupe(unittest.TestCase):
    def fichiers(self):
        return [("commun/a.md", "# A\n" + "x" * 40 + "\n" + "y" * 40 + "\n"),
                ("commun/b.md", "# B\n" + "".join("ligne %02d............\n" % i for i in range(30)))]

    def test_deterministe_et_borne(self):
        m1 = contexte.decouper(self.fichiers(), "Contexte : perso (t)\n", limite=200)
        m2 = contexte.decouper(self.fichiers(), "Contexte : perso (t)\n", limite=200)
        self.assertEqual(m1, m2)
        self.assertGreater(len(m1), 3)
        self.assertTrue(all(0 < len(m) <= 200 for m in m1), [len(m) for m in m1])
        self.assertTrue(all(m.startswith("Contexte : perso (t)\n") for m in m1))

    def test_decoupe_sur_fin_de_ligne_et_rien_ne_se_perd(self):
        morceaux = contexte.decouper(self.fichiers(), "", limite=200)
        for m in morceaux:
            self.assertTrue(m.endswith("\n"))
        # retrouver chaque fichier en retirant les entêtes : octets identiques
        reconstitue = {}
        for m in morceaux:
            nom, apres_entete = None, False
            for ligne in m.splitlines(True):
                if ligne.startswith("## Règles : "):
                    nom = ligne[len("## Règles : "):].strip().replace(" (suite)", "")
                    reconstitue.setdefault(nom, "")
                    apres_entete = True
                elif apres_entete:
                    apres_entete = False  # ligne vide qui suit l'entête
                elif nom:
                    reconstitue[nom] += ligne
        for nom, texte in self.fichiers():
            self.assertEqual(reconstitue[nom].strip("\n"), texte.strip("\n"), nom)

    def test_entete_de_fichier_en_tete_et_suite_marquee(self):
        morceaux = contexte.decouper(self.fichiers(), "", limite=200)
        self.assertTrue(morceaux[0].startswith("## Règles : commun/a.md\n"))
        self.assertTrue(any("## Règles : commun/b.md (suite)" in m for m in morceaux[1:]))

    def test_ligne_plus_longue_que_la_limite_est_coupee(self):
        morceaux = contexte.decouper([("commun/z.md", "z" * 1000 + "\n")], "", limite=300)
        self.assertTrue(all(len(m) <= 300 for m in morceaux))
        corps = [l for m in morceaux for l in m.splitlines() if not l.startswith("## ")]
        self.assertEqual("".join(corps).count("z"), 1000)


class TestNumerotation(unittest.TestCase):
    def test_chaque_morceau_commence_par_la_ligne_de_contexte_et_son_rang(self):
        fichiers = [("commun/a.md", "".join("ligne %03d..............\n" % i for i in range(900)))]
        morceaux = contexte.numeroter(fichiers, "Contexte : perso (t)")
        n = len(morceaux)
        self.assertGreater(n, 1)
        for i, m in enumerate(morceaux, 1):
            self.assertTrue(m.startswith("Contexte : perso (t) \u00b7 partie %02d/%02d\n" % (i, n)), m[:60])

    def test_sans_fichier_aucun_morceau(self):
        self.assertEqual(contexte.numeroter([], "Contexte : perso (t)"), [])


class TestRegles(Base):
    def test_ordre_stable_commun_puis_contexte(self):
        noms = [n for n, _ in contexte.regles(self.plugin, ("commun", "perso"))]
        self.assertEqual(noms, ["commun/a.md", "commun/b.md", "perso/p.md"])

    def test_regle_avec_paths_n_est_pas_injectee(self):
        (self.plugin / "rules" / "commun" / "py.md").write_text('---\npaths:\n  - "**/*.py"\n---\n# py\n', encoding="utf-8")
        noms = [n for n, _ in contexte.regles(self.plugin, ("commun",))]
        self.assertNotIn("commun/py.md", noms)

    def test_sous_dossier_ignore(self):
        (self.plugin / "rules" / "boulot" / "python").mkdir()
        (self.plugin / "rules" / "boulot" / "python" / "x.md").write_text("x\n", encoding="utf-8")
        self.assertEqual([n for n, _ in contexte.regles(self.plugin, ("boulot",))], ["boulot/w.md"])


class TestSessionStart(Base):
    def charge(self, cwd, **extra):
        return dict({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(cwd), "source": "startup"}, **extra)

    def test_morceau_0_commence_par_la_ligne_de_contexte(self):
        p, out = self.lancer(0, self.charge(self.tmp))
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(out["hookEventName"], "SessionStart")
        self.assertTrue(out["additionalContext"].startswith("Contexte : perso ("), out["additionalContext"][:80])
        self.assertIn("# commun/a.md", out["additionalContext"])
        self.assertIn("# perso/p.md", out["additionalContext"])
        self.assertNotIn("# boulot/w.md", out["additionalContext"])

    def test_boulot_par_le_dossier_connu(self):
        d = self.home / "travail" / "x"
        d.mkdir(parents=True)
        p, out = self.lancer(0, self.charge(d))
        self.assertTrue(out["additionalContext"].startswith("Contexte : boulot ("))
        self.assertIn("# commun/a.md", out["additionalContext"])
        self.assertNotIn("# boulot/w.md", out["additionalContext"])  # plus de règles boulot dans agentkit
        self.assertNotIn("# perso/p.md", out["additionalContext"])

    def test_morceau_vide_ne_sort_rien(self):
        p, out = self.lancer(9, self.charge(self.tmp))
        self.assertEqual((p.returncode, p.stdout, out), (0, "", None))

    def test_journal_une_ligne_par_detection(self):
        self.lancer(0, self.charge(self.tmp))
        self.lancer(1, self.charge(self.tmp))  # les autres morceaux ne journalisent pas
        lignes = (self.home / ".local/state/agentkit/contexte.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lignes), 1)
        e = json.loads(lignes[0])
        self.assertEqual((e["contexte"], e["session"], e["evenement"]), ("perso", "s1", "SessionStart"))
        self.assertTrue(e["motif"] and e["ts"])

    def test_entree_json_vide_ou_invalide_ne_plante_pas(self):
        for charge in ("", "pas du json", "{}"):
            p, out = self.lancer(0, charge)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(out["additionalContext"].startswith("Contexte : perso ("))

    def test_erreur_interne_commun_seul_sortie_0_une_ligne_stderr(self):
        (self.plugin / "contexte-boulot.txt").unlink()
        (self.plugin / "contexte-boulot.txt").mkdir()  # illisible : erreur de détection
        p, out = self.lancer(0, self.charge(self.tmp))
        self.assertEqual(p.returncode, 0)
        self.assertEqual(len(p.stderr.strip().splitlines()), 1, p.stderr)
        self.assertIn("# commun/a.md", out["additionalContext"])
        self.assertNotIn("# perso/p.md", out["additionalContext"])
        self.assertTrue(out["additionalContext"].startswith("Contexte : commun seul"))

    def test_ticket_dans_le_message_n_injecte_rien(self):
        p, out = self.lancer(0, {"hook_event_name": "UserPromptSubmit", "session_id": "s2", "cwd": str(self.tmp),
                                 "prompt": "regarde TICKET-1234"})
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertNotIn("# boulot/w.md", (out or {}).get("additionalContext", ""))


class TestVraiesReglesDuPlugin(unittest.TestCase):
    """Règles neutres dans commun/, spécifiques dans canal/ : ce que chaque canal reçoit vraiment au démarrage."""

    def demarrage(self, env_canal):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        base = {k: v for k, v in os.environ.items()
                if not (k.startswith("ORCA_") or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"))}
        env = dict(base, HOME=str(tmp), **env_canal)
        charge = json.dumps({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(tmp)})
        morceaux = []
        for i in range(contexte.NB_SESSION_START):
            p = subprocess.run([sys.executable, str(SCRIPT), "--morceau", str(i)], input=charge,
                               capture_output=True, text=True, env=env, cwd=str(tmp))
            self.assertEqual(p.returncode, 0, p.stderr)
            if p.stdout.strip():
                morceaux.append(json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"])
        # le chemin du plugin (variable développée) peut contenir « orca » selon l'endroit du checkout : hors sujet ici
        return "\n".join(morceaux).replace(str(PLUGIN), "<plugin>")

    def test_aucune_regle_commune_ne_nomme_orca(self):
        for chemin in sorted((PLUGIN / "rules" / "commun").glob("*.md")):
            self.assertNotIn("orca", chemin.read_text(encoding="utf-8").lower(), chemin.name)

    def test_demarrage_sous_orca(self):
        texte = self.demarrage({"ORCA_CLI_COMMAND": "/x/orca"})
        self.assertIn("canal orca", texte)
        self.assertIn("orca tab create", texte)

    def test_regles_de_canal_courtes(self):
        for c in ("orca", "terminal"):
            self.assertLessEqual(len((PLUGIN / "rules" / "canal" / ("%s.md" % c)).read_text(encoding="utf-8")), 3000, c)


class TestCapacite(unittest.TestCase):
    """Les vraies règles du plugin tiennent dans les morceaux prévus par hooks.json."""

    def morceaux(self, contextes, ligne):
        return contexte.numeroter(contexte.regles(PLUGIN, contextes), ligne)

    def test_commun_plus_perso_tient_dans_les_morceaux_de_session_start(self):
        m = self.morceaux(("commun", "perso"), "Contexte : perso (motif)")
        self.assertLessEqual(len(m), contexte.NB_SESSION_START, "%d morceaux, %d caractères" % (len(m), sum(map(len, m))))
        self.assertTrue(all(len(x) <= contexte.LIMITE for x in m))

    def test_commun_perso_et_canal_tiennent_dans_les_morceaux(self):
        for c in ("orca", "terminal"):
            fichiers = contexte.regles(PLUGIN, ("commun", "perso")) + contexte.regle_canal(PLUGIN, c)
            m = contexte.numeroter(fichiers, "Contexte : perso (motif) \u00b7 canal %s" % c)
            self.assertLessEqual(len(m), contexte.NB_SESSION_START, c)
            self.assertTrue(all(len(x) <= contexte.LIMITE for x in m), c)

    def test_commun_seul_tient_dans_les_morceaux_de_session_start(self):
        m = self.morceaux(("commun",), "Contexte : boulot (motif)")
        self.assertLessEqual(len(m), contexte.NB_SESSION_START)
        self.assertTrue(all(len(x) <= contexte.LIMITE for x in m))

    def test_aucun_morceau_ne_depasse_9500_caracteres(self):
        self.assertEqual(contexte.LIMITE, 9500)
        for ctx in (("commun", "perso"), ("commun",)):
            for m in self.morceaux(ctx, "Contexte : x (y)"):
                self.assertLessEqual(len(m), 9500)

    def test_hooks_json_declare_autant_de_morceaux_que_la_capacite(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]

        def indices(evenement):
            return sorted(int(e["command"].rsplit("--morceau ", 1)[1]) for g in hooks[evenement] for e in g["hooks"]
                          if "contexte.py" in e["command"])
        self.assertEqual(indices("SessionStart"), list(range(contexte.NB_SESSION_START)))
        self.assertEqual(indices("UserPromptSubmit"), [])
        self.assertEqual(contexte.NB_SESSION_START, 10)


class TestALaDemande(Base):
    """Règle `a-la-demande:` = une ligne d'index au démarrage, pas son texte ; `si-chemin:` = seulement si le chemin existe."""

    def ecrire(self, nom, entete, corps="# Détail\nCORPS_SECRET_DE_LA_REGLE\n"):
        (self.plugin / "rules" / "commun" / nom).write_text("---\n%s\n---\n%s" % (entete, corps), encoding="utf-8")

    def demarrer(self, *args):
        env = {k: v for k, v in os.environ.items()
               if not (k.startswith(("ORCA_", "T3CODE_")) or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"))}
        env["HOME"] = str(self.home)
        charge = json.dumps({"hook_event_name": "SessionStart", "session_id": "s1", "cwd": str(self.tmp)})
        p = subprocess.run([sys.executable, str(self.plugin / "hooks" / "contexte.py"), "--tout"] + list(args),
                           input=charge, capture_output=True, text=True, env=env, cwd=str(self.tmp))
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_regle_a_la_demande_n_injecte_que_sa_ligne_d_index(self):
        self.ecrire("d.md", 'a-la-demande: "Avant de ranger un worktree"')
        texte = self.demarrer()
        self.assertNotIn("CORPS_SECRET_DE_LA_REGLE", texte)
        self.assertNotIn("## Règles : commun/d.md", texte)
        lignes = [l for l in texte.splitlines() if "Avant de ranger un worktree" in l]
        self.assertEqual(len(lignes), 1, texte)
        self.assertIn(str((self.plugin / "rules" / "commun" / "d.md").resolve()), lignes[0])

    def test_le_chemin_de_l_index_existe(self):
        self.ecrire("d.md", "a-la-demande: Avant de ranger")
        entrees = contexte.regles_a_la_demande(self.plugin, ("commun",))
        self.assertEqual([n for n, _, _ in entrees], ["commun/d.md"])
        for _, _, chemin in entrees:
            self.assertTrue(os.path.isabs(chemin) and os.path.isfile(chemin), chemin)

    def test_les_autres_regles_restent_en_entier_et_sans_demande_pas_d_index(self):
        texte = self.demarrer()
        self.assertIn("# commun/a.md", texte)
        self.assertNotIn("à lire à la demande", texte)

    def test_regle_a_la_demande_sort_de_regles(self):
        self.ecrire("d.md", "a-la-demande: Avant de ranger")
        self.assertNotIn("commun/d.md", [n for n, _ in contexte.regles(self.plugin, ("commun",))])

    def test_si_chemin_absent_la_regle_n_est_injectee_nulle_part(self):
        absent = self.tmp / "nas-absent"
        self.ecrire("n.md", "si-chemin: %s" % absent)
        self.ecrire("m.md", "a-la-demande: Quand\nsi-chemin: %s" % absent)
        texte = self.demarrer()
        self.assertNotIn("CORPS_SECRET_DE_LA_REGLE", texte)
        self.assertNotIn("m.md", texte)

    def test_a_la_demande_sans_declencheur_la_regle_reste_injectee_en_entier(self):
        self.ecrire("v.md", "a-la-demande:")
        self.assertIn("CORPS_SECRET_DE_LA_REGLE", self.demarrer())

    def test_l_index_donne_la_racine_du_plugin_pour_les_chemins_des_regles(self):
        self.ecrire("d.md", "a-la-demande: Avant de ranger")
        self.assertIn("`${CLAUDE_PLUGIN_ROOT}` y vaut %s." % self.plugin.resolve(), self.demarrer())

    def test_si_chemin_present_la_regle_est_injectee(self):
        (self.tmp / "nas-present").mkdir()
        self.ecrire("n.md", "si-chemin: %s" % (self.tmp / "nas-present"))
        self.assertIn("CORPS_SECRET_DE_LA_REGLE", self.demarrer())


class TestDemarrageAllege(unittest.TestCase):
    """Vraies règles du plugin : l'essentiel en entier, le reste en une ligne d'index vers un fichier qui existe."""
    A_LA_DEMANDE = {"commun/agent-return.md", "commun/attente.md", "commun/delegation-sf.md", "commun/file-de-taches-details.md",
                    "commun/navigateur.md", "commun/repo-recon.md", "commun/shell.md", "commun/skills-precisions.md",
                    "commun/tests.md", "commun/worktree-nettoyage.md"}
    RACINE_CACHE = 70   # ~/.claude/plugins/cache/<plugin>/<plugin>/<12 hexa>
    BUDGET = 17500   # caractères injectés par ce plugin (commun + canal orca) ; avec agentkit-perso, 30 000 au plus

    def demarrage(self, canal_env):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(tmp), True)
        base = {k: v for k, v in os.environ.items()
                if not (k.startswith(("ORCA_", "T3CODE_")) or k in ("CLAUDE_CODE_ENTRYPOINT", "TERM_PROGRAM"))}
        p = subprocess.run([sys.executable, str(SCRIPT), "--tout"], capture_output=True, text=True, cwd=str(tmp),
                           input=json.dumps({"session_id": "s1", "cwd": str(tmp)}), env=dict(base, HOME=str(tmp), **canal_env))
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)["hookSpecificOutput"]["additionalContext"]

    def test_les_regles_a_la_demande_sont_celles_attendues(self):
        noms = {n for n, _, _ in contexte.regles_a_la_demande(PLUGIN, ("commun",))}
        self.assertEqual(noms, self.A_LA_DEMANDE)

    def test_chaque_regle_a_la_demande_n_est_qu_une_ligne_d_index_vers_un_fichier_qui_existe(self):
        texte = self.demarrage({"ORCA_TERMINAL_HANDLE": "h"})
        for nom, quand, chemin in contexte.regles_a_la_demande(PLUGIN, ("commun",)):
            self.assertTrue(os.path.isabs(chemin) and os.path.isfile(chemin), chemin)
            self.assertEqual(texte.count(chemin), 1, nom)
            self.assertIn("- %s : %s\n" % (chemin, quand), texte)
            derniere = [l for l in Path(chemin).read_text(encoding="utf-8").splitlines() if l.strip()][-1]
            self.assertNotIn(derniere, texte, "le texte de %s est injecté en entier" % nom)
            self.assertNotIn("## Règles : %s" % nom, texte)

    def test_l_index_est_court(self):
        texte = self.demarrage({"ORCA_TERMINAL_HANDLE": "h"})
        index = texte[texte.index("## Règles : à lire à la demande"):]
        self.assertLessEqual(len(index), 400 * len(self.A_LA_DEMANDE))

    def test_budget_du_demarrage_sous_orca(self):
        texte = self.demarrage({"ORCA_TERMINAL_HANDLE": "h"})
        # le chemin du plugin change avec l'endroit du checkout : on le ramène à celui du cache réel (%d caractères)
        texte = texte.replace(str(PLUGIN), "x" * self.RACINE_CACHE)
        self.assertLessEqual(len(texte), self.BUDGET, "%d caractères injectés" % len(texte))



if __name__ == "__main__":
    unittest.main()
