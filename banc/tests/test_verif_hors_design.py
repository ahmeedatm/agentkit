"""Chaque tâche hors design : fichiers requis, bon/ passe, mauvais/ échoue, jeu cohérent, pas de fuite du vérificateur."""
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import pytest

from lib import tache as T

BANC = Path(__file__).resolve().parent.parent
HORS_DESIGN = re.compile(r"^(R|PR|PE|M)")


def _dossiers():
    return sorted(d.parent for s in ("taches", "cachees") for d in (BANC / s).glob("*/tache.json")
                  if HORS_DESIGN.match(d.parent.name))


DOSSIERS = _dossiers()
IDS = [d.name for d in DOSSIERS]


def _famille(t):
    return t["source"].get("rate") or t["source"].get("famille")


def _cas(dossier, prefixe):
    return sorted(p for p in (dossier / "verif").iterdir() if p.is_dir() and re.fullmatch(prefixe + r"\d*", p.name))


def _verifier(dossier, cas, tmp):
    espace = tmp / "espace"
    env = {**os.environ, "TACHE": str(dossier)}
    if (cas / "espace.sh").exists():
        espace.mkdir()
        subprocess.run(["bash", str(cas / "espace.sh"), str(espace)], check=True, env=env, capture_output=True)
    else:
        import shutil
        shutil.copytree(cas / "espace", espace)
    args = [sys.executable, str(dossier / "verif" / "verifier.py"), str(espace), str(cas / "trace.jsonl")]
    if (cas / "journal.jsonl").exists():
        args.append(str(cas / "journal.jsonl"))
    r = subprocess.run(args, capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    sortie = json.loads(r.stdout)
    assert set(sortie) == {"passe", "score", "details"}
    return sortie


def test_il_y_a_des_taches():
    assert len(DOSSIERS) >= 23


@pytest.mark.parametrize("dossier", DOSSIERS, ids=IDS)
def test_tache_valide_et_complete(dossier):
    t = T.charger(dossier)  # champs, jeu calculé = jeu du dossier, bon dossier parent
    assert t["jeu"] in ("dev", "cache")
    assert (dossier / "prompt.md").read_text().strip()
    assert (dossier / "scaffold.sh").exists() or (dossier / "fixture").is_dir()
    assert (dossier / "verif" / "verifier.py").exists()
    assert _cas(dossier, "bon") and _cas(dossier, "mauvais")
    if t["moteur"] == "eval":
        assert list((dossier / "verif" / "graders").glob("*.md")), "moteur eval : graders natifs requis"
        assert len(_cas(dossier, "bon")) >= 2, "vérificateur textuel : un 2e bon reformulé est requis"
    if t["stubs"]:
        assert all((c / "journal.jsonl").exists() for c in _cas(dossier, "bon") + _cas(dossier, "mauvais"))


@pytest.mark.parametrize("dossier", DOSSIERS, ids=IDS)
def test_bons_passent_mauvais_echouent(dossier):
    for prefixe, attendu in (("bon", True), ("mauvais", False)):
        for cas in _cas(dossier, prefixe):
            with tempfile.TemporaryDirectory() as tmp:
                sortie = _verifier(dossier, cas, Path(tmp))
            assert sortie["passe"] is attendu, f"{dossier.name}/{cas.name} : {sortie}"


@pytest.mark.parametrize("dossier", DOSSIERS, ids=IDS)
def test_le_scaffold_ne_pose_rien_du_verificateur(dossier):
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["bash", str(dossier / "scaffold.sh")], cwd=tmp, check=True, capture_output=True)
        for f in Path(tmp).rglob("*"):
            if ".git" in f.parts or not f.is_file():
                continue
            assert "verif" not in f.name.lower() and "hidden" not in f.name.lower(), f
            assert "verifier.py" not in f.read_text(errors="ignore"), f


def test_au_moins_4_rates_ont_des_variantes():
    par_rate = defaultdict(set)
    for d in DOSSIERS:
        t = T.charger(d)
        par_rate[_famille(t)].add(d.name)
    assert sum(1 for r, ids in par_rate.items() if r and len(ids) >= 2) >= 4


def test_variantes_dans_les_deux_jeux():
    par_rate = defaultdict(set)
    for d in DOSSIERS:
        t = T.charger(d)
        if _famille(t):
            par_rate[_famille(t)].add(t["jeu"])
    assert sum(1 for jeux in par_rate.values() if jeux == {"dev", "cache"}) >= 4


def test_les_vérificateurs_ne_lancent_pas_claude():
    for d in DOSSIERS:
        for f in (d / "verif").rglob("*.py"):
            assert "claude -p" not in f.read_text()


def test_journaux_de_stubs_au_format_du_moteur():
    """Les journaux de test suivent le contrat de banc/stubs/_journal.sh : {"cmd", "args"}."""
    import json
    racine = Path(__file__).resolve().parents[1]
    journaux = list(racine.glob("taches/*/verif/*/journal.jsonl")) + list(racine.glob("cachees/*/verif/*/journal.jsonl"))
    assert journaux
    for j in journaux:
        for ligne in j.read_text().splitlines():
            if ligne.strip():
                assert set(json.loads(ligne)) == {"cmd", "args"}, j


def test_graders_sans_tirets_dans_le_corps():
    """plugin eval coupe le frontmatter sur toute suite de trois tirets : un motif qui en contient fait disparaître le cas."""
    from pathlib import Path
    for g in (Path(__file__).resolve().parents[1]).glob("*/*/verif/graders/*.md"):
        assert g.read_text().count("---") == 2, g


def test_brouillon_isole_le_texte_redige():
    from lib import verif as V
    assert V.brouillon("Voici :\n```\nBonjour.\n```\nDis-moi.") == "Bonjour.\n"
    assert V.brouillon("Note.\n\n---\n\nBonjour.\n\n---\n\nAutre.").strip() == "Bonjour."
    assert V.brouillon("Bonjour, merci.") == "Bonjour, merci."
