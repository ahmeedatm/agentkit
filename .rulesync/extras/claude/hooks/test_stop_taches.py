"""Tests du hook Stop de la file de tâches."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("stop-taches.py")


@pytest.fixture
def etat(tmp_path):
    def ecrire(taches, ident="s1"):
        p = tmp_path / "asif" / "taches" / f"{ident}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"taches": taches}), encoding="utf-8")
    return ecrire


def lancer(tmp_path, entree):
    r = subprocess.run([sys.executable, str(HOOK)], input=entree if isinstance(entree, str) else json.dumps(entree),
                       capture_output=True, text=True, env={"XDG_STATE_HOME": str(tmp_path), "PATH": ""})
    assert r.returncode == 0
    return r.stdout.strip()


def test_bloque_et_liste_les_taches_ouvertes(tmp_path, etat):
    etat([{"texte": "A", "etat": "fait"}, {"texte": "B", "etat": "faire"}, {"texte": "C", "etat": "faire"}])
    sortie = json.loads(lancer(tmp_path, {"session_id": "s1"}))
    assert sortie["decision"] == "block"
    assert "2. B" in sortie["reason"] and "3. C" in sortie["reason"] and "A" not in sortie["reason"]


def test_passe_si_tout_est_fait_ou_bloque(tmp_path, etat):
    etat([{"texte": "A", "etat": "fait"}, {"texte": "B", "etat": "bloque", "raison": "2FA"}])
    assert lancer(tmp_path, {"session_id": "s1"}) == ""


def test_passe_si_stop_hook_active(tmp_path, etat):
    etat([{"texte": "B", "etat": "faire"}])
    assert lancer(tmp_path, {"session_id": "s1", "stop_hook_active": True}) == ""


def test_passe_sans_file_ou_file_vide(tmp_path, etat):
    assert lancer(tmp_path, {"session_id": "absente"}) == ""
    etat([])
    assert lancer(tmp_path, {"session_id": "s1"}) == ""


def test_passe_sur_json_invalide_ou_etat_corrompu(tmp_path, etat):
    assert lancer(tmp_path, "pas du json") == ""
    p = tmp_path / "asif" / "taches" / "s1.json"
    p.parent.mkdir(parents=True)
    p.write_text("{cassé")
    assert lancer(tmp_path, {"session_id": "s1"}) == ""


def test_file_d_une_autre_session_ignoree(tmp_path, etat):
    etat([{"texte": "B", "etat": "faire"}], ident="autre")
    assert lancer(tmp_path, {"session_id": "s1"}) == ""
