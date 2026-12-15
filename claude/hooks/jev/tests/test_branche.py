import os

import pytest

from jev import branche
from jev.contexte import Contexte

WT = "/Users/test/orca/workspaces/proj/feat-proj-nas"


@pytest.fixture(autouse=True)
def canal_orca(monkeypatch):
    """Les tests existants décrivent la conduite sous Orca ; les autres canaux ont leur test plus bas."""
    for cle in [k for k in os.environ if k.startswith(("ORCA_", "T3CODE_"))]:
        monkeypatch.delenv(cle)
    monkeypatch.delenv("CLAUDE_CODE_ENTRYPOINT", raising=False)
    monkeypatch.delenv("TERM_PROGRAM", raising=False)
    monkeypatch.setenv("ORCA_CLI_COMMAND", "orca")


@pytest.fixture
def ctx(tmp_path):
    return Contexte(dossier=tmp_path)


def entree(commande, cwd=WT):
    return {"session_id": "s1", "hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": cwd,
            "tool_input": {"command": commande}}


def refus(sortie):
    assert sortie is not None, "le crochet aurait dû refuser"
    hso = sortie["hookSpecificOutput"]
    assert hso["permissionDecision"] == "deny"
    return hso["permissionDecisionReason"]


# --- la session scie la branche sur laquelle elle est assise : refus ---

def test_orca_rm_du_worktree_courant_refuse(ctx):
    cmd = (f"cd /Users/test/orca/proj && /Applications/Orca.app/Contents/Resources/bin/orca worktree rm "
           f"--worktree path:{WT} --json")
    raison = refus(branche.executer(entree(cmd), ctx))
    # nouvelle conduite (2026-12-11) : ne pas ranger, compte-rendu, carte en completed
    assert "--workspace-status completed" in raison
    assert "passe de nettoyage" in raison
    assert "en tout dernier" not in raison  # l'ancienne consigne a tué une session
    # le script n'est cité qu'après l'accord de l'utilisateur
    assert raison.index("c'est bon") < raison.index("ranger-worktree.sh")


def test_refus_inconnu_ne_pousse_pas_au_rangement_differe(ctx):
    raison = refus(branche.executer(entree("orca worktree rm --worktree name:feat-proj-nas"), ctx))
    assert "en tout dernier" not in raison
    assert "completed" in raison


def test_orca_rm_avec_egal_et_guillemets_refuse(ctx):
    refus(branche.executer(entree(f"orca worktree rm --worktree='path:{WT}/'"), ctx))


def test_orca_rm_active_refuse(ctx):
    refus(branche.executer(entree("orca worktree rm --worktree active --json"), ctx))


def test_git_worktree_remove_du_courant_refuse(ctx):
    refus(branche.executer(entree(f"git -C /Users/test/orca/proj worktree remove --force {WT}"), ctx))


def test_git_worktree_remove_relatif_refuse(ctx):
    refus(branche.executer(entree("git worktree remove ."), ctx))


def test_session_dans_un_sous_dossier_refuse(ctx):
    refus(branche.executer(entree(f"orca worktree rm --worktree path:{WT}", cwd=f"{WT}/src"), ctx))


# --- tout le reste passe ---

def test_autre_worktree_permis(ctx):
    autre = "/Users/test/orca/workspaces/proj/feat-autre"
    assert branche.executer(entree(f"orca worktree rm --worktree path:{autre}"), ctx) is None


def test_prefixe_commun_sans_etre_dedans_permis(ctx):
    assert branche.executer(entree(f"git worktree remove {WT}-bis"), ctx) is None


def test_script_differe_permis(ctx):
    assert branche.executer(entree(f"~/.local/share/agentkit/scripts/ranger-worktree.sh {WT}"), ctx) is None


def test_commande_sans_suppression_permise(ctx):
    assert branche.executer(entree("orca worktree list --json"), ctx) is None


def test_autre_outil_ignore(ctx):
    e = {**entree("orca worktree rm --worktree active"), "tool_name": "Read"}
    assert branche.executer(e, ctx) is None


def test_sans_cwd_ignore(ctx):
    assert branche.executer(entree("orca worktree rm --worktree active", cwd=""), ctx) is None


def test_orca_rm_par_id_avec_chemin_refuse(ctx):
    refus(branche.executer(entree(f"orca worktree rm --worktree id:c2f0::{WT}"), ctx))


def test_orca_rm_par_nom_refuse_et_demande_le_chemin(ctx):
    assert "path:" in refus(branche.executer(entree("orca worktree rm --worktree name:feat-proj-nas"), ctx))


def test_orca_rm_par_branche_courante_refuse(tmp_path, ctx):
    import subprocess
    subprocess.run(["git", "init", "-q", "-b", "feat/x", str(tmp_path / "wt")], check=True)
    refus(branche.executer(entree("orca worktree rm --worktree branch:feat/x", cwd=str(tmp_path / "wt")), ctx))


def test_orca_rm_par_autre_branche_permis(tmp_path, ctx):
    import subprocess
    subprocess.run(["git", "init", "-q", "-b", "feat/x", str(tmp_path / "wt")], check=True)
    assert branche.executer(entree("orca worktree rm --worktree branch:feat/y", cwd=str(tmp_path / "wt")), ctx) is None


def test_lien_symbolique_refuse(tmp_path, ctx):
    (tmp_path / "vrai").mkdir()
    (tmp_path / "lien").symlink_to(tmp_path / "vrai")
    refus(branche.executer(entree(f"git worktree remove {tmp_path / 'vrai'}", cwd=str(tmp_path / "lien")), ctx))


# --- la conduite suit le canal : pas de `orca worktree set` hors Orca ---

@pytest.mark.parametrize("env", [
    {"CLAUDE_CODE_ENTRYPOINT": "t3-code", "ORCA_CLI_COMMAND": "orca"},  # T3 lancé depuis un terminal Orca
    {"T3CODE_THREAD_ID": "th1"},
    {},
])
def test_conduite_sans_orca_hors_canal_orca(ctx, monkeypatch, env):
    monkeypatch.delenv("ORCA_CLI_COMMAND")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    for cmd in (f"git worktree remove {WT}", f"orca worktree rm --worktree path:{WT}",
                "orca worktree rm --worktree name:x"):
        raison = refus(branche.executer(entree(cmd), ctx))
        assert "orca worktree set" not in raison
        assert "Orca fermerait" not in raison
        assert "compte-rendu" in raison
        assert "bin/ide ranger" in raison
