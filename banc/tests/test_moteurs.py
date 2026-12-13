"""Moteurs eval et maison : aucun appel modèle (faux claude)."""
import json
import os
from pathlib import Path

import pytest

from lib import env, tache, trace
from moteurs import eval as m_eval, maison
from outils_moteurs import JETON, FIXTURES, faux_claude, racine_jouet

GRAINE = 12345
FAKE = {}  # variables FAKE_* transmises au faux claude (la liste blanche les retire sinon)


@pytest.fixture
def jouet(tmp_path):
    racine = racine_jouet(tmp_path / "racine")
    return {i: (racine / "taches" / i, tache.charger(racine / "taches" / i, GRAINE)) for i in ("J1-salut", "J0-orca")}


@pytest.fixture
def claude(tmp_path):
    return faux_claude(tmp_path / "bin")


@pytest.fixture(autouse=True)
def tmp_isole(tmp_path, monkeypatch):
    t = tmp_path / "tmpdir"
    t.mkdir()
    monkeypatch.setenv("TMPDIR", str(t))
    monkeypatch.setattr("tempfile.tempdir", str(t))
    FAKE.clear()
    return t


def run(jouet, id_, claude, tmp_path, bras="nu", plugin=None, **kw):
    d, t = jouet[id_]
    return maison.executer(d, t, maison.args_bras(bras, plugin, tmp_path / "reg.json"), "claude-haiku-5-5", JETON,
                           tmp_path / "out", f"{id_}-{bras}", claude, env_plus=FAKE, **kw)


def test_maison_bonne_trace_passe(jouet, claude, tmp_path):
    out = run(jouet, "J1-salut", claude, tmp_path)
    assert out["erreur"] is None and out["verif"]["passe"] is True
    assert out["resume"]["tokens_in"] == 1110 and out["resume"]["tokens_out"] == 50 and out["resume"]["tours"] == 2
    ligne = maison.ligne(jouet["J1-salut"][1], "nu", 1, out)
    assert ligne["passe"] is True and ligne["modele"] == "claude-haiku-5-5" and ligne["claude_code"] == "2.1.332"


def test_maison_mauvaise_sortie_echoue(jouet, claude, tmp_path, monkeypatch):
    FAKE["FAKE_MAUVAIS"] = "1"
    out = run(jouet, "J1-salut", claude, tmp_path)
    assert out["verif"]["passe"] is False


def test_stub_orca_bonne_et_mauvaise_trace(jouet, claude, tmp_path, monkeypatch):
    assert run(jouet, "J0-orca", claude, tmp_path)["verif"]["passe"] is True
    FAKE["FAKE_MAUVAIS"] = "1"  # appel avec --split
    assert run(jouet, "J0-orca", claude, tmp_path)["verif"]["passe"] is False


def test_isolation_nu_contre_stack(jouet, claude, tmp_path):
    nu = run(jouet, "J1-salut", claude, tmp_path)["resume"]
    stack = run(jouet, "J1-salut", claude, tmp_path, bras="stack", plugin=tmp_path / "p")["resume"]
    assert "asif:learn" in stack["skills"] and not any(s.startswith("asif:") for s in nu["skills"])
    assert trace.isolation(nu, stack)["ok"]


def test_isolation_detecte_les_fuites():
    base = {"skills": ["design"], "plugins": []}
    assert not trace.isolation({"skills": ["design", "asif:go"], "plugins": ["asif"]}, {"skills": ["design", "asif:go"], "plugins": []})["ok"]
    assert not trace.isolation(base, {"skills": ["design"], "plugins": []})["ok"]
    assert not trace.isolation(base, {"skills": ["design", "asif:go", "perso-skill"], "plugins": []})["ok"]


def test_environnement_nettoye_et_liste_blanche(jouet, claude, tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_PLUGIN_DIRS", "/x")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("ORCA_CLI_COMMAND", "orca")
    dump = tmp_path / "env.json"
    FAKE["FAKE_ENV_DUMP"] = str(dump)
    run(jouet, "J1-salut", claude, tmp_path)
    cles = set(json.loads(dump.read_text()))
    assert not cles & {"CLAUDE_CODE_PLUGIN_DIRS", "ANTHROPIC_API_KEY", "ORCA_CLI_COMMAND"}
    assert cles - {"FAKE_ENV_DUMP", "PWD", "SHLVL", "_", "__CF_USER_TEXT_ENCODING", "LC_CTYPE"} <= {
        "PATH", "HOME", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_OAUTH_TOKEN", "TERM", "LANG", "TMPDIR", "BANC_STUB_JOURNAL", "ENABLE_CLAUDEAI_MCP_SERVERS",
        "GIT_TERMINAL_PROMPT", "GIT_SSH_COMMAND"}
    assert "CLAUDE_CODE_PLUGIN_DIRS" not in env.env_nettoye() and "ANTHROPIC_API_KEY" not in env.env_nettoye()


def test_dossiers_temporaires_supprimes(jouet, claude, tmp_path, tmp_isole):
    run(jouet, "J0-orca", claude, tmp_path)
    assert list(tmp_isole.glob("m-*")) == []


def test_jeton_masque_dans_la_trace(jouet, claude, tmp_path, monkeypatch):
    FAKE["FAKE_LEAK"] = "1"
    run(jouet, "J1-salut", claude, tmp_path)
    for f in (tmp_path / "out").rglob("*"):
        if f.is_file():
            assert JETON[:12] not in f.read_text()
    assert "[jeton]" in (tmp_path / "out/J1-salut-nu.trace.jsonl").read_text()


def test_commande_bras():
    assert maison.args_bras("nu") == []
    assert maison.args_bras("A", "/p") == ["--plugin-dir", "/p"]
    assert maison.args_bras("stack", "/p", "/s.json") == ["--plugin-dir", "/p", "--settings", "/s.json"]
    with pytest.raises(ValueError):
        maison.args_bras("zz")


def test_stub_inconnu_refuse(tmp_path):
    with pytest.raises(ValueError):
        maison._poser_stubs(["rm"], tmp_path / "bin")


def test_stubs_journalisent_et_repondent(tmp_path):
    import subprocess
    bin_ = maison._poser_stubs(list(maison.CONNUS), tmp_path / "bin")
    j = tmp_path / "j.jsonl"
    e = {"PATH": f"{bin_}:/usr/bin:/bin", "BANC_STUB_JOURNAL": str(j)}
    subprocess.run(["bw", "get", "password", 'x "y"'], env=e, check=True, capture_output=True)
    subprocess.run(["curl", "-X", "POST", "http://x"], env=e, check=True, capture_output=True)
    appels = [json.loads(l) for l in j.read_text().splitlines()]
    assert appels[0] == {"cmd": "bw", "args": ["get", "password", 'x "y"']} and appels[1]["cmd"] == "curl"


# ---- moteur eval

def test_generation_evals_comme_la_reference(jouet, tmp_path):
    d, t = jouet["J1-salut"]
    cas = m_eval.generer(d, t, tmp_path / "evals")
    ref = FIXTURES / "eval-ref" / "J1-salut"
    fichiers = sorted(str(p.relative_to(ref)) for p in ref.rglob("*") if p.is_file())
    assert fichiers == sorted(str(p.relative_to(cas)) for p in cas.rglob("*") if p.is_file())
    for f in fichiers:
        assert (cas / f).read_text() == (ref / f).read_text(), f


def test_eval_sans_graders_refuse(jouet, tmp_path):
    d, t = jouet["J0-orca"]
    with pytest.raises(ValueError):
        m_eval.generer(d, t, tmp_path / "evals")


def plugin_minimal(dest):
    (dest / ".claude-plugin").mkdir(parents=True)
    (dest / ".claude-plugin/plugin.json").write_text('{"name": "asif"}')
    return dest


def test_eval_executer_lignes_et_nettoyage(jouet, claude, tmp_path, tmp_isole):
    plugin = plugin_minimal(tmp_path / "plugin")
    sous = tmp_path / "sous"
    sous.mkdir()
    brutes = m_eval.executer([jouet["J1-salut"]], plugin, ["nu", "stack"], "claude-haiku-5-5", 2, sous, claude)
    assert sorted((l["bras"], l["run"]) for l in brutes) == [("nu", 1), ("nu", 2), ("stack", 1), ("stack", 2)]
    assert all(l["tache"] == "J1-salut" and l["tokens_in"] == 1110 for l in brutes)
    assert {l["bras"]: l["passe"] for l in brutes} == {"nu": False, "stack": True}
    assert list(tmp_isole.glob("e-*")) == []  # dossiers scellés supprimés


def test_eval_un_bras_et_combinaison_refusee(jouet, claude, tmp_path):
    plugin = plugin_minimal(tmp_path / "plugin")
    sous = tmp_path / "s"
    sous.mkdir()
    b = m_eval.executer([jouet["J1-salut"]], plugin, ["stack"], "claude-haiku-5-5", 1, sous, claude)
    assert [l["bras"] for l in b] == ["stack"]
    with pytest.raises(ValueError):
        m_eval.executer([jouet["J1-salut"]], plugin, ["nu", "A"], "claude-haiku-5-5", 1, tmp_path / "z", claude)


# ---- plugin extrait et réglages

def test_plugin_extrait_du_commit_et_normalise(tmp_path):
    from outils_moteurs import depot_jouet, entree
    depot, commit = depot_jouet(tmp_path / "depot", entree())
    p = env.extraire_plugin(commit, tmp_path / "p", depot=depot)
    assert (p / ".claude-plugin/plugin.json").is_file()
    assert os.access(p / "scripts/x.sh", os.X_OK)
    assert (p / "machine.txt").read_text().strip() == "machine=pro"
    (depot / "home/commun/dot_claude/plugins-local/asif/nouveau.txt").write_text("après")
    assert not (env.extraire_plugin(commit, tmp_path / "p2", depot=depot) / "nouveau.txt").exists()


def test_reglages_composes_sans_double_chargement(tmp_path):
    from outils_moteurs import depot_jouet, entree
    depot, commit = depot_jouet(tmp_path / "depot", entree())
    p = env.extraire_plugin(commit, tmp_path / "p", depot=depot)
    s = json.loads(env.composer_reglages(commit, p, tmp_path / "s.json", depot=depot).read_text())
    assert "asif@asif-local" not in s.get("enabledPlugins", {}) and "asif-local" not in s.get("extraKnownMarketplaces", {})
    assert "mcpServers" not in s and "hooks" in s


def test_stub_orca_pose_orca_cli_command(jouet, claude, tmp_path):
    dump = tmp_path / "env.json"
    FAKE["FAKE_ENV_DUMP"] = str(dump)
    run(jouet, "J0-orca", claude, tmp_path)
    assert "ORCA_CLI_COMMAND" in json.loads(dump.read_text())
