"""Tests du script de mesure du coût des sous-agents (stdlib unittest : pas de pytest sur le Mac)."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import cout_agents
from cout_agents import cout, mesurer, mesurer_cache, mesurer_jev, taux_lecture

JOUR = "2026-10-15T10:00:00.000Z"


def ligne(msg_id: str, requete: str, model: str = "claude-opus-5-5", sortie: int = 1000) -> str:
    return json.dumps({
        "timestamp": JOUR, "requestId": requete,
        "message": {"id": msg_id, "model": model, "usage": {"output_tokens": sortie}},
    })


class CoutTest(unittest.TestCase):
    def test_cout_opus(self):
        self.assertAlmostEqual(cout("claude-opus-5-5", {"output_tokens": 1_000_000}), 20.0)

    def test_modele_inconnu_ne_coute_rien(self):
        self.assertEqual(cout("<synthetic>", {"output_tokens": 1_000_000}), 0.0)


class MesurerTest(unittest.TestCase):
    def setUp(self):
        self.racine = Path(tempfile.mkdtemp())
        self.projet = self.racine / "-projet"
        self.projet.mkdir()

    def test_dedoublonne(self):
        (self.projet / "a.jsonl").write_text(ligne("m1", "r1") + "\n")
        (self.projet / "b.jsonl").write_text(ligne("m1", "r1") + "\n")
        postes = mesurer(self.racine, "2026-10-15", "2026-10-16")
        self.assertAlmostEqual(sum(postes.values()), 0.02)

    def test_classe_par_role(self):
        wf = self.projet / "session" / "subagents" / "workflows" / "wf_x"
        wf.mkdir(parents=True)
        (wf / "agent-a.jsonl").write_text(ligne("m2", "r2") + "\n")
        (wf / "agent-a.meta.json").write_text(json.dumps(
            {"agentType": "workflow-subagent", "description": "verifier:justesse:0"}))
        postes = mesurer(self.racine, "2026-10-15", "2026-10-16")
        self.assertIn("workflow:verifier / workflow-subagent", postes)

    def test_agent_seul_et_session(self):
        sub = self.projet / "session" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-b.jsonl").write_text(ligne("m3", "r3") + "\n")
        (sub / "agent-b.meta.json").write_text(json.dumps({"agentType": "general-purpose"}))
        (self.projet / "session.jsonl").write_text(ligne("m4", "r4") + "\n")
        postes = mesurer(self.racine, "2026-10-15", "2026-10-16")
        self.assertEqual(set(postes), {"agent:general-purpose", "session principale"})

    def test_hors_periode_ignore(self):
        (self.projet / "a.jsonl").write_text(ligne("m5", "r5") + "\n")
        self.assertEqual(mesurer(self.racine, "2026-10-16", "2026-10-17"), {})


def decision(crochet="aiguille", choix="trivial", applique=True, ms=300, jetons=400, ts="2026-10-15T10:00:00Z"):
    return json.dumps({"ts": ts, "crochet": crochet, "choix": choix, "p": 0.9, "ms": ms,
                       "applique": applique, "jetons": jetons, "session": "s"})


class JevTest(unittest.TestCase):
    def setUp(self):
        self.carnet = Path(tempfile.mkdtemp()) / "decisions.jsonl"

    def ecrire(self, *lignes):
        self.carnet.write_text("\n".join(lignes) + "\n")

    def test_decisions_par_crochet_et_choix(self):
        self.ecrire(decision(), decision(), decision(choix="skill test", applique=False),
                    decision("modele", "chercher"))
        bilan = mesurer_jev(self.carnet, "2026-10-15", "2026-10-16")
        self.assertEqual(bilan["decisions"], 4)
        self.assertEqual(bilan["crochets"]["aiguille"]["total"], 3)
        self.assertEqual(bilan["crochets"]["aiguille"]["appliquees"], 2)
        self.assertEqual(bilan["crochets"]["aiguille"]["choix"], {"trivial": 2, "skill test": 1})

    def test_erreurs_latence_mediane_et_cout(self):
        erreur = json.dumps({"ts": "2026-10-15T10:00:00Z", "crochet": "boucle", "choix": "erreur",
                             "erreur": "delai", "ms": 1500, "applique": False, "jetons": 0, "session": "s"})
        self.ecrire(decision(ms=100), decision(ms=300), decision(ms=900), erreur,
                    decision(jetons=1_000_000 - 1200))
        bilan = mesurer_jev(self.carnet, "2026-10-15", "2026-10-16")
        self.assertEqual(bilan["erreurs"], 1)
        self.assertEqual(bilan["ms_mediane"], 300)
        self.assertAlmostEqual(bilan["cout"], 0.042)

    def test_hors_periode_ligne_abimee_ou_carnet_absent(self):
        self.ecrire(decision(ts="2026-10-14T23:00:00Z"), "{pas du json", decision(ts="2026-10-16T00:00:00Z"))
        self.assertEqual(mesurer_jev(self.carnet, "2026-10-15", "2026-10-16")["decisions"], 0)
        self.assertEqual(mesurer_jev(self.carnet.with_name("rien"), "2026-10-15", "2026-10-16")["decisions"], 0)

    def test_main_affiche_la_section(self):
        self.ecrire(decision(), decision("modele", "chercher", applique=False))
        sortie = io.StringIO()
        with mock.patch.object(cout_agents, "CARNET", self.carnet), \
                mock.patch.object(cout_agents, "RACINE", Path(tempfile.mkdtemp())), contextlib.redirect_stdout(sortie):
            cout_agents.main(["x", "2026-10-15", "2026-10-16"])
        texte = sortie.getvalue()
        self.assertIn("Jev : 2 décisions", texte)
        self.assertIn("aiguille", texte)
        self.assertIn("1 appliquées (100 %)", texte)  # aiguille
        self.assertIn("0 appliquées (0 %)", texte)  # modèle

    def test_main_sans_carnet_n_affiche_pas_de_section(self):
        sortie = io.StringIO()
        with mock.patch.object(cout_agents, "CARNET", self.carnet.with_name("rien")), \
                mock.patch.object(cout_agents, "RACINE", Path(tempfile.mkdtemp())), contextlib.redirect_stdout(sortie):
            cout_agents.main(["x", "2026-10-15", "2026-10-16"])
        self.assertNotIn("Jev", sortie.getvalue())


def ligne_cache(msg_id: str, entree: int, ecriture: int, lecture: int, model: str = "claude-opus-5-5") -> str:
    usage = {"input_tokens": entree, "cache_creation_input_tokens": ecriture, "cache_read_input_tokens": lecture}
    return json.dumps({"timestamp": JOUR, "requestId": "r" + msg_id,
                       "message": {"id": msg_id, "model": model, "usage": usage}})


class CacheTest(unittest.TestCase):
    def setUp(self):
        self.racine = Path(tempfile.mkdtemp())
        self.projet = self.racine / "-projet"
        self.projet.mkdir()

    def test_taux_lecture(self):
        self.assertAlmostEqual(taux_lecture({"entree": 100, "ecriture": 100, "lecture": 800}), 0.8)
        self.assertEqual(taux_lecture({"entree": 0, "ecriture": 0, "lecture": 0}), 0.0)

    def test_compteurs_par_poste_et_part_du_cout_en_ecriture(self):
        sub = self.projet / "session" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-b.jsonl").write_text(ligne_cache("m1", 10, 1_000_000, 0) + "\n")
        (sub / "agent-b.meta.json").write_text(json.dumps({"agentType": "agentkit:planner"}))
        (self.projet / "session.jsonl").write_text(
            ligne_cache("m2", 0, 100, 900) + "\n" + ligne_cache("m3", 0, 0, 1000) + "\n")
        cache = mesurer_cache(self.racine, "2026-10-15", "2026-10-16")
        self.assertEqual(cache["agent:agentkit:planner"]["ecriture"], 1_000_000)
        self.assertAlmostEqual(cache["agent:agentkit:planner"]["cout_ecriture"], 5.0)
        self.assertEqual(cache["session principale"]["lecture"], 1900)
        self.assertAlmostEqual(taux_lecture(cache["session principale"]), 0.95)

    def test_dedoublonne_et_hors_periode(self):
        (self.projet / "a.jsonl").write_text(ligne_cache("m1", 0, 10, 90) + "\n")
        (self.projet / "b.jsonl").write_text(ligne_cache("m1", 0, 10, 90) + "\n")
        self.assertEqual(mesurer_cache(self.racine, "2026-10-15", "2026-10-16")["session principale"]["lecture"], 90)
        self.assertEqual(mesurer_cache(self.racine, "2026-10-16", "2026-10-17"), {})

    def test_main_affiche_le_cache_du_plus_mauvais_au_meilleur(self):
        (self.projet / "session.jsonl").write_text(ligne_cache("m1", 0, 1_000_000, 1_000_000) + "\n")
        sub = self.projet / "session" / "subagents"
        sub.mkdir(parents=True)
        (sub / "agent-b.jsonl").write_text(ligne_cache("m2", 0, 1_000_000, 0) + "\n")
        (sub / "agent-b.meta.json").write_text(json.dumps({"agentType": "agentkit:planner"}))
        sortie = io.StringIO()
        with mock.patch.object(cout_agents, "CARNET", self.racine / "rien"), \
                mock.patch.object(cout_agents, "RACINE", self.racine), contextlib.redirect_stdout(sortie):
            cout_agents.main(["x", "2026-10-15", "2026-10-16"])
        texte = sortie.getvalue()
        self.assertIn("Cache : lecture 33 %", texte)  # 1 M lus sur 3 M
        lignes = texte.split("Cache : ")[1].splitlines()[1:]
        self.assertIn("écriture 100 % du coût", lignes[0])
        self.assertTrue(lignes[0].endswith("agent:agentkit:planner") and lignes[1].endswith("session principale"))


if __name__ == "__main__":
    unittest.main()
