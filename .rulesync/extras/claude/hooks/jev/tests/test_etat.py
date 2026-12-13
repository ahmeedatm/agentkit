import json
import os
import stat

from jev import etat

DEUX_JOURS = 2 * 24 * 3600


def test_chemin_par_session_et_par_agent(tmp_path):
    assert etat.chemin(tmp_path, "abc").name == "abc.json"
    assert etat.chemin(tmp_path, "abc", "a1").name == "abc--a1.json"


def test_chemin_ne_sort_pas_du_dossier(tmp_path):
    assert etat.chemin(tmp_path, "../../etc/passwd").parent == tmp_path


def test_lecture_fichier_absent_ou_abime(tmp_path):
    vide = {"appels": 0, "replanifie": False, "derniers": []}
    assert etat.lire(tmp_path / "rien.json") == vide
    (tmp_path / "abime.json").write_text("{pas du json")
    assert etat.lire(tmp_path / "abime.json") == vide
    (tmp_path / "liste.json").write_text("[1]")
    assert etat.lire(tmp_path / "liste.json") == vide


def test_ecriture_en_600_puis_relecture(tmp_path):
    chemin = etat.chemin(tmp_path / "etat", "s1")
    etat.ecrire(chemin, {"appels": 3, "replanifie": True, "derniers": []})
    assert stat.S_IMODE(chemin.stat().st_mode) == 0o600
    assert etat.lire(chemin)["appels"] == 3


def test_enregistrer_un_appel_sans_muter_l_original():
    avant = {"appels": 0, "replanifie": False, "derniers": []}
    apres = etat.enregistrer(avant, "Bash", {"command": "ls /secret"}, {"stdout": "a\nb"})
    assert avant["appels"] == 0 and avant["derniers"] == []
    assert apres["appels"] == 1
    action = apres["derniers"][0]
    assert action["outil"] == "Bash" and action["taille_resultat"] == len(json.dumps({"stdout": "a\nb"}, sort_keys=True))
    assert set(action) == {"outil", "empreinte_args", "taille_resultat", "empreinte_resultat"}


def test_aucun_texte_dans_l_etat():
    apres = etat.enregistrer({"appels": 0, "replanifie": False, "derniers": []},
                             "Bash", {"command": "cat motdepasse.txt"}, "contenu très privé")
    brut = json.dumps(apres)
    assert "motdepasse" not in brut and "privé" not in brut


def test_garde_les_quatre_derniers():
    e = {"appels": 0, "replanifie": False, "derniers": []}
    for i in range(6):
        e = etat.enregistrer(e, "Read", {"n": i}, f"r{i}")
    assert e["appels"] == 6 and len(e["derniers"]) == 4
    assert e["derniers"][-1]["empreinte_args"] == etat.empreinte({"n": 5})


def test_meme_appel_meme_empreinte():
    assert etat.empreinte({"a": 1, "b": 2}) == etat.empreinte({"b": 2, "a": 1})
    assert etat.empreinte("x") != etat.empreinte("y")


def test_reinitialiser_la_session_seulement(tmp_path):
    for nom in ("s1.json", "s1--a1.json", "s10.json", "s2.json", "disjoncteur"):
        (tmp_path / nom).write_text("{}")
    etat.reinitialiser(tmp_path, "s1")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["disjoncteur", "s10.json", "s2.json"]


def test_nettoyer_les_vieux_fichiers(tmp_path):
    vieux, frais = tmp_path / "vieux.json", tmp_path / "frais.json"
    vieux.write_text("{}"), frais.write_text("{}")
    os.utime(vieux, (1000.0, 1000.0))
    os.utime(frais, (1000.0 + DEUX_JOURS, 1000.0 + DEUX_JOURS))
    etat.nettoyer(tmp_path, maintenant=1000.0 + DEUX_JOURS + 60)
    assert [p.name for p in tmp_path.iterdir()] == ["frais.json"]


def test_dossier_absent_ne_plante_pas(tmp_path):
    etat.reinitialiser(tmp_path / "rien", "s1")
    etat.nettoyer(tmp_path / "rien", maintenant=1.0)
