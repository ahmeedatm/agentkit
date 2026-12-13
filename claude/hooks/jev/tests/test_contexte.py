import json
from pathlib import Path

from faux import Reseau, charge, noul

from jev import contexte
from jev.contexte import Contexte

Q = {"n": {"type": "noul", "instructions": "?"}}


def make(tmp_path, reseau):
    (tmp_path / "jev").mkdir(exist_ok=True)
    (tmp_path / "jev" / "typesafe.key").write_text("k")
    return Contexte(dossier=tmp_path, ouvrir=reseau, horloge=lambda: 0.0)


def lignes(ctx):
    return [json.loads(l) for l in ctx.carnet.read_text().splitlines()] if ctx.carnet.exists() else []


def test_chemins_sous_dot_claude(tmp_path):
    ctx = Contexte(dossier=tmp_path)
    assert ctx.cle == tmp_path / "jev" / "typesafe.key"
    assert ctx.etat == tmp_path / "jev" / "etat"
    assert ctx.carnet == tmp_path / "jev" / "decisions.jsonl"
    assert ctx.agents == Path(contexte.__file__).resolve().parents[2] / "agents"
    assert Contexte(dossier=tmp_path, agents_dir=tmp_path / "a").agents == tmp_path / "a"


def test_reponse_obtenue(tmp_path):
    ctx = make(tmp_path, Reseau(charge(noul(n=0.2))))
    resultat = ctx.interroger("boucle", "s1", {"a": 1}, Q)
    assert resultat.reponses["n"]["noul"] == 0.2
    assert lignes(ctx) == []


def test_echec_note_une_erreur_au_carnet(tmp_path):
    ctx = make(tmp_path, Reseau(erreur=OSError("x")))
    assert ctx.interroger("boucle", "s1", {}, Q) is None
    assert lignes(ctx)[0]["erreur"] == "OSError" and lignes(ctx)[0]["crochet"] == "boucle"


def test_disjoncteur_ouvert_pas_de_ligne_en_plus(tmp_path):
    ctx = make(tmp_path, Reseau(erreur=OSError("x")))
    ctx.interroger("boucle", "s1", {}, Q)
    assert ctx.interroger("boucle", "s1", {}, Q) is None
    assert len(lignes(ctx)) == 1
