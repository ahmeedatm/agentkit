"""Tests du hook PreToolUse qui refuse un outil tant que la demande n'a pas de tâche."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

DOSSIER = Path(__file__).parent
HOOK = DOSSIER / "exiger-taches.py"
RAPPEL = DOSSIER / "rappel-taches.py"


def lancer(script, tmp_path, env=None, **entree):
    entree.setdefault("session_id", "s1")
    e = {"XDG_STATE_HOME": str(tmp_path / "etat"), "CLAUDE_CONFIG_DIR": str(tmp_path), "PATH": "", **(env or {})}
    r = subprocess.run([sys.executable, str(script)], input=json.dumps(entree), capture_output=True, text=True, env=e)
    assert r.returncode == 0
    return r.stdout.strip()


def outil(tmp_path, nom="Bash", **kw):
    return lancer(HOOK, tmp_path, hook_event_name="PreToolUse", tool_name=nom, **kw)


def message(tmp_path, **kw):
    return lancer(RAPPEL, tmp_path, hook_event_name="UserPromptSubmit", prompt="fais x", **kw)


def liste(tmp_path, taches, ident="s1"):
    d = tmp_path / "tasks" / ident
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.json"):
        f.unlink()
    for i, t in enumerate(taches, 1):
        (d / f"{i}.json").write_text(json.dumps({"id": str(i), **t}), encoding="utf-8")


def refuse(sortie):
    if not sortie:
        return False
    sp = json.loads(sortie)["hookSpecificOutput"]
    assert sp["hookEventName"] == "PreToolUse" and sp["permissionDecision"] == "deny"
    assert "select:TaskCreate,TaskUpdate" in sp["permissionDecisionReason"]
    return True


def test_refus_sans_tache_avec_la_marche_a_suivre(tmp_path):
    message(tmp_path)
    assert refuse(outil(tmp_path))


def test_tache_ouverte_laisse_passer(tmp_path):
    message(tmp_path)
    liste(tmp_path, [{"subject": "a", "status": "in_progress"}])
    assert outil(tmp_path) == ""


def test_outils_jamais_refuses(tmp_path):
    message(tmp_path)
    for nom in ["ToolSearch", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskStop", "AskUserQuestion",
                "Skill", "EndConversation"]:
        assert outil(tmp_path, nom) == "", nom
    assert refuse(outil(tmp_path, "Read"))


def test_sous_agent_exempte(tmp_path):
    message(tmp_path)
    assert outil(tmp_path, agent_id="a1") == ""


def test_session_sans_interface_exemptee_mais_pas_cli_ni_orca(tmp_path):
    message(tmp_path)
    for ep in ["sdk-cli", "sdk-ts", "sdk-py"]:
        assert outil(tmp_path, env={"CLAUDE_CODE_ENTRYPOINT": ep}) == "", ep
    for ep in ["cli", "orca", ""]:
        assert refuse(outil(tmp_path, env={"CLAUDE_CODE_ENTRYPOINT": ep})), ep


def test_coupe_circuit_variable_et_fichier(tmp_path):
    message(tmp_path)
    assert outil(tmp_path, env={"AGENTKIT_TACHES_LIBRE": "1"}) == ""
    assert refuse(outil(tmp_path))
    (tmp_path / "etat" / "agentkit" / "taches" / "libre").touch()
    assert outil(tmp_path) == ""


def test_plafond_de_refus_par_demande_puis_laisse_passer(tmp_path):
    message(tmp_path)
    reponses = [refuse(outil(tmp_path)) for _ in range(14)]
    assert reponses == [True] * 10 + [False] * 4
    time.sleep(0.01)
    message(tmp_path)  # nouvelle demande : le compteur repart
    assert refuse(outil(tmp_path))


def test_tache_creee_puis_close_dans_la_demande_les_derniers_appels_passent(tmp_path):
    message(tmp_path)
    assert refuse(outil(tmp_path))
    time.sleep(0.02)
    liste(tmp_path, [{"subject": "a", "status": "completed"}])  # créée puis close depuis le message
    assert outil(tmp_path) == ""


def test_demande_close_puis_nouveau_message_redemande_une_tache(tmp_path):
    message(tmp_path)
    time.sleep(0.02)
    liste(tmp_path, [{"subject": "a", "status": "completed"}])
    assert outil(tmp_path) == ""
    time.sleep(0.02)
    message(tmp_path)
    assert refuse(outil(tmp_path))
    time.sleep(0.02)
    liste(tmp_path, [{"subject": "a", "status": "completed"}, {"subject": "b", "status": "pending"}])
    assert outil(tmp_path) == ""


def test_tache_bloquee_ne_compte_pas_comme_ouverte_mais_modifiee_depuis_le_message_passe(tmp_path):
    liste(tmp_path, [{"subject": "a", "status": "pending", "metadata": {"bloque": "2FA"}}])
    time.sleep(0.02)
    message(tmp_path)
    assert refuse(outil(tmp_path))


def test_echec_ouvert(tmp_path):
    r = subprocess.run([sys.executable, str(HOOK)], input="pas du json", capture_output=True, text=True,
                       env={"XDG_STATE_HOME": str(tmp_path), "PATH": ""})
    assert r.returncode == 0 and r.stdout == ""
    assert outil(tmp_path, session_id="") == ""
    # dossier d'état illisible : laisse passer
    (tmp_path / "etat").write_text("fichier, pas dossier", encoding="utf-8")
    assert outil(tmp_path) == ""


def test_lot_d_appels_paralleles_consomme_plusieurs_refus(tmp_path):
    message(tmp_path)
    e = {**os.environ, "XDG_STATE_HOME": str(tmp_path / "etat"), "CLAUDE_CONFIG_DIR": str(tmp_path),
         "CLAUDE_CODE_ENTRYPOINT": "cli", "AGENTKIT_TACHES_LIBRE": ""}
    entree = json.dumps({"session_id": "s1", "tool_name": "Bash", "hook_event_name": "PreToolUse"})
    procs = [subprocess.Popen([sys.executable, str(HOOK)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, env=e) for _ in range(12)]
    sorties = [p.communicate(entree)[0].strip() for p in procs]
    assert sum(1 for s in sorties if s) == 10


# --- Granularité : refus d'un titre de 3 actions ou plus ---

TROP = "Corrections, tests, captures après, onglet Orca, avis, commit et push"


def refus_titre(sortie):
    if not sortie:
        return None
    sp = json.loads(sortie)["hookSpecificOutput"]
    assert sp["permissionDecision"] == "deny"
    return sp["permissionDecisionReason"]


def titre(tmp_path, sujet, nom="TaskCreate", **kw):
    return outil(tmp_path, nom, tool_input={"subject": sujet}, **kw)


def test_titre_de_3_actions_refuse_avec_les_morceaux_et_l_exemple(tmp_path):
    message(tmp_path)
    raison = refus_titre(titre(tmp_path, "Corriger, tester et commiter"))
    assert raison and "3 actions" in raison
    assert "« Corriger »" in raison and "« tester »" in raison and "« commiter »" in raison
    assert "3.1 Corriger les écarts" in raison and "3.4 Commiter et pousser" in raison
    assert "à l'identique" in raison


def test_titre_de_7_actions_de_la_capture_refuse(tmp_path):
    message(tmp_path)
    assert "7 actions" in refus_titre(titre(tmp_path, TROP))


def test_titre_de_2_actions_accepte(tmp_path):
    message(tmp_path)
    assert titre(tmp_path, "Vérifier puis installer le plugin") == ""
    assert titre(tmp_path, "Lire le hook et le tester") == ""


def test_parentheses_guillemets_code_et_numero_ignores(tmp_path):
    message(tmp_path)
    for sujet in ["Corriger (les écarts, les tests, les captures)", "Renommer « a, b, c »", 'Lire "a, b, c"',
                  "Lancer `a, b, c`", "3.2 Lancer les tests", "3. Corriger la Veille"]:
        assert titre(tmp_path, sujet) == "", sujet


def test_deuxieme_envoi_identique_accepte_mais_pas_un_autre_titre(tmp_path):
    message(tmp_path)
    assert refus_titre(titre(tmp_path, "Supprimer les données, caches et réglages"))
    assert titre(tmp_path, "Supprimer les données, caches et réglages") == ""
    assert refus_titre(titre(tmp_path, "Supprimer les données, caches, cookies et réglages"))


def test_taskupdate_qui_change_le_titre_est_refuse(tmp_path):
    message(tmp_path)
    assert refus_titre(titre(tmp_path, TROP, nom="TaskUpdate"))
    assert titre(tmp_path, TROP, nom="TaskUpdate") == ""


def test_taskupdate_sans_titre_jamais_refuse(tmp_path):
    message(tmp_path)
    assert outil(tmp_path, "TaskUpdate", tool_input={"taskId": "1", "status": "in_progress"}) == ""
    assert outil(tmp_path, "TaskUpdate") == ""
    assert outil(tmp_path, "TaskCreate", tool_input={"description": "sans titre"}) == ""


def test_taskcreate_jamais_refuse_pour_absence_de_tache(tmp_path):
    message(tmp_path)
    assert titre(tmp_path, "Corriger la Veille") == ""


def test_titre_trop_long_dans_un_autre_outil_ignore(tmp_path):
    message(tmp_path)
    assert refuse(outil(tmp_path, "Bash", tool_input={"subject": TROP}))


def test_titre_exemptions_et_coupe_circuit(tmp_path):
    message(tmp_path)
    assert titre(tmp_path, TROP, agent_id="a1") == ""
    for ep in ["sdk-cli", "sdk-ts", "sdk-py"]:
        assert titre(tmp_path, TROP, env={"CLAUDE_CODE_ENTRYPOINT": ep}) == "", ep
    assert titre(tmp_path, TROP, env={"AGENTKIT_TACHES_LIBRE": "1"}) == ""
    (tmp_path / "etat" / "agentkit" / "taches").mkdir(parents=True, exist_ok=True)
    (tmp_path / "etat" / "agentkit" / "taches" / "libre").touch()
    assert titre(tmp_path, TROP) == ""


def test_titre_echec_ouvert(tmp_path):
    message(tmp_path)
    assert titre(tmp_path, TROP, session_id="") == ""
    assert outil(tmp_path, "TaskCreate", tool_input="pas un dict") == ""
    assert outil(tmp_path, "TaskCreate", tool_input={"subject": 42}) == ""
    import shutil
    shutil.rmtree(tmp_path / "etat")
    (tmp_path / "etat").write_text("fichier, pas dossier", encoding="utf-8")
    assert titre(tmp_path, TROP) == ""
