"""Tests du hook PostToolUse qui rappelle de tenir la file de tâches."""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).with_name("rappel-taches.py")


def appel(tmp_path, t3=None, **entree):
    entree.setdefault("session_id", "s1")
    env = {"XDG_STATE_HOME": str(tmp_path), "PATH": ""}
    if t3:
        env["T3CODE_THREAD_ID"] = t3
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(entree), capture_output=True, text=True, env=env)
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


def bash(commande):
    return {"tool_name": "Bash", "tool_input": {"command": commande}}


def test_sous_t3_chaque_changement_de_file_demande_le_renommage(tmp_path):
    file(tmp_path, [{"texte": "a", "etat": "fait"}, {"texte": "b", "etat": "faire"}, {"texte": "c", "etat": "faire"}])
    ctx = json.loads(appel(tmp_path, t3="th1", **bash("cd x && taches fait 1 >/dev/null")))
    texte = ctx["hookSpecificOutput"]["additionalContext"]
    assert "t3_thread_update" in texte and "[2/3]" in texte


def test_sous_t3_file_close_demande_de_retirer_le_prefixe(tmp_path):
    file(tmp_path, [])
    texte = json.loads(appel(tmp_path, t3="th1", **bash("taches vide")))["hookSpecificOutput"]["additionalContext"]
    assert "sans préfixe" in texte


def test_hors_t3_ou_taches_voir_pas_de_demande_de_renommage(tmp_path):
    file(tmp_path, [{"texte": "a", "etat": "faire"}])
    assert appel(tmp_path, **bash("taches fait 1")) == ""
    assert appel(tmp_path, t3="th1", **bash("taches voir")) == ""


def test_sous_t3_file_toute_close_garde_n_sur_n_comme_taches(tmp_path):
    file(tmp_path, [{"texte": "a", "etat": "fait"}, {"texte": "b", "etat": "bloque"}])
    texte = json.loads(appel(tmp_path, t3="th1", **bash("taches fait 2")))["hookSpecificOutput"]["additionalContext"]
    assert "[2/2]" in texte


def test_taches_cite_dans_un_message_ne_demande_pas_de_renommage(tmp_path):
    file(tmp_path, [{"texte": "a", "etat": "faire"}])
    for c in ('git commit -m "taches fait: renommage"', 'grep "taches vide" f', "echo taches ajoute x"):
        assert appel(tmp_path, t3="th1", **bash(c)) == "", c
    for c in ("a && taches fait 1", "x; ~/bin/taches ajoute y", "taches vide"):
        assert "t3_thread_update" in appel(tmp_path, t3="th1", **bash(c)), c


def test_message_utilisateur_sans_file_rappelle_avant_le_premier_outil(tmp_path):
    ctx = json.loads(appel(tmp_path, hook_event_name="UserPromptSubmit", prompt="fais x"))["hookSpecificOutput"]
    assert ctx["hookEventName"] == "UserPromptSubmit" and "taches ajoute" in ctx["additionalContext"]


def test_message_utilisateur_avec_file_ouverte_silencieux(tmp_path):
    file(tmp_path, [{"texte": "a", "etat": "faire"}])
    assert appel(tmp_path, hook_event_name="UserPromptSubmit", prompt="fais x") == ""


def test_message_utilisateur_ne_compte_pas_comme_un_outil(tmp_path):
    for _ in range(4):
        appel(tmp_path, hook_event_name="UserPromptSubmit", prompt="x")
    assert rappels(tmp_path, 5) == [5]
