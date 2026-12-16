"""Tests unitaires pour agentkit-hook-bridge et sync_lib (sync-config-cli)."""
import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
LIB_DIR = RACINE / "claude/bin"
BRIDGE_PATH = RACINE / "claude/bin/agentkit-hook-bridge"

sys.path.insert(0, str(LIB_DIR))
import sync_lib  # noqa: E402


def charger_bridge():
    loader = importlib.machinery.SourceFileLoader("agentkit_hook_bridge", str(BRIDGE_PATH))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


bridge = charger_bridge()


def test_map_agy_tool_run_command():
    name, inp = bridge.map_agy_tool("run_command", {"CommandLine": "git push --force", "WaitMsBeforeAsync": 500})
    assert name == "Bash"
    assert inp["command"] == "git push --force"
    assert inp["run_in_background"] is True


def test_map_agy_tool_edit_et_multiedit():
    name, inp = bridge.map_agy_tool("edit_file", {"Path": "/tmp/a.py", "Target": "old", "Replacement": "new"})
    assert name == "Edit"
    assert inp == {"file_path": "/tmp/a.py", "old_string": "old", "new_string": "new"}

    name2, inp2 = bridge.map_agy_tool(
        "edit_file", {"Path": "/tmp/a.py", "Edits": [{"Target": "x", "Replacement": "y"}]}
    )
    assert name2 == "MultiEdit"
    assert inp2 == {"file_path": "/tmp/a.py", "edits": [{"old_string": "x", "new_string": "y"}]}


def test_map_opencode_tool_bash_et_edit():
    name, inp = bridge.map_opencode_tool("bash", {"command": "pytest"})
    assert name == "Bash"
    assert inp["command"] == "pytest"

    name2, inp2 = bridge.map_opencode_tool("edit", {"filePath": "/tmp/x.py", "oldString": "a", "newString": "b"})
    assert name2 == "Edit"
    assert inp2["file_path"] == "/tmp/x.py"
    assert inp2["old_string"] == "a"
    assert inp2["new_string"] == "b"


def test_bridge_bloque_git_push_force_sur_agy_et_opencode(tmp_path):
    guard_bash = RACINE / "claude/hooks/guard-bash.py"
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "version": 1,
        "hooks": [{
            "plugin": "agentkit",
            "plugin_root": str(guard_bash.parent.parent),
            "event": "PreToolUse",
            "matcher": "Bash",
            "command": f'python3 "{guard_bash}"',
            "timeout": 5,
        }],
    }), encoding="utf-8")

    # agy : deny
    res_agy = bridge.execute("agy", "PreToolUse", manifest, {
        "conversationId": "c1",
        "cwd": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "git push --force origin feat"}},
    })
    assert res_agy["decision"] == "deny"
    assert "force-with-lease" in res_agy["reason"]

    # opencode : deny
    res_oc = bridge.execute("opencode", "PreToolUse", manifest, {
        "sessionID": "s1",
        "cwd": str(tmp_path),
        "tool": "bash",
        "args": {"command": "git push --force origin feat"},
    })
    assert res_oc["decision"] == "deny"
    assert "force-with-lease" in res_oc["reason"]

    # commande sûre : rien bloqué
    ok = bridge.execute("agy", "PreToolUse", manifest, {
        "conversationId": "c1",
        "cwd": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}},
    })
    assert ok == {}


def test_bridge_preinvocation_debounce_et_posttool_pending(tmp_path):
    hook_script = tmp_path / "echo_ctx.py"
    hook_script.write_text(
        'import json, sys; d = json.load(sys.stdin); '
        'ev = d["hook_event_name"]; '
        'print(json.dumps({"hookSpecificOutput": {"hookEventName": ev, "additionalContext": f"note-{ev}"}}))',
        encoding="utf-8",
    )
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({
        "version": 1,
        "hooks": [
            {"plugin": "t", "plugin_root": str(tmp_path), "event": "UserPromptSubmit", "matcher": "*",
             "command": f'python3 "{hook_script}"', "timeout": 5},
            {"plugin": "t", "plugin_root": str(tmp_path), "event": "PostToolUse", "matcher": "*",
             "command": f'python3 "{hook_script}"', "timeout": 5},
        ],
    }), encoding="utf-8")

    # invocationNum == 0 : exécute UserPromptSubmit
    r0 = bridge.execute("agy", "UserPromptSubmit", manifest, {
        "conversationId": "conv1", "artifactDirectoryPath": str(tmp_path),
        "invocationNum": 0, "lastUserInput": "salut", "cwd": str(tmp_path),
    })
    assert r0["injectSteps"][0]["systemMessage"]["systemMessage"] == "note-UserPromptSubmit"

    # PostToolUse sauvegarde la note pour le prochain PreInvocation
    rp = bridge.execute("agy", "PostToolUse", manifest, {
        "conversationId": "conv1", "artifactDirectoryPath": str(tmp_path),
        "toolCall": {"name": "run_command", "args": {"CommandLine": "ls"}}, "cwd": str(tmp_path),
    })
    assert rp == {}

    # invocationNum == 1 : ne relance pas UserPromptSubmit, mais vide la note PostToolUse
    r1 = bridge.execute("agy", "UserPromptSubmit", manifest, {
        "conversationId": "conv1", "artifactDirectoryPath": str(tmp_path),
        "invocationNum": 1, "lastUserInput": "salut", "cwd": str(tmp_path),
    })
    assert r1["injectSteps"][0]["systemMessage"]["systemMessage"] == "note-PostToolUse"

    # invocationNum == 2 : plus rien en attente
    r2 = bridge.execute("agy", "UserPromptSubmit", manifest, {
        "conversationId": "conv1", "artifactDirectoryPath": str(tmp_path),
        "invocationNum": 2, "lastUserInput": "salut", "cwd": str(tmp_path),
    })
    assert r2 == {}


def test_staging_multi_plugins_collision_et_plugin_root(tmp_path):
    claude_dir = tmp_path / ".claude"
    p_agentkit = claude_dir / "plugins-local/agentkit"
    p_qa = tmp_path / "qa-plugin"
    (p_agentkit / "rules/commun").mkdir(parents=True)
    (p_agentkit / "skills/retro").mkdir(parents=True)
    (p_agentkit / "agents").mkdir(parents=True)
    (p_qa / "skills/retro").mkdir(parents=True)
    (p_qa / "agents").mkdir(parents=True)

    (p_agentkit / "rules/commun/style.md").write_text("# Style\nConcis.\n", encoding="utf-8")
    (p_agentkit / "skills/retro/SKILL.md").write_text(
        "---\nname: retro\ndescription: Retro agentkit\n---\nVoir ${CLAUDE_PLUGIN_ROOT}/scripts/x.sh\n", encoding="utf-8"
    )
    (p_qa / "skills/retro/SKILL.md").write_text(
        "---\nname: retro\ndescription: Retro qa\n---\nVoir ${CLAUDE_PLUGIN_ROOT}/regles/r.md\n", encoding="utf-8"
    )
    (p_agentkit / "agents/scout.md").write_text(
        "---\nname: scout\ndescription: Cherche\ntools: Read, Grep\n---\nCherche.\n", encoding="utf-8"
    )
    (p_qa / "agents/relecteur.md").write_text(
        "---\nname: relecteur\ndescription: Relit QA\ntools: Read, Bash\n---\nRelis.\n", encoding="utf-8"
    )

    src = tmp_path / "staging"
    journal = []
    compte = sync_lib.construire_staging_rulesync(
        src, claude_dir, [("agentkit", p_agentkit), ("qa", p_qa)], None, False, journal
    )
    assert compte["skills"] == 2
    assert compte["agents"] == 2
    assert (src / ".rulesync/skills/retro/SKILL.md").is_file()
    assert (src / ".rulesync/skills/qa-retro/SKILL.md").is_file()
    assert str(p_qa) in (src / ".rulesync/skills/qa-retro/SKILL.md").read_text(encoding="utf-8")
    assert "${CLAUDE_PLUGIN_ROOT}" not in (src / ".rulesync/skills/retro/SKILL.md").read_text(encoding="utf-8")


def test_indenter_listes_yaml():
    brut = "---\nname: test\npermissions:\n- lire\n- ecrire\n---\n# Corps\n- pas touche\n"
    res = sync_lib.indenter_listes_yaml(brut)
    assert "permissions:\n  - lire\n  - ecrire\n" in res
    assert "# Corps\n- pas touche\n" in res


def test_map_agy_write_append_devient_edit_ajout():
    name, inp = bridge.map_agy_tool("write_file", {"Path": "/tmp/t.py", "Content": "assert True\n", "Append": True})
    assert name == "Edit"
    assert inp == {"file_path": "/tmp/t.py", "old_string": "", "new_string": "assert True\n"}


def test_contient_secret_iban_pem_et_factice():
    assert sync_lib.contient_secret("IBAN : FR76 3000 6000 0112 3456 7890")
    assert sync_lib.contient_secret("-----BEGIN OPENSSH PRIVATE KEY-----")
    assert not sync_lib.contient_secret('token = "xxxx-xxxx-xxxx"')
    assert not sync_lib.contient_secret('TOKEN="$GITLAB_TOKEN"')


def test_agent_nom_traverse_refuse(tmp_path):
    claude_dir = tmp_path / ".claude"
    p = claude_dir / "plugins-local/agentkit"
    (p / "agents").mkdir(parents=True)
    (p / "agents/bad.md").write_text("---\nname: ../../evil\ndescription: x\n---\nbody\n", encoding="utf-8")
    src = tmp_path / "staging"
    journal = []
    compte = sync_lib.construire_staging_rulesync(src, claude_dir, [("agentkit", p)], None, False, journal)
    assert compte["agents"] == 0
    assert any("nom invalide" in j for j in journal)


def test_convertir_imports_secret_jamais_recommande(tmp_path):
    claude_dir = tmp_path / ".claude"
    vault = tmp_path / "vault"
    vault.mkdir()
    note = vault / "banque.md"
    note.write_text("FR76 3000 6000 0112 3456 7890\n", encoding="utf-8")
    journal = []
    res = sync_lib.convertir_imports(f"@{note}\n", claude_dir, vault, True, journal)
    assert "À lire en entier" not in res
    assert any("secret possible" in j for j in journal)


def test_manifeste_hooks_ignore_jev_modele_et_garde_plugin_root(tmp_path):
    claude_dir = tmp_path / ".claude"
    p = claude_dir / "plugins-local/agentkit"
    (p / "hooks").mkdir(parents=True)
    (p / "hooks/hooks.json").write_text(json.dumps({
        "hooks": {
            "SessionStart": [{"hooks": [{"type": "command", "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/contexte.py" --morceau 0'}]}],
            "PreToolUse": [
                {"matcher": "Agent|Task", "hooks": [{"type": "command", "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/jev" modele'}]},
                {"matcher": "Bash", "hooks": [{"type": "command", "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/guard-bash.py"', "timeout": 60}]},
            ],
        }
    }), encoding="utf-8")
    m = sync_lib.construire_manifeste_hooks(claude_dir, [("agentkit", p)])
    cmds = [h["command"] for h in m["hooks"]]
    assert not any("modele" in c for c in cmds)
    assert any("--perso-seul" in c for c in cmds)
    assert any("${CLAUDE_PLUGIN_ROOT}" in c for c in cmds)


def test_strip_jsonc_et_fusion_refuse_invalide(tmp_path):
    cli_loader = importlib.machinery.SourceFileLoader(
        "sync_cli_mod", str(RACINE / "claude/bin/installer.py")
    )
    spec = importlib.util.spec_from_loader(cli_loader.name, cli_loader)
    cli = importlib.util.module_from_spec(spec)
    cli_loader.exec_module(cli)

    brut = '{\n  // commentaire\n  "msg": "a, }", /* bloc */\n  "arr": [1, 2,],\n}\n'
    parsed = json.loads(cli.strip_jsonc(brut))
    assert parsed == {"msg": "a, }", "arr": [1, 2]}

    bad = tmp_path / "opencode.jsonc"
    bad.write_text("{invalide", encoding="utf-8")
    journal = []
    assert cli.fusionner_opencode_jsonc(bad, ["a.md"], [], journal) is False
    assert bad.read_text(encoding="utf-8") == "{invalide"

    hjson = cli.hooks_json_agy("/usr/local/bin/agentkit-hook-bridge", {"hooks": [{"event": "PreToolUse", "timeout": 60}]})
    assert hjson["agentkit-bridge"]["PreToolUse"][0]["hooks"][0]["timeout"] == 70


def _charger_installeur():
    loader = importlib.machinery.SourceFileLoader("installeur_nom", str(RACINE / "claude/bin/installer.py"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_chemin_stable_agentkit_et_lien_de_l_ancien_nom(tmp_path, monkeypatch):
    """~/.local/share/agentkit pointe sur le plugin ; l'ancien nom ~/.local/share/asif devient un lien vers agentkit,
    sans jamais écraser un vrai dossier."""
    cli = _charger_installeur()
    partage = tmp_path / ".local" / "share"
    partage.mkdir(parents=True)
    racine = tmp_path / "cache" / "agentkit" / "abc"
    racine.mkdir(parents=True)
    monkeypatch.setattr(cli, "STABLE", partage / "agentkit")
    monkeypatch.setattr(cli, "ANCIEN_NOM", partage / "asif")

    (partage / "asif").symlink_to(racine)   # état d'une machine avant la migration : lien vers l'ancien cache
    journal = []
    cli.poser_chemin_stable(racine, False, journal)
    assert (partage / "agentkit").resolve() == racine.resolve()
    assert (partage / "asif").is_symlink() and (partage / "asif").readlink() == Path("agentkit")
    assert (partage / "asif").resolve() == racine.resolve()

    cli.poser_chemin_stable(racine, False, [])   # idempotent
    assert (partage / "asif").readlink() == Path("agentkit")

    (partage / "asif").unlink()
    (partage / "asif").mkdir()
    (partage / "asif" / "garde.txt").write_text("à moi", encoding="utf-8")
    cli.poser_chemin_stable(racine, False, [])
    assert (partage / "asif" / "garde.txt").read_text(encoding="utf-8") == "à moi"   # vrai dossier : intact


def test_ancien_plugin_agy_retire(tmp_path):
    """`claude-asif` (ancien nom du plugin agy) disparaît : ses hooks visent un pont qui n'existe plus."""
    cli = _charger_installeur()
    plugins = tmp_path / "plugins"
    ancien = plugins / cli.ANCIEN_PLUGIN_AGY
    ancien.mkdir(parents=True)
    (ancien / "hooks.json").write_text("{}", encoding="utf-8")
    journal = []
    cli._retirer_ancien_plugin_agy(ancien, "moi", True, journal)
    assert not ancien.exists()
    assert cli.PLUGIN_AGY == "claude-agentkit"
    cli._retirer_ancien_plugin_agy(ancien, "moi", True, journal)   # idempotent
    assert len(journal) == 1


def test_ancienne_variable_vault_lue_en_repli(monkeypatch):
    monkeypatch.delenv("AGENTKIT_VAULT", raising=False)
    monkeypatch.setenv("ASIF_VAULT", "/tmp/ancien-vault")
    assert str(_charger_installeur().VAULT) == "/tmp/ancien-vault"
    monkeypatch.setenv("AGENTKIT_VAULT", "/tmp/nouveau-vault")
    assert str(_charger_installeur().VAULT) == "/tmp/nouveau-vault"


def test_ancienne_variable_hote_boulot_lue_en_repli(monkeypatch):
    chemin = RACINE / "claude/hooks/contexte.py"

    def charger():
        loader = importlib.machinery.SourceFileLoader("contexte_repli", str(chemin))
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(mod)
        return mod

    monkeypatch.delenv("AGENTKIT_HOTE_BOULOT", raising=False)
    monkeypatch.setenv("ASIF_HOTE_BOULOT", "gitlab.ancien.test")
    assert charger().HOTE_BOULOT == "gitlab.ancien.test"
    monkeypatch.setenv("AGENTKIT_HOTE_BOULOT", "gitlab.nouveau.test")
    assert charger().HOTE_BOULOT == "gitlab.nouveau.test"


def test_etat_asif_reverse_dans_etat_agentkit(tmp_path):
    """installer-lance.sh vide l'ancien dossier d'état dans le nouveau : rien d'écrasé, les journaux gardent les deux contenus."""
    import subprocess
    etat = tmp_path / "state"
    (etat / "asif" / "taches").mkdir(parents=True)
    (etat / "asif" / "journal-skills.md").write_text("ancien", encoding="utf-8")
    (etat / "asif" / "taches" / "libre").write_text("", encoding="utf-8")
    (etat / "agentkit").mkdir()
    (etat / "agentkit" / "journal-skills.md").write_text("nouveau", encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "XDG_STATE_HOME": str(etat)}
    subprocess.run(["bash", str(RACINE / "claude/bin/installer-lance.sh")], env=env, check=True)
    assert not (etat / "asif").exists()
    assert (etat / "agentkit" / "taches" / "libre").is_file()
    assert (etat / "agentkit" / "journal-skills.md").read_text(encoding="utf-8") == "nouveauancien"   # journal : lignes de l'ancien ajoutées
