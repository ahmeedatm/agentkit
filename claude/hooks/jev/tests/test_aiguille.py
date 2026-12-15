import json
import urllib.error
from pathlib import Path

import pytest
from faux import Reseau, charge, choix

from jev import aiguille, etat
from jev.contexte import Contexte

ROUTES_ATTENDUES = ["trivial", "skill scope (idée)", "workflow deliver",
                    "petite-modif", "skill test",
                    "skill reverse-engineer-anything", "skill security-audit", "autre"]


@pytest.fixture
def ctx(tmp_path):
    (tmp_path / "jev").mkdir()
    (tmp_path / "jev" / "typesafe.key").write_text("cle-secrete-123")
    return Contexte(dossier=tmp_path)


def avec(ctx, reseau):
    return Contexte(dossier=ctx.dossier, ouvrir=reseau, horloge=lambda: 0.0)


def decisions(ctx):
    return [json.loads(l) for l in ctx.carnet.read_text().splitlines()]


def entree(prompt="le deploiement plante sans message d'erreur", session="s1"):
    return {"session_id": session, "hook_event_name": "UserPromptSubmit", "prompt": prompt}


def test_route_sure_donne_une_ligne_a_claude(ctx):
    reseau = Reseau(charge(choix("route", "workflow deliver", 0.91, ["autre"])))
    sortie = aiguille.executer(entree(), avec(ctx, reseau))
    sp = sortie["hookSpecificOutput"]
    assert sp["hookEventName"] == "UserPromptSubmit"
    texte = sp["additionalContext"]
    assert texte.startswith("Jev (aiguilleur) : workflow deliver (p=0.91). ")
    assert "workflow deliver" in texte.split("(p=0.91). ")[1]
    assert "Ignore-le s'il ne colle pas." in texte
    assert "tout appel Agent passe model (sonnet par défaut, haiku pour chercher)" in texte
    assert decisions(ctx)[0]["choix"] == "workflow deliver" and decisions(ctx)[0]["applique"] is True


def test_trivial_dit_que_rien_n_est_utile(ctx):
    reseau = Reseau(charge(choix("route", "trivial", 0.95, ["autre"])))
    texte = aiguille.executer(entree("c'est quoi git rebase ?"), avec(ctx, reseau))["hookSpecificOutput"]["additionalContext"]
    assert "Aucun skill, agent ni workflow n'est utile" in texte


def test_sous_le_seuil_rien(ctx):
    reseau = Reseau(charge(choix("route", "skill test", 0.59, ["autre"])))
    assert aiguille.executer(entree(), avec(ctx, reseau)) is None
    assert decisions(ctx)[0]["applique"] is False and decisions(ctx)[0]["choix"] == "skill test"


def test_seuil_inclus(ctx):
    reseau = Reseau(charge(choix("route", "skill test", aiguille.SEUIL, ["autre"])))
    assert aiguille.executer(entree(), avec(ctx, reseau)) is not None


def test_route_autre_rien(ctx):
    reseau = Reseau(charge(choix("route", "autre", 0.99, ["trivial"])))
    assert aiguille.executer(entree(), avec(ctx, reseau)) is None
    assert decisions(ctx)[0]["applique"] is False


def test_route_inconnue_rien(ctx):
    reseau = Reseau(charge(choix("route", "inventee", 0.99, ["autre"])))
    assert aiguille.executer(entree(), avec(ctx, reseau)) is None
    assert decisions(ctx)[0]["choix"] == "erreur" and decisions(ctx)[0]["erreur"] == "route_inconnue"


def test_jev_en_panne_rien_et_carnet_erreur(ctx):
    reseau = Reseau(erreur=urllib.error.URLError("hors ligne"))
    assert aiguille.executer(entree(), avec(ctx, reseau)) is None
    assert decisions(ctx)[0]["choix"] == "erreur" and decisions(ctx)[0]["erreur"] == "URLError"


def test_prompt_vide_pas_d_appel(ctx):
    reseau = Reseau(charge(choix("route", "trivial", 0.9)))
    assert aiguille.executer(entree("   "), avec(ctx, reseau)) is None
    assert reseau.requetes == []


def test_remet_le_compteur_de_la_session_a_zero(ctx):
    for nom in ("s1.json", "s1--a1.json", "s2.json"):
        (ctx.etat).mkdir(parents=True, exist_ok=True)
        (ctx.etat / nom).write_text("{}")
    aiguille.executer(entree(), avec(ctx, Reseau(erreur=OSError("x"))))
    assert sorted(p.name for p in ctx.etat.iterdir() if p.suffix == ".json") == ["s2.json"]


def test_le_message_part_masque_et_tronque(ctx):
    reseau = Reseau(charge(choix("route", "trivial", 0.9, ["autre"])))
    aiguille.executer(entree("mon token=abcdef123456 " + "x " * 600), avec(ctx, reseau))
    message = reseau.etats()[0]["message"]
    assert "abcdef123456" not in message and len(message) <= 500


def test_la_question_couvre_toutes_les_routes(ctx):
    reseau = Reseau(charge(choix("route", "trivial", 0.9, ["autre"])))
    aiguille.executer(entree(), avec(ctx, reseau))
    question = json.loads(reseau.requetes[0][0].data)["questions"]["route"]
    assert question["type"] == "choice"
    assert set(ROUTES_ATTENDUES) <= set(question["criteria"])
    assert all(question["criteria"].values())


def ecrire_portes(tmp_path, monkeypatch, contenu):
    f = tmp_path / "portes.json"
    f.write_text(contenu)
    monkeypatch.setenv("JEV_PORTES", str(f))


def test_le_catalogue_contient_les_anciennes_routes(ctx):
    reseau = Reseau(charge(choix("route", "trivial", 0.9, ["autre"])))
    aiguille.executer(entree(), avec(ctx, reseau))
    routes = list(json.loads(reseau.requetes[0][0].data)["questions"]["route"]["criteria"])
    assert set(ROUTES_ATTENDUES) <= set(routes) and len(ROUTES_ATTENDUES) == 8
    assert "front" not in routes and "skill interface" not in routes   # le visuel vit dans tafat


def test_catalogue_par_defaut_est_celui_du_plugin_avec_des_cibles_prefixees(monkeypatch):
    monkeypatch.delenv("JEV_PORTES", raising=False)
    assert aiguille.chemin_portes() == Path(aiguille.__file__).resolve().parents[2] / "portes.json"
    entrees = json.loads(aiguille.chemin_portes().read_text(encoding="utf-8"))
    cibles = [e["cible"] for e in entrees if e["type"] in ("skill", "agent", "workflow")]
    assert cibles and all(c.startswith("agentkit:") for c in cibles)


def test_catalogue_illisible_repli_sur_defaut_sur(ctx, tmp_path, monkeypatch):
    ecrire_portes(tmp_path, monkeypatch, "{pas du json")
    reseau = Reseau(charge(choix("route", "trivial", 0.95, ["autre"])))
    texte = aiguille.executer(entree("c'est quoi git ?"), avec(ctx, reseau))["hookSpecificOutput"]["additionalContext"]
    assert "Aucun skill, agent ni workflow n'est utile" in texte
    assert set(json.loads(reseau.requetes[0][0].data)["questions"]["route"]["criteria"]) == {"trivial", "autre"}


def test_catalogue_absent_ne_casse_rien(ctx, tmp_path, monkeypatch):
    monkeypatch.setenv("JEV_PORTES", str(tmp_path / "nexiste-pas.json"))
    reseau = Reseau(charge(choix("route", "autre", 0.9, ["trivial"])))
    assert aiguille.executer(entree(), avec(ctx, reseau)) is None


def test_au_dessus_du_seuil_fort_jev_ordonne_de_charger_la_skill(ctx):
    reseau = Reseau(charge(choix("route", "skill scope (idée)", aiguille.SEUIL_FORT, ["autre"])))
    texte = aiguille.executer(entree("fais-moi un écran"), avec(ctx, reseau))["hookSpecificOutput"]["additionalContext"]
    assert "Charge `agentkit:scope` avec l'outil Skill avant de répondre." in texte
    assert "Ignore-le" not in texte
    assert ".." not in texte


def test_entre_les_deux_seuils_conseil_simple(ctx):
    p = (aiguille.SEUIL + aiguille.SEUIL_FORT) / 2
    reseau = Reseau(charge(choix("route", "skill scope (idée)", p, ["autre"])))
    texte = aiguille.executer(entree("fais-moi un écran"), avec(ctx, reseau))["hookSpecificOutput"]["additionalContext"]
    assert "Charge `agentkit:scope` avec l'outil Skill" not in texte
    assert "scope" in texte


def test_seuil_fort_sans_effet_sur_un_workflow(ctx):
    reseau = Reseau(charge(choix("route", "workflow deliver", 0.99, ["autre"])))
    texte = aiguille.executer(entree(), avec(ctx, reseau))["hookSpecificOutput"]["additionalContext"]
    assert "avec l'outil Skill" not in texte and "workflow deliver" in texte


def test_porte_reservee_donne_sa_consigne_sans_forcer_de_skill(ctx, tmp_path, monkeypatch):
    catalogue = tmp_path / "portes.json"
    catalogue.write_text(json.dumps([
        {"id": "skill backlog", "type": "reservee", "cible": "backlog", "sous_guides": [],
         "quand": "Backlog perso.", "consigne": "Pas encore construit : voir l'issue"},
        {"id": "autre", "type": "aucune", "cible": "", "sous_guides": [], "quand": "Rien.", "consigne": ""},
    ]), encoding="utf-8")
    monkeypatch.setenv("JEV_PORTES", str(catalogue))
    reseau = Reseau(charge(choix("route", "skill backlog", 0.95, ["autre"])))
    texte = aiguille.executer(entree("ajoute ça à mon backlog"), avec(ctx, reseau))["hookSpecificOutput"]["additionalContext"]
    assert "Pas encore construit" in texte
    assert "Charge `" not in texte


def test_les_portes_d_un_autre_plugin_sont_ajoutees(tmp_path, monkeypatch):
    base = tmp_path / "base.json"
    base.write_text(json.dumps([{"id": "a", "type": "skill", "cible": "agentkit:a", "quand": "x", "consigne": "c", "sous_guides": []}]))
    extra = tmp_path / "extra.json"
    extra.write_text(json.dumps([{"id": "b", "type": "skill", "cible": "agentkit-perso:b", "quand": "y", "consigne": "c", "sous_guides": []}]))
    monkeypatch.setenv("JEV_PORTES", str(base))
    monkeypatch.setenv("JEV_PORTES_SUPPLEMENTS", str(extra))
    assert set(aiguille.charger_portes()) == {"a", "b"}
    monkeypatch.setenv("JEV_PORTES_SUPPLEMENTS", str(tmp_path / "absent.json"))
    assert set(aiguille.charger_portes()) == {"a"}


def test_le_catalogue_d_un_plugin_compagnon_ajoute_ses_routes(ctx, tmp_path, monkeypatch):
    """tafat livre un portes.json lu via $JEV_PORTES_SUPPLEMENTS (ou ~/.local/share/designkit/portes.json)."""
    suppl = tmp_path / "portes-tafat.json"
    suppl.write_text(json.dumps([{"id": "skill interface", "type": "skill", "cible": "designkit:interface",
                                  "quand": "Tout livrable visuel.", "consigne": "x", "sous_guides": []}]), encoding="utf-8")
    monkeypatch.setenv("JEV_PORTES_SUPPLEMENTS", str(suppl))
    reseau = Reseau(charge(choix("route", "skill interface", aiguille.SEUIL_FORT, ["autre"])))
    texte = aiguille.executer(entree("fais-moi un écran"), avec(ctx, reseau))["hookSpecificOutput"]["additionalContext"]
    assert "Charge `designkit:interface` avec l'outil Skill avant de répondre." in texte


def test_les_catalogues_compagnons_par_defaut_sont_perso_tafat_et_tugna(monkeypatch):
    monkeypatch.delenv("JEV_PORTES_SUPPLEMENTS", raising=False)
    monkeypatch.setattr(aiguille.Path, "home", classmethod(lambda cls: Path("/nexiste-pas")))
    assert aiguille.chemins_supplementaires() == [Path("/nexiste-pas/.local/share/agentkit-perso/portes.json"),
                                                  Path("/nexiste-pas/.local/share/designkit/portes.json"),
                                                  Path("/nexiste-pas/.local/share/videokit/portes.json")]
