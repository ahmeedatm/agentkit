import copy
import json
from pathlib import Path

import pytest
from faux import Reseau, charge, choix

from jev import modele
from jev.contexte import Contexte


@pytest.fixture
def ctx(tmp_path):
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("cle-secrete-123")
    (tmp_path / "agents").mkdir()
    (tmp_path / "agents" / "debugger.md").write_text("---\nname: debugger\nmodel: sonnet\n---\ncorps\n")
    (tmp_path / "agents" / "libre.md").write_text("---\nname: libre\ndescription: sans modèle\n---\nmodel: haiku\n")
    return Contexte(dossier=tmp_path, agents_dir=tmp_path / "agents")


def avec(ctx, reseau):
    return Contexte(dossier=ctx.dossier, agents_dir=ctx.agents, ouvrir=reseau, horloge=lambda: 0.0)


def jev_dit(genre, p):
    return Reseau(charge(choix("genre", genre, p, ["reflechir" if genre == "chercher" else "chercher"])))


def entree(**outil):
    tool_input = {"description": "Lister les .sh", "prompt": "Liste les fichiers .sh de hooks", "subagent_type": "Explore", **outil}
    return {"session_id": "s1", "hook_event_name": "PreToolUse", "tool_name": "Agent", "tool_input": tool_input}


def decisions(ctx):
    return [json.loads(l) for l in ctx.carnet.read_text().splitlines()]


def modele_impose(sortie):
    return sortie["hookSpecificOutput"]["updatedInput"]["model"]


def test_chercher_donne_haiku(ctx):
    sortie = modele.executer(entree(), avec(ctx, jev_dit("chercher", 0.95)))
    sp = sortie["hookSpecificOutput"]
    assert sp["hookEventName"] == "PreToolUse"
    assert sp["updatedInput"] == {"description": "Lister les .sh", "prompt": "Liste les fichiers .sh de hooks",
                                  "subagent_type": "Explore", "model": "haiku"}
    assert "permissionDecision" not in sp
    assert decisions(ctx)[0]["choix"] == "chercher" and decisions(ctx)[0]["applique"] is True


def test_reflechir_donne_sonnet(ctx):
    assert modele_impose(modele.executer(entree(), avec(ctx, jev_dit("reflechir", 0.9)))) == "sonnet"


def test_n_altere_pas_l_entree_d_origine(ctx):
    e = entree()
    avant = copy.deepcopy(e)
    modele.executer(e, avec(ctx, jev_dit("chercher", 0.95)))
    assert e == avant


def test_sous_le_seuil_rien(ctx):
    assert modele.executer(entree(), avec(ctx, jev_dit("chercher", 0.79))) is None
    assert decisions(ctx)[0]["applique"] is False


def test_seuil_inclus(ctx):
    assert modele.executer(entree(), avec(ctx, jev_dit("chercher", 0.8))) is not None


@pytest.mark.parametrize("fixe", ["opus", "fable", "claude-opus-5-5", "Fable"])
def test_opus_et_fable_demandes_restent(ctx, fixe):
    reseau = jev_dit("chercher", 0.99)
    assert modele.executer(entree(model=fixe), avec(ctx, reseau)) is None
    assert reseau.requetes == []


def test_agent_qui_fixe_son_modele_reste(ctx):
    reseau = jev_dit("chercher", 0.99)
    assert modele.executer(entree(subagent_type="asif:debugger"), avec(ctx, reseau)) is None
    assert reseau.requetes == []


def test_agent_prefixe_qui_fixe_son_modele_reste(ctx):
    reseau = jev_dit("chercher", 0.99)
    assert modele.executer(entree(subagent_type="asif:debugger"), avec(ctx, reseau)) is None
    assert reseau.requetes == []


def test_agent_prefixe_impeccable_reste_meme_sans_fichier(ctx):
    reseau = jev_dit("chercher", 0.99)
    assert modele.executer(entree(subagent_type="tafat:impeccable-documenter"), avec(ctx, reseau)) is None
    assert reseau.requetes == []


def test_agent_prefixe_sans_modele_est_classe(ctx):
    assert modele_impose(modele.executer(entree(subagent_type="asif:libre"), avec(ctx, jev_dit("chercher", 0.9)))) == "haiku"


def test_agent_d_un_autre_plugin_n_ouvre_pas_nos_agents(ctx):
    reseau = jev_dit("chercher", 0.9)
    assert modele.executer(entree(subagent_type="autre:debugger"), avec(ctx, reseau)) is not None
    assert len(reseau.requetes) == 1


def test_prefixe_double_ou_qui_remonte_n_ouvre_rien(ctx):
    for faux in ("asif:asif:debugger", "asif:../secret", "asif:"):
        reseau = jev_dit("chercher", 0.9)
        assert modele.executer(entree(subagent_type=faux), avec(ctx, reseau)) is not None
        assert len(reseau.requetes) == 1


def test_les_agents_viennent_du_dossier_du_plugin_par_defaut():
    racine = Path(modele.__file__).resolve().parents[2]
    assert Contexte().agents == racine / "agents"
    assert (racine / "agents").is_dir()


def test_agent_impeccable_reste(ctx):
    reseau = jev_dit("chercher", 0.99)
    assert modele.executer(entree(subagent_type="tafat:impeccable-documenter"), avec(ctx, reseau)) is None
    assert reseau.requetes == []


def test_agent_sans_modele_dans_le_frontmatter_est_classe(ctx):
    assert modele_impose(modele.executer(entree(subagent_type="libre"), avec(ctx, jev_dit("chercher", 0.9)))) == "haiku"


def test_sans_subagent_type_est_classe(ctx):
    e = entree()
    del e["tool_input"]["subagent_type"]
    assert modele_impose(modele.executer(e, avec(ctx, jev_dit("reflechir", 0.9)))) == "sonnet"


def test_nom_d_agent_qui_remonte_n_ouvre_rien(ctx):
    (ctx.dossier / "secret.md").write_text("---\nmodel: sonnet\n---\n")
    reseau = jev_dit("chercher", 0.9)
    assert modele.executer(entree(subagent_type="../secret"), avec(ctx, reseau)) is not None
    assert len(reseau.requetes) == 1


def test_modele_deja_choisi_ne_sort_rien(ctx):
    assert modele.executer(entree(model="haiku"), avec(ctx, jev_dit("chercher", 0.95))) is None
    assert decisions(ctx)[0]["applique"] is False


def test_sonnet_demande_mais_tache_de_recherche_passe_a_haiku(ctx):
    assert modele_impose(modele.executer(entree(model="sonnet"), avec(ctx, jev_dit("chercher", 0.95)))) == "haiku"


def test_jev_en_panne_rien(ctx):
    assert modele.executer(entree(), avec(ctx, Reseau(erreur=OSError("x")))) is None
    assert decisions(ctx)[0]["choix"] == "erreur"


def test_entree_sans_tool_input_dict(ctx):
    assert modele.executer({"session_id": "s1", "tool_input": "texte"}, avec(ctx, jev_dit("chercher", 0.9))) is None


def test_la_tache_part_masquee_et_tronquee(ctx):
    reseau = jev_dit("chercher", 0.95)
    modele.executer(entree(prompt="password=hunter2hunter2 " + "mot " * 400), avec(ctx, reseau))
    etat = reseau.etats()[0]
    assert "hunter2" not in etat["tache"] and len(etat["tache"]) <= 500 and etat["description"] == "Lister les .sh"
