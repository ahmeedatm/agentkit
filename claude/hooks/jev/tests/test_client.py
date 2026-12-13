import json
import stat
import time
import urllib.error

from faux import Reseau as ReseauFaux
from jev.client import Jev

QUESTIONS = {"m": {"type": "choice", "instructions": "?", "criteria": {"a": "A", "b": "B"}},
             "n": {"type": "noul", "instructions": "?"}}
BON = {"model": "jev-1", "answers": {
    "m": {"type": "choice", "choice": "a", "confidence": 1.0, "probabilities": {"a": 0.9, "b": 0.1}},
    "n": {"type": "noul", "noul": 0.4}}, "usage": {"input_tokens": 388, "output_tokens": 52}}


def Reseau(corps=BON, **kw):
    return ReseauFaux(corps, **kw)


def jev(tmp_path, reseau, cle="cle-secrete-123", horloge=lambda: 1000.0):
    if cle is not None:
        (tmp_path / "typesafe.key").write_text(cle + "\n")
    return Jev(tmp_path / "typesafe.key", tmp_path / "etat", ouvrir=reseau, horloge=horloge)


def test_reponse_valide(tmp_path):
    reseau = Reseau()
    resultat = jev(tmp_path, reseau).demander({"message": "salut"}, QUESTIONS)
    assert resultat.erreur is None
    assert resultat.reponses["m"]["probabilities"]["a"] == 0.9
    assert resultat.jetons == 440
    assert resultat.ms >= 0


def test_requete_envoyee(tmp_path):
    reseau = Reseau()
    jev(tmp_path, reseau).demander({"message": "salut"}, QUESTIONS)
    requete, _ = reseau.requetes[0]
    assert requete.full_url == "https://api.typesafe.ai/v1/systemone"
    assert requete.get_header("Authorization") == "Bearer cle-secrete-123"
    corps = json.loads(requete.data)
    assert corps == {"model": "jev-latest", "state": {"message": "salut"}, "questions": QUESTIONS}


def test_cle_absente_pas_d_appel(tmp_path):
    reseau = Reseau()
    resultat = jev(tmp_path, reseau, cle=None).demander({}, QUESTIONS)
    assert resultat.erreur == "cle_absente" and resultat.reponses is None
    assert reseau.requetes == []


def test_erreur_http_ouvre_le_disjoncteur(tmp_path):
    erreur = urllib.error.HTTPError("u", 500, "boom", {}, None)
    reseau = Reseau(erreur=erreur)
    client = jev(tmp_path, reseau)
    assert client.demander({}, QUESTIONS).erreur == "HTTPError"
    assert client.demander({}, QUESTIONS).erreur == "disjoncteur"
    assert len(reseau.requetes) == 1


def test_disjoncteur_se_referme_apres_10_minutes(tmp_path):
    maintenant = [1000.0]
    reseau = Reseau(erreur=OSError("reseau"))
    client = jev(tmp_path, reseau, horloge=lambda: maintenant[0])
    client.demander({}, QUESTIONS)
    maintenant[0] += 599
    assert client.demander({}, QUESTIONS).erreur == "disjoncteur"
    maintenant[0] += 2
    assert client.demander({}, QUESTIONS).erreur == "OSError"
    assert len(reseau.requetes) == 2


def test_fichier_du_disjoncteur_en_600(tmp_path):
    jev(tmp_path, Reseau(erreur=OSError("x"))).demander({}, QUESTIONS)
    fichiers = list((tmp_path / "etat").iterdir())
    assert fichiers and all(stat.S_IMODE(f.stat().st_mode) == 0o600 for f in fichiers)


def test_json_invalide(tmp_path):
    resultat = jev(tmp_path, Reseau(corps=b"<html>")).demander({}, QUESTIONS)
    assert resultat.erreur == "JSONDecodeError" and resultat.reponses is None


def test_reponse_de_mauvaise_forme(tmp_path):
    mauvais = {"answers": {"m": {"probabilities": {"a": 1.0}}}}  # il manque la question n
    assert jev(tmp_path, Reseau(corps=mauvais)).demander({}, QUESTIONS).erreur == "reponse_illisible"


def test_noul_non_numerique_refuse(tmp_path):
    mauvais = json.loads(json.dumps(BON))
    mauvais["answers"]["n"]["noul"] = "oui"
    assert jev(tmp_path, Reseau(corps=mauvais)).demander({}, QUESTIONS).erreur == "reponse_illisible"


def test_delai_total_depasse(tmp_path):
    debut = time.monotonic()
    resultat = jev(tmp_path, Reseau(pause=1.0)).demander({}, QUESTIONS, delai=0.05)
    assert resultat.erreur == "delai"
    assert time.monotonic() - debut < 0.5


def test_la_cle_ne_fuit_pas_dans_le_resultat(tmp_path):
    resultat = jev(tmp_path, Reseau(erreur=OSError("cle-secrete-123"))).demander({}, QUESTIONS)
    assert "cle-secrete-123" not in repr(resultat)
