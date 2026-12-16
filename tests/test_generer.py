"""tools/generer.py : le front matter du plugin (a-la-demande, si-chemin) ne part pas vers les autres CLI."""
import importlib.util
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("generer", RACINE / "tools" / "generer.py")
generer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generer)


def test_entete_plugin_retire_le_front_matter():
    entete, corps = generer.entete_plugin("---\na-la-demande: Quand\nsi-chemin: /srv/x\n---\n# Titre\ntexte\n")
    assert "a-la-demande: Quand" in entete and "si-chemin: /srv/x" in entete
    assert corps == "# Titre\ntexte\n"


def test_sans_front_matter_le_texte_est_rendu_tel_quel():
    assert generer.entete_plugin("# Titre\n---\nsuite\n") == ("", "# Titre\n---\nsuite\n")


def test_les_regles_envoyees_a_rulesync_n_ont_qu_un_front_matter_et_sans_regle_de_machine():
    with tempfile.TemporaryDirectory() as t:
        regles = generer.arbre_entree(Path(t)) / ".rulesync" / "rules"
        for f in regles.glob("*.md"):
            texte = f.read_text(encoding="utf-8")
            assert texte.count("\n---\n") == 1, f.name
            assert "a-la-demande:" not in texte and "si-chemin:" not in texte, f.name
        assert not (regles / "nas.md").exists()


def test_une_regle_a_si_chemin_n_est_pas_envoyee_aux_autres_cli(monkeypatch):
    with tempfile.TemporaryDirectory() as t:
        extras = Path(t) / "extras"
        (extras / "rules" / "commun").mkdir(parents=True)
        (extras / "rules" / "perso").mkdir()
        (extras / ".claude-plugin").mkdir()
        (extras / ".claude-plugin" / "plugin.json").write_text('{"name": "essai"}', encoding="utf-8")
        (extras / "rules" / "commun" / "poste.md").write_text("---\nsi-chemin: /srv/x\n---\n# poste\nSEUL_CE_POSTE\n", encoding="utf-8")
        (extras / "rules" / "commun" / "ok.md").write_text("---\na-la-demande: Quand\n---\n# ok\nTEXTE_OK\n", encoding="utf-8")
        monkeypatch.setattr(generer, "EXTRAS", extras)
        with tempfile.TemporaryDirectory() as e:
            regles = generer.arbre_entree(Path(e)) / ".rulesync" / "rules"
            assert not (regles / "poste.md").exists()
            assert "TEXTE_OK" in (regles / "ok.md").read_text(encoding="utf-8")
            assert "a-la-demande" not in (regles / "ok.md").read_text(encoding="utf-8")
