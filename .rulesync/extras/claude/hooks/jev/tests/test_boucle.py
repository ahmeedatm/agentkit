import json
import stat

import pytest
from faux import Reseau, charge, noul

from jev import boucle, etat
from jev.contexte import Contexte


@pytest.fixture
def ctx(tmp_path):
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("cle-secrete-123")
    return Contexte(dossier=tmp_path)


def avec(ctx, reseau):
    return Contexte(dossier=ctx.dossier, ouvrir=reseau, horloge=lambda: 0.0)


def jev_dit(repete, besoin):
    return Reseau(charge(noul(repete=repete, besoin=besoin)))


def appel(n=0, transcript=None, **extra):
    return {"session_id": "s1", "hook_event_name": "PostToolUse", "tool_name": "Bash",
            "tool_input": {"command": f"ls {n}"}, "tool_response": {"stdout": f"sortie {n}"},
            "transcript_path": transcript, **extra}


def amorcer(ctx, appels, replanifie=False, session="s1", agent=None):
    derniers = [{"outil": "Bash", "empreinte_args": f"a{i}", "taille_resultat": 3, "empreinte_resultat": f"r{i}"}
                for i in range(min(appels, 4))]
    etat.ecrire(etat.chemin(ctx.etat, session, agent), {"appels": appels, "replanifie": replanifie, "derniers": derniers})


def decisions(ctx):
    return [json.loads(l) for l in ctx.carnet.read_text().splitlines()] if ctx.carnet.exists() else []


def relu(ctx, agent=None):
    return etat.lire(etat.chemin(ctx.etat, "s1", agent))


@pytest.mark.parametrize("appels,attendu", [(5, False), (6, True), (7, False), (8, False), (9, True), (12, True), (10, False)])
def test_doit_demander(appels, attendu):
    assert boucle.doit_demander(appels) is attendu


@pytest.mark.parametrize("repete,besoin,deja,attendu", [
    (None, 0.1, False, "continuer"), (0.9, None, False, "continuer"), (0.79, 0.1, False, "continuer"),
    (0.8, 0.9, False, "replanifier"), (0.95, 0.1, False, "replanifier"),
    (0.9, 0.49, True, "rendre_la_main"), (0.9, 0.5, True, "continuer"), (0.5, 0.1, True, "continuer")])
def test_politique(repete, besoin, deja, attendu):
    assert boucle.decider(repete, besoin, deja) == attendu


def test_sous_le_seuil_on_compte_sans_appeler_jev(ctx):
    reseau = jev_dit(0.9, 0.1)
    assert boucle.executer(appel(), avec(ctx, reseau)) is None
    assert reseau.requetes == []
    chemin = etat.chemin(ctx.etat, "s1")
    assert relu(ctx)["appels"] == 1 and stat.S_IMODE(chemin.stat().st_mode) == 0o600


def test_le_sixieme_appel_interroge_jev_avec_but_et_actions(ctx, tmp_path):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps({"type": "user", "message": {"role": "user", "content": "corrige le bug token=abcdef123456"}}))
    amorcer(ctx, 5)
    reseau = jev_dit(0.1, 0.9)
    boucle.executer(appel(5, str(transcript)), avec(ctx, reseau))
    state = reseau.etats()[0]
    assert "abcdef123456" not in state["but"] and state["but"].startswith("corrige le bug")
    assert len(state["dernieres_actions"]) == 4
    assert set(state["dernieres_actions"][0]) == {"outil", "empreinte_args", "taille_resultat", "empreinte_resultat"}
    assert "sortie 5" not in json.dumps(state) and "ls 5" not in json.dumps(state)


def test_les_deux_questions_de_boucle_py(ctx):
    amorcer(ctx, 5)
    reseau = jev_dit(0.1, 0.9)
    boucle.executer(appel(), avec(ctx, reseau))
    questions = json.loads(reseau.requetes[0][0].data)["questions"]
    assert set(questions) == {"repete", "besoin"} and all(q["type"] == "noul" for q in questions.values())
    assert "refont la même tentative" in questions["repete"]["instructions"]


def test_repetition_replanifie_une_fois(ctx):
    amorcer(ctx, 5)
    sortie = boucle.executer(appel(), avec(ctx, jev_dit(0.9, 0.9)))
    assert sortie == {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": boucle.NOTE_REPLANIFIER}}
    assert relu(ctx)["replanifie"] is True
    ligne = decisions(ctx)[0]
    assert ligne["crochet"] == "boucle" and ligne["choix"] == "replanifier" and ligne["applique"] is True and ligne["p"] == 0.9


def test_toujours_en_rond_rend_la_main(ctx):
    amorcer(ctx, 8, replanifie=True)
    sortie = boucle.executer(appel(), avec(ctx, jev_dit(0.9, 0.2)))
    assert sortie["hookSpecificOutput"]["additionalContext"] == boucle.NOTE_RENDRE


def test_besoin_reel_continue(ctx):
    amorcer(ctx, 8, replanifie=True)
    assert boucle.executer(appel(), avec(ctx, jev_dit(0.9, 0.8))) is None
    assert decisions(ctx)[0]["choix"] == "continuer" and decisions(ctx)[0]["applique"] is False


def test_pas_de_repetition_continue(ctx):
    amorcer(ctx, 5)
    assert boucle.executer(appel(), avec(ctx, jev_dit(0.3, 0.9))) is None
    assert relu(ctx)["replanifie"] is False


def test_entre_deux_questions_pas_d_appel(ctx):
    amorcer(ctx, 6)
    reseau = jev_dit(0.9, 0.1)
    assert boucle.executer(appel(), avec(ctx, reseau)) is None
    assert reseau.requetes == []


def test_jev_en_panne_continue_et_compte_quand_meme(ctx):
    amorcer(ctx, 5)
    assert boucle.executer(appel(), avec(ctx, Reseau(erreur=OSError("x")))) is None
    assert relu(ctx)["appels"] == 6
    assert decisions(ctx)[0]["choix"] == "erreur"


def test_un_sous_agent_a_son_propre_compteur(ctx):
    amorcer(ctx, 5)
    boucle.executer(appel(agent_id="a1"), avec(ctx, jev_dit(0.9, 0.9)))
    assert relu(ctx, "a1")["appels"] == 1 and relu(ctx)["appels"] == 5


def test_efface_les_vieux_etats(ctx):
    import os
    ctx.etat.mkdir(parents=True, exist_ok=True)
    vieux = ctx.etat / "vieux.json"
    vieux.write_text("{}")
    os.utime(vieux, (1.0, 1.0))
    plus_tard = Contexte(dossier=ctx.dossier, ouvrir=jev_dit(0.1, 0.1), horloge=lambda: 1e9)
    boucle.executer(appel(), plus_tard)
    assert not vieux.exists()


def test_entree_sans_outil_ne_plante_pas(ctx):
    assert boucle.executer({"session_id": "s1"}, avec(ctx, jev_dit(0.9, 0.9))) is None
