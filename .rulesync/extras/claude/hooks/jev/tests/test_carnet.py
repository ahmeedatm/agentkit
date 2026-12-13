import json
import stat

from jev import carnet


def lignes(chemin):
    return [json.loads(l) for l in chemin.read_text().splitlines()]


def test_une_decision_une_ligne(tmp_path):
    chemin = tmp_path / "jev" / "decisions.jsonl"
    carnet.noter(chemin, "aiguille", "workflow enquete", 0.91234, 330, True, 440, "s1", horloge=lambda: 0.0)
    assert lignes(chemin) == [{"ts": "1970-01-01T00:00:00Z", "crochet": "aiguille", "choix": "workflow enquete",
                               "p": 0.912, "ms": 330, "applique": True, "jetons": 440, "session": "s1"}]


def test_le_fichier_est_en_600_et_s_allonge(tmp_path):
    chemin = tmp_path / "decisions.jsonl"
    carnet.noter(chemin, "modele", "chercher", 0.9, 10, True, 1, "s1")
    carnet.noter(chemin, "modele", "reflechir", 0.7, 12, False, 1, "s1")
    assert stat.S_IMODE(chemin.stat().st_mode) == 0o600
    assert [l["choix"] for l in lignes(chemin)] == ["chercher", "reflechir"]


def test_echec_choix_erreur_et_type(tmp_path):
    chemin = tmp_path / "decisions.jsonl"
    carnet.noter_erreur(chemin, "boucle", "delai", 1500, "s2", horloge=lambda: 0.0)
    ligne = lignes(chemin)[0]
    assert ligne["choix"] == "erreur" and ligne["erreur"] == "delai"
    assert ligne["applique"] is False and ligne["crochet"] == "boucle" and ligne["ms"] == 1500


def test_aucun_texte_libre_dans_les_champs(tmp_path):
    chemin = tmp_path / "decisions.jsonl"
    carnet.noter(chemin, "aiguille", "trivial", 0.8, 1, True, 1, "s1")
    carnet.noter_erreur(chemin, "aiguille", "OSError", 1, "s1")
    champs = {k for l in lignes(chemin) for k in l}
    assert champs <= {"ts", "crochet", "choix", "p", "ms", "applique", "jetons", "session", "erreur"}


def test_disque_inaccessible_ne_plante_pas(tmp_path):
    (tmp_path / "bloc").write_text("je suis un fichier")
    carnet.noter(tmp_path / "bloc" / "decisions.jsonl", "aiguille", "trivial", 0.8, 1, True, 1, "s1")
