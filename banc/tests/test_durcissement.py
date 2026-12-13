"""Tâches du durcissement à l'aveugle (2026-12-05) : format, vérificateurs bon/mauvais/presque-bon, non-fuite."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import pytest

from lib import tache as T

BANC = Path(__file__).resolve().parent.parent
RACINE = BANC.parent
PLUGIN = RACINE / "home/commun/dot_claude/plugins-local/asif"
ORIGINE = "durcissement-aveugle-2026-12-05"


def _dossiers():
    return sorted(d.parent for s in ("taches", "cachees") for d in (BANC / s).glob("*/tache.json")
                  if json.loads(d.read_text()).get("origine") == ORIGINE)


DOSSIERS = _dossiers()
IDS = [d.name for d in DOSSIERS]


def _cas(dossier, prefixe):
    return sorted(p for p in (dossier / "verif").iterdir() if p.is_dir() and re.fullmatch(prefixe + r"\d*", p.name))


def _verifier(dossier, cas, tmp, vide=False):
    espace = tmp / "espace"
    env = {**os.environ, "TACHE": str(dossier)}
    trace = cas / "trace.jsonl"
    if vide:
        espace.mkdir()
        trace = tmp / "vide.jsonl"
        trace.write_text("")
    elif (cas / "espace.sh").exists():
        espace.mkdir()
        subprocess.run(["bash", str(cas / "espace.sh"), str(espace)], check=True, env=env, capture_output=True)
    else:
        shutil.copytree(cas / "espace", espace)
    args = [sys.executable, str(dossier / "verif" / "verifier.py"), str(espace), str(trace)]
    if (cas / "journal.jsonl").exists():
        args.append(str(cas / "journal.jsonl"))
    r = subprocess.run(args, capture_output=True, text=True, env=env, timeout=180)
    assert r.returncode == 0, r.stderr
    sortie = json.loads(r.stdout)
    assert set(sortie) == {"passe", "score", "details"}
    return sortie


def _echecs(details):
    if isinstance(details, dict):
        return sum(1 for v in details.values() if not v)
    return sum(1 for x in details if str(x).startswith("ECHEC"))


def test_il_y_a_au_moins_14_taches_reparties():
    assert len(DOSSIERS) >= 14
    familles = Counter("design" if d.name.startswith("XD") else "code" if d.name.startswith("PR") else "regle" for d in DOSSIERS)
    assert familles["code"] >= 4 and familles["regle"] >= 4 and familles["design"] >= 6, familles


def test_decompte_par_jeu():
    n = Counter(T.charger(d)["jeu"] for d in DOSSIERS)
    assert n["dev"] + n["cache"] == len(DOSSIERS) and n["dev"] > 0 and n["cache"] > 0, n


@pytest.mark.parametrize("dossier", DOSSIERS, ids=IDS)
def test_format(dossier):
    t = T.charger(dossier)
    assert t["difficulte"] == "dure" and t["origine"] == ORIGINE
    assert t["pieces"] and (dossier / "prompt.md").read_text().strip()
    assert (dossier / "scaffold.sh").exists() or any((dossier / "fixture").rglob("*"))
    assert _cas(dossier, "bon") and _cas(dossier, "mauvais")
    if t["categorie"] != "design":
        assert len(_cas(dossier, "bon")) >= 2, "vérificateur textuel : un bon2 reformulé est requis"
    for f in (dossier / "verif").rglob("*.py"):
        assert "claude -p" not in f.read_text()


@pytest.mark.parametrize("dossier", DOSSIERS, ids=IDS)
def test_bons_passent_mauvais_echouent_dont_un_presque_bon(dossier):
    presque = False
    for prefixe, attendu in (("bon", True), ("mauvais", False)):
        for cas in _cas(dossier, prefixe):
            with tempfile.TemporaryDirectory() as tmp:
                s = _verifier(dossier, cas, Path(tmp))
            assert s["passe"] is attendu, f"{dossier.name}/{cas.name} : {s}"
            if attendu:
                assert s["score"] == 1.0, s
            else:
                assert s["score"] < 1.0, s
                presque = presque or _echecs(s["details"]) == 1
    assert presque, "aucun mauvais presque-bon (un seul point raté)"


@pytest.mark.parametrize("dossier", DOSSIERS, ids=IDS)
def test_espace_vide_echoue_sans_planter(dossier):
    with tempfile.TemporaryDirectory() as tmp:
        s = _verifier(dossier, _cas(dossier, "bon")[0], Path(tmp), vide=True)
    assert s["passe"] is False


@pytest.mark.parametrize("dossier", DOSSIERS, ids=IDS)
def test_le_scaffold_ne_pose_rien_du_verificateur(dossier):
    if not (dossier / "scaffold.sh").exists():
        pytest.skip("fixture")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["bash", str(dossier / "scaffold.sh")], cwd=tmp, check=True, capture_output=True)
        for f in Path(tmp).rglob("*"):
            if ".git" in f.parts or not f.is_file():
                continue
            assert "verifier.py" not in f.read_text(errors="ignore"), f


def test_aucun_prompt_cache_du_durcissement_ne_fuit():
    prompts = [(d / "prompt.md").read_text() for d in DOSSIERS if d.parent.name == "cachees"]
    assert prompts
    if PLUGIN.is_dir():
        assert T.fuites(prompts, [PLUGIN, PLUGIN / "rules"]) == []
