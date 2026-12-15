import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import portes

DEBUT, FIN = "<!-- portes:debut -->", "<!-- portes:fin -->"
CATALOGUE = [
    {"id": "skill interface", "type": "skill", "cible": "interface", "quand": "Page, écran ou maquette.", "consigne": "x", "sous_guides": []},
    {"id": "workflow deliver", "type": "workflow", "cible": "deliver", "quand": "3 fichiers.", "consigne": "y", "sous_guides": []},
    {"id": "skill test", "type": "skill", "cible": "test", "quand": "Tester une app | qui tourne.", "consigne": "z", "sous_guides": []},
]


@pytest.fixture
def fichiers(tmp_path):
    cat = tmp_path / "portes.json"
    cat.write_text(json.dumps(CATALOGUE))
    cible = tmp_path / "agents.md"
    cible.write_text(f"avant\n{DEBUT}\nvieux\n{FIN}\naprès\n")
    return cat, cible


def test_table_ne_contient_que_les_skills(fichiers):
    cat, cible = fichiers
    portes.ecrire(cat, cible)
    texte = cible.read_text()
    assert "| Besoin | Skill |" in texte
    assert "| Page, écran ou maquette. | `interface` |" in texte
    assert "deliver" not in texte and "vieux" not in texte
    assert texte.startswith("avant\n") and texte.endswith("après\n")


def test_barre_verticale_echappee_dans_la_table(fichiers):
    cat, cible = fichiers
    portes.ecrire(cat, cible)
    assert "Tester une app \\| qui tourne." in cible.read_text()


def test_verifier_echoue_si_perime_et_reussit_apres_ecriture(fichiers):
    cat, cible = fichiers
    assert portes.verifier(cat, cible) is False
    portes.ecrire(cat, cible)
    assert portes.verifier(cat, cible) is True


def test_sans_marqueurs_erreur_claire(fichiers):
    cat, cible = fichiers
    cible.write_text("rien ici\n")
    with pytest.raises(ValueError, match="marqueurs"):
        portes.ecrire(cat, cible)


def test_cli_verifier_code_de_sortie(fichiers):
    cat, cible = fichiers
    cmd = [sys.executable, str(Path(portes.__file__)), "--catalogue", str(cat), str(cible)]
    assert subprocess.run(cmd + ["--verifier"]).returncode == 1
    assert subprocess.run(cmd).returncode == 0
    assert subprocess.run(cmd + ["--verifier"]).returncode == 0


def test_catalogue_par_defaut_est_celui_du_plugin():
    assert portes.CATALOGUE == Path(portes.__file__).resolve().parent.parent / "portes.json"
    assert portes.CATALOGUE.is_file()


def test_la_table_sort_les_cibles_telles_que_le_catalogue_les_ecrit(fichiers):
    cat, cible = fichiers
    cat.write_text(json.dumps([{"id": "skill test", "type": "skill", "cible": "agentkit:test", "quand": "Tester.", "consigne": "z", "sous_guides": []}]))
    portes.ecrire(cat, cible)
    assert "| Tester. | `agentkit:test` |" in cible.read_text()


def test_table_du_catalogue_du_plugin_a_des_cibles_prefixees():
    lignes = portes.table(portes.CATALOGUE).splitlines()[2:]
    assert lignes and all(re.search(r"\| `agentkit:[a-z-]+` \|$", l) for l in lignes)
