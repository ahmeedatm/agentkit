"""lancer.py : garde-fous, plan, reprise, historique, jeton. Faux claude, aucun appel modèle."""
import json
from pathlib import Path

import pytest

import lancer
from lib import env, registre
from outils_moteurs import JETON, depot_jouet, entree, faux_claude, git, racine_jouet


@pytest.fixture(autouse=True)
def isole(tmp_path, monkeypatch):
    t = tmp_path / "tmpdir"
    t.mkdir()
    monkeypatch.setenv("TMPDIR", str(t))
    monkeypatch.setattr("tempfile.tempdir", str(t))
    monkeypatch.setattr(env, "jeton", lambda: JETON)
    return t


class Banc:
    def __init__(self, tmp_path, texte, commiter=True):
        self.depot, self.commit = depot_jouet(tmp_path / "depot", texte, commiter)
        self.racine = racine_jouet(tmp_path / "racine")
        self.claude = faux_claude(tmp_path / "bin")
        self.hist = tmp_path / "historique.jsonl"
        self.sortie = tmp_path / "out"

    def lancer(self, *extra, essai="R-0001", max_sessions=100, oui=True):
        argv = ["--essai", essai, "--max-sessions", str(max_sessions), "--racine", str(self.racine),
                "--registre", str(self.depot / "mesures/registre.md"), "--historique", str(self.hist),
                "--depot", str(self.depot), "--sortie", str(self.sortie), "--claude", self.claude,
                "--env", "FAKE_MODEL=claude-haiku-5-5", *extra]
        return lancer.main(argv + (["--oui"] if oui else []))

    def lignes(self):
        return registre.lire_historique(self.hist)


def banc(tmp_path, **kw):
    return Banc(tmp_path, entree(**kw))


def test_refus_sans_entree_commitee(tmp_path, capsys):
    b = Banc(tmp_path, entree(bras="nu"), commiter=False)
    assert b.lancer() == lancer.SORTIE_REFUS
    assert "registre commité" in capsys.readouterr().err
    assert not b.hist.exists()


def test_refus_si_registre_modifie(tmp_path, capsys):
    b = banc(tmp_path, bras="nu")
    reg = b.depot / "mesures/registre.md"
    reg.write_text(reg.read_text() + "\nmodif\n")
    assert b.lancer() == lancer.SORTIE_REFUS
    assert "non commitées" in capsys.readouterr().err


def test_refus_entree_inconnue(tmp_path):
    assert banc(tmp_path, bras="nu").lancer(essai="R-0009") == lancer.SORTIE_REFUS


def test_essai_hors_registre_accepte_registre_non_commite_et_marque(tmp_path):
    b = Banc(tmp_path, entree(bras="nu", taches="J1-salut"), commiter=False)
    assert b.lancer("--essai-hors-registre") == 0
    assert [l["essai"] for l in b.lignes()] == [True]


def test_plan_sans_oui_ne_lance_rien(tmp_path, capsys):
    b = banc(tmp_path, bras="nu")
    assert b.lancer(oui=False) == lancer.SORTIE_PLAN
    assert "sessions : 2 au total, 0 déjà faites, 2 à lancer" in capsys.readouterr().out
    assert not b.hist.exists()


def test_max_sessions_et_annonce(tmp_path, capsys):
    b = banc(tmp_path, bras="nu")
    assert b.lancer(max_sessions=1) == lancer.SORTIE_REFUS
    assert "--max-sessions" in capsys.readouterr().err
    b2 = Banc(tmp_path / "b2", entree(bras="nu", sessions=1))
    assert b2.lancer() == lancer.SORTIE_REFUS  # 2 sessions nécessaires, 1 annoncée


def test_version_de_claude_differente_refusee(tmp_path, capsys):
    b = Banc(tmp_path / "b2", entree(bras="nu").replace("2.1.332", "2.1.999"))
    assert b.lancer() == lancer.SORTIE_REFUS and "lot mixte" in capsys.readouterr().err


def test_lot_mixte_pendant_le_run_arrete_et_n_ecrit_pas(tmp_path, capsys):
    b = banc(tmp_path, bras="nu", taches="J1-salut")
    assert b.lancer("--env", "FAKE_MODEL=claude-opus-x") == lancer.SORTIE_LOT_MIXTE
    assert b.lignes() == []


def test_historique_champs_et_hash(tmp_path):
    b = banc(tmp_path, bras="nu", taches="J1-salut")
    assert b.lancer() == 0
    (l,) = b.lignes()
    texte = (b.depot / "mesures/registre.md").read_text()
    assert l["registre_hash"] == registre.hash_entree(registre.entrees(texte)["R-0001"])
    assert l["passe"] is True and l["bras"] == "nu" and l["run"] == 1 and l["essai"] is False
    assert l["modele"] == "claude-haiku-5-5" and l["claude_code"] == "2.1.332" and l["plugin_commit"] is None
    assert l["tokens_in"] == 1110 and l["jeu"] == "dev" and l["graine"] == 12345 and l["partiel"] is False


def test_reprise_sans_doublon(tmp_path):
    b = banc(tmp_path, bras="nu", runs=2)
    assert b.lancer("--taches", "J1-salut") == 0
    assert len(b.lignes()) == 2
    assert b.lancer() == 0
    cles = [(l["tache"], l["bras"], l["run"]) for l in b.lignes()]
    assert len(cles) == len(set(cles)) == 4  # 2 tâches x 2 runs, J1-salut non rejoué
    assert b.lancer() == 0 and len(b.lignes()) == 4


def test_deux_bras_deux_moteurs_isolation(tmp_path):
    b = banc(tmp_path, taches="J1-salut")
    assert b.lancer() == 0
    assert {l["bras"] for l in b.lignes()} == {"nu", "stack"}
    assert all(l["plugin_commit"] == b.commit for l in b.lignes() if l["bras"] == "stack")
    b2 = Banc(tmp_path / "e", entree(taches="J1-salut"))
    assert b2.lancer("--moteur", "eval") == 0
    assert sorted((l["bras"], l["passe"]) for l in b2.lignes()) == [("nu", False), ("stack", True)]
    assert list((tmp_path / "tmpdir").glob("e-*")) == [] and list((tmp_path / "tmpdir").glob("b-*")) == []


def test_ab_deux_commits(tmp_path):
    b = Banc(tmp_path, entree(taches="J1-salut", bras="A, B", plugin="A={commit} B={commit}"))
    assert b.lancer() == 0
    assert {l["bras"] for l in b.lignes()} == {"A", "B"}


def test_jeton_jamais_dans_historique_ni_sortie(tmp_path, monkeypatch, capsys):
    b = banc(tmp_path, bras="nu", taches="J1-salut")
    assert b.lancer("--env", "FAKE_LEAK=1") == 0
    sortie = capsys.readouterr()
    assert JETON[:12] not in sortie.out + sortie.err
    for f in [b.hist, *b.sortie.rglob("*")]:
        if f.is_file():
            assert JETON[:12] not in f.read_text(), f
    assert not list(b.sortie.glob("*.espace"))


def test_hash_modifie_apres_coup_n_empeche_pas_le_run_mais_le_rapport(tmp_path):
    b = banc(tmp_path, bras="nu", taches="J1-salut")
    assert b.lancer() == 0
    import rapport
    reg = (b.depot / "mesures/registre.md").read_text()
    par, exclus = rapport.lignes_valides(b.lignes(), reg)
    assert "R-0001" in par and not exclus
    par, exclus = rapport.lignes_valides(b.lignes(), reg.replace("hypothèse : test", "hypothèse : autre"))
    assert exclus == {"R-0001": "entrée modifiée après coup"} and not par


def test_chemins_relatifs_acceptes(tmp_path, monkeypatch):
    b = banc(tmp_path, bras="nu", taches="J1-salut")
    monkeypatch.chdir(tmp_path)
    assert b.lancer("--racine", "racine", "--sortie", "out-rel") == 0  # --racine relatif écrase le premier
    assert b.lignes()[0]["passe"] is True
