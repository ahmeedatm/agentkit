import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from faux import Reseau, charge, choix

from jev import aiguille, boucle, cli, modele
from jev.contexte import Contexte

PAQUET = Path(__file__).resolve().parents[1]


@pytest.fixture
def ctx(tmp_path):
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("cle-secrete-123")
    return Contexte(dossier=tmp_path, ouvrir=Reseau(charge(choix("route", "workflow deliver", 0.9, ["autre"]))),
                    horloge=lambda: 0.0)


def stdin(**champs):
    return json.dumps({"session_id": "s1", "prompt": "le build plante", **champs})


def test_aiguille_sort_du_json_et_0(ctx):
    code, sortie = cli.main(["aiguille"], stdin(), ctx)
    assert code == 0
    assert json.loads(sortie)["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"


def test_aiguille_muet_sort_0_sans_rien_dire(tmp_path):
    code, sortie = cli.main(["aiguille"], stdin(), Contexte(dossier=tmp_path))
    assert (code, sortie) == (0, "")


@pytest.mark.parametrize("entree", ["", "pas du json", "[1, 2]", "null"])
def test_entree_illisible_fail_open(ctx, entree):
    assert cli.main(["aiguille"], entree, ctx) == (0, "")
    assert cli.main(["modele"], entree, ctx) == (0, "")
    assert cli.main(["boucle"], entree, ctx) == (0, "")


@pytest.mark.parametrize("crochet,module", [("aiguille", aiguille), ("modele", modele), ("boucle", boucle)])
def test_une_exception_ne_se_voit_pas(ctx, monkeypatch, crochet, module):
    def boum(*_):
        raise RuntimeError("clé=cle-secrete-123")
    monkeypatch.setattr(module, "executer", boum)
    assert cli.main([crochet], stdin(), ctx) == (0, "")


def test_sous_commande_inconnue_ou_absente_ne_bloque_pas(ctx):
    assert cli.main(["nimporte"], stdin(), ctx)[0] == 1
    assert cli.main([], stdin(), ctx)[0] == 1


def test_modele_sans_changement_n_ecrit_rien(ctx):
    entree = json.dumps({"session_id": "s1", "tool_input": {"subagent_type": "x", "model": "opus", "prompt": "p"}})
    assert cli.main(["modele"], entree, ctx) == (0, "")


def lancer(home, *args, entree=""):
    env = {**os.environ, "HOME": str(home)}
    return subprocess.run([sys.executable, str(PAQUET), *args], input=entree, capture_output=True, text=True, env=env, timeout=20)


def test_lancement_reel_du_dossier_sans_cle(tmp_path):
    fini = lancer(tmp_path, "aiguille", entree=stdin())
    assert (fini.returncode, fini.stdout) == (0, "")


def test_modele_et_boucle_reels_sortent_0_meme_sans_cle(tmp_path):
    for crochet in ("modele", "boucle"):
        fini = lancer(tmp_path, crochet, entree=json.dumps({"session_id": "s", "tool_name": "Bash", "tool_input": {}}))
        assert (fini.returncode, fini.stdout) == (0, "")


def test_stdin_non_utf8_ne_plante_pas(tmp_path):
    env = {**os.environ, "HOME": str(tmp_path), "PYTHONIOENCODING": "utf-8:strict"}
    for crochet, attendu in (("modele", 0), ("boucle", 0), ("aiguille", 0)):
        fini = subprocess.run([sys.executable, str(PAQUET), crochet], input=b"\xff\xfe{", capture_output=True, env=env, timeout=20)
        assert (fini.returncode, fini.stdout, fini.stderr) == (attendu, b"", b"")

