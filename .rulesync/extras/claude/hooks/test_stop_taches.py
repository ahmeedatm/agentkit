"""Tests du hook Stop de la liste de tâches native."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).with_name("stop-taches.py")


@pytest.fixture
def liste(tmp_path):
    def ecrire(taches, ident="s1"):
        d = tmp_path / "tasks" / ident
        d.mkdir(parents=True, exist_ok=True)
        for i, t in enumerate(taches, 1):
            (d / f"{i}.json").write_text(json.dumps({"id": str(i), **t}), encoding="utf-8")
    return ecrire


def lancer(tmp_path, entree, **env):
    r = subprocess.run([sys.executable, str(HOOK)], input=entree if isinstance(entree, str) else json.dumps(entree),
                       capture_output=True, text=True, env={"CLAUDE_CONFIG_DIR": str(tmp_path), "PATH": "", **env})
    assert r.returncode == 0
    return r.stdout.strip()


def test_bloque_et_liste_les_taches_ouvertes(tmp_path, liste):
    liste([{"subject": "A", "status": "completed"}, {"subject": "B", "status": "in_progress"},
           {"subject": "C", "status": "pending"}])
    sortie = json.loads(lancer(tmp_path, {"session_id": "s1"}))
    assert sortie["decision"] == "block"
    assert "#2 B" in sortie["reason"] and "#3 C" in sortie["reason"] and "A" not in sortie["reason"]


def test_passe_si_tout_est_fait_ou_bloque(tmp_path, liste):
    liste([{"subject": "A", "status": "completed"}, {"subject": "B", "status": "pending", "metadata": {"bloque": "2FA"}}])
    assert lancer(tmp_path, {"session_id": "s1"}) == ""


def test_lit_la_liste_de_t3_par_son_id(tmp_path, liste):
    liste([{"subject": "A", "status": "pending"}], ident="mcp-fil-1")
    assert lancer(tmp_path, {"session_id": "s1"}, CLAUDE_CODE_TASK_LIST_ID="mcp:fil:1")


def test_passe_si_stop_hook_active_sous_agent_ou_sans_liste(tmp_path, liste):
    liste([{"subject": "A", "status": "pending"}])
    assert lancer(tmp_path, {"session_id": "s1", "stop_hook_active": True}) == ""
    assert lancer(tmp_path, {"session_id": "s1", "agent_id": "a"}) == ""
    assert lancer(tmp_path, {"session_id": "autre"}) == ""
    assert lancer(tmp_path, "pas du json") == ""
