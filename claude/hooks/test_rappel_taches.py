"""Tests du hook PostToolUse qui rappelle de tenir la file de tâches."""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).with_name("rappel-taches.py")


def appel(tmp_path, **entree):
    entree.setdefault("session_id", "s1")
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(entree), capture_output=True, text=True,
                       env={"XDG_STATE_HOME": str(tmp_path), "PATH": ""})
    assert r.returncode == 0
    return r.stdout.strip()


def file(tmp_path, taches):
    p = tmp_path / "asif" / "taches" / "s1.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"taches": taches}), encoding="utf-8")


def rappels(tmp_path, n, **entree):
    return [i for i in range(1, n + 1) if appel(tmp_path, **entree)]


def test_rappel_au_5e_appel_sans_file_puis_tous_les_20(tmp_path):
    assert rappels(tmp_path, 25) == [5, 25]
    sortie = json.loads(appel(tmp_path) or "{}")  # 26e : silencieux
    assert sortie == {}


def test_le_rappel_est_un_contexte_posttooluse(tmp_path):
    for _ in range(4):
        appel(tmp_path)
    ctx = json.loads(appel(tmp_path))["hookSpecificOutput"]
    assert ctx["hookEventName"] == "PostToolUse" and "taches ajoute" in ctx["additionalContext"]


def test_file_non_vide_silence_et_remet_a_zero(tmp_path):
    for _ in range(3):
        appel(tmp_path)
    file(tmp_path, [{"texte": "a", "etat": "faire"}])
    assert rappels(tmp_path, 10) == []
    file(tmp_path, [])  # `taches vide` : le compte repart de zéro
    assert rappels(tmp_path, 5) == [5]


def test_sous_agent_et_entree_invalide_ignores(tmp_path):
    assert rappels(tmp_path, 6, agent_id="a1") == []
    r = subprocess.run([sys.executable, str(HOOK)], input="pas du json", capture_output=True, text=True,
                       env={"XDG_STATE_HOME": str(tmp_path), "PATH": ""})
    assert r.returncode == 0 and r.stdout == ""


def test_file_entierement_faite_compte_comme_sans_file(tmp_path):
    file(tmp_path, [{"texte": "a", "etat": "fait"}, {"texte": "b", "etat": "bloque"}])
    assert rappels(tmp_path, 5) == [5]
