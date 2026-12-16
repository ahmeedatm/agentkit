"""Tests du hook qui rappelle la liste de tâches native et l'affiche (carte Orca)."""
import json
import subprocess
import sys
from pathlib import Path

HOOK = Path(__file__).with_name("rappel-taches.py")


def appel(tmp_path, env=None, **entree):
    entree.setdefault("session_id", "s1")
    e = {"XDG_STATE_HOME": str(tmp_path / "etat"), "CLAUDE_CONFIG_DIR": str(tmp_path), "PATH": "", **(env or {})}
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(entree), capture_output=True, text=True, env=e)
    assert r.returncode == 0
    return r.stdout.strip()


def liste(tmp_path, taches, ident="s1"):
    d = tmp_path / "tasks" / ident
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.json"):
        f.unlink()
    for i, t in enumerate(taches, 1):
        (d / f"{i}.json").write_text(json.dumps({"id": str(i), **t}), encoding="utf-8")


def rappels(tmp_path, n, **entree):
    return [i for i in range(1, n + 1) if appel(tmp_path, **entree)]


def contexte(sortie):
    return json.loads(sortie)["hookSpecificOutput"]


def ouverte(tmp_path):
    liste(tmp_path, [{"subject": "a", "status": "in_progress"}])


def test_liste_ouverte_inchangee_rappel_non_bloquant_au_12e_appel_puis_tous_les_20(tmp_path):
    ouverte(tmp_path)
    assert rappels(tmp_path, 35) == [12, 32]


def test_le_rappel_demande_un_taskupdate(tmp_path):
    ouverte(tmp_path)
    for _ in range(11):
        appel(tmp_path)
    ctx = contexte(appel(tmp_path))
    assert ctx["hookEventName"] == "PostToolUse" and "TaskUpdate" in ctx["additionalContext"]
    assert "permissionDecision" not in ctx


def test_taskupdate_remet_le_compteur_a_zero(tmp_path):
    ouverte(tmp_path)
    for _ in range(8):
        appel(tmp_path)
    appel(tmp_path, tool_name="TaskUpdate")
    assert rappels(tmp_path, 11) == []


def test_sans_tache_ouverte_pas_de_rappel_en_cours_de_route(tmp_path):
    assert rappels(tmp_path, 15) == []
    liste(tmp_path, [{"subject": "a", "status": "completed"}])
    assert rappels(tmp_path, 15) == []


def test_sous_agent_et_entree_invalide_ignores(tmp_path):
    ouverte(tmp_path)
    assert rappels(tmp_path, 14, agent_id="a1") == []
    r = subprocess.run([sys.executable, str(HOOK)], input="pas du json", capture_output=True, text=True,
                       env={"XDG_STATE_HOME": str(tmp_path), "PATH": ""})
    assert r.returncode == 0 and r.stdout == ""


def test_message_utilisateur_sans_tache_ouverte_rappelle_avant_le_premier_outil(tmp_path):
    ctx = contexte(appel(tmp_path, hook_event_name="UserPromptSubmit", prompt="fais x"))
    assert ctx["hookEventName"] == "UserPromptSubmit" and "TaskCreate" in ctx["additionalContext"]
    assert "2 étapes" not in ctx["additionalContext"] and "ignore" not in ctx["additionalContext"]


def test_message_utilisateur_avec_tache_ouverte_silencieux(tmp_path):
    liste(tmp_path, [{"subject": "a", "status": "in_progress"}])
    assert appel(tmp_path, hook_event_name="UserPromptSubmit", prompt="fais x") == ""


def test_message_utilisateur_ne_compte_pas_comme_un_outil(tmp_path):
    ouverte(tmp_path)
    for _ in range(11):
        appel(tmp_path, hook_event_name="UserPromptSubmit", prompt="x")
    assert rappels(tmp_path, 12) == [12]


def test_message_utilisateur_pose_le_repere_de_la_demande(tmp_path):
    appel(tmp_path, hook_event_name="UserPromptSubmit", prompt="x")
    assert float((tmp_path / "etat" / "agentkit" / "taches" / "s1.repere").read_text()) > 0


def test_session_sans_interface_ignoree(tmp_path):
    ouverte(tmp_path)
    assert rappels(tmp_path, 14, env={"CLAUDE_CODE_ENTRYPOINT": "sdk-cli"}) == []


def carte(tmp_path, **entree):
    """Lance le hook sous Orca avec un faux `orca` ; rend ce que la carte a reçu (vide : rien posé)."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    trace = tmp_path / "orca.log"
    faux = bin_dir / "orca"
    faux.write_text(f'#!/bin/sh\necho "$@" >> "{trace}"\necho "{{}}"\n', encoding="utf-8")
    faux.chmod(0o755)
    env = {"ORCA_WORKTREE_ID": "w1", "PATH": f"{bin_dir}:/usr/bin:/bin", **entree.pop("env", {})}
    assert appel(tmp_path, env=env, **entree) == ""
    return trace.read_text(encoding="utf-8") if trace.exists() else ""


def test_orca_pose_le_compteur_seulement_quand_il_change(tmp_path):
    liste(tmp_path, [{"subject": "a", "status": "completed"}, {"subject": "b", "status": "pending"},
                     {"subject": "c", "status": "pending"}])
    assert "--comment [2/3] b" in carte(tmp_path, tool_name="TaskUpdate")
    avant = carte(tmp_path, tool_name="TaskUpdate")
    liste(tmp_path, [{"subject": "a", "status": "completed"}, {"subject": "b", "status": "in_progress"},
                     {"subject": "c", "status": "pending"}])
    assert carte(tmp_path, tool_name="TaskUpdate") == avant  # in_progress : même compteur, pas de nouvel appel


def test_orca_liste_finie(tmp_path):
    liste(tmp_path, [{"subject": "a", "status": "completed"}])
    assert "[1/1] terminé" in carte(tmp_path, tool_name="TaskUpdate")


def test_orca_lit_la_liste_par_son_id(tmp_path):
    liste(tmp_path, [{"subject": "a", "status": "pending"}], ident="mcp-x")
    trace = carte(tmp_path, tool_name="TaskCreate", env={"CLAUDE_CODE_TASK_LIST_ID": "mcp:x"})
    assert "[1/1]" in trace


def test_orca_pose_le_compteur_sur_la_carte(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    trace = tmp_path / "orca.log"
    faux = bin_dir / "orca"
    faux.write_text(f'#!/bin/sh\necho "$@" >> "{trace}"\necho "{{}}"\n', encoding="utf-8")
    faux.chmod(0o755)
    liste(tmp_path, [{"subject": "a", "status": "pending"}])
    env = {"ORCA_WORKTREE_ID": "w1", "PATH": f"{bin_dir}:/usr/bin:/bin"}
    assert appel(tmp_path, tool_name="TaskCreate", env=env) == ""
    assert "--comment [1/1] a" in trace.read_text(encoding="utf-8")


def test_reste_seulement_une_bloquee_le_compteur_le_dit(tmp_path):
    liste(tmp_path, [{"subject": "a", "status": "completed"}, {"subject": "b", "status": "pending",
                                                               "metadata": {"bloque": "2FA"}}])
    assert "[2/2]" in carte(tmp_path, tool_name="TaskUpdate")
    import importlib.util
    spec = importlib.util.spec_from_file_location("liste_native", HOOK.with_name("liste_native.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.compteur([{"status": "completed"}, {"status": "pending", "subject": "b", "metadata": {"bloque": "x"}}]) \
        == "[2/2] bloquée : b"


def test_liste_vide_sans_rien_annonce_silencieux(tmp_path):
    assert carte(tmp_path, tool_name="TaskUpdate") == ""


def test_le_rappel_demande_de_decouper_la_tache_en_cours(tmp_path):
    liste(tmp_path, [{"subject": "a", "status": "in_progress"}])
    for _ in range(11):
        appel(tmp_path)
    texte = contexte(appel(tmp_path))["additionalContext"]
    assert "sous-étapes" in texte and "3.1" in texte
