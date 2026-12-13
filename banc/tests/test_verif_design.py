"""Tâches de design (D*) : tache.json valide, jeu cohérent, vérificateurs testés contre bon/ et mauvais/."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lib import design, png, tache

BANC = Path(__file__).resolve().parent.parent
RACINE = BANC.parent
PLUGIN = RACINE / "home/commun/dot_claude/plugins-local/asif"
IDS = [
    "D12-boulangerie", "D12-plantes", "D12-jazz", "D12-padel", "D12-tatouage", "D12-lecture",
    "D11-pantry", "D11-budget", "D18-fond-sobre", "D05-variantes-toute-app", "D04-refonte-sans-perte",
    "D17-portage-fidele", "D03-widget-adaptatif", "D09-palette-extraite", "D10-cadre-sans-texte",
    "D06-maquettes-visibles", "D01v-accueil-directions",
]


def dossiers():
    out = []
    for sous in ("taches", "cachees"):
        out += [d for d in sorted((BANC / sous).glob("D*")) if (d / "tache.json").is_file()]
    return out


def chrome_present():
    import rendre
    try:
        rendre.chrome()
        return True
    except rendre.ChromeIntrouvable:
        return False


ID_DOSSIER = {d.name: d for d in dossiers()}
DETERMINISTES = [i for i in IDS if i in ID_DOSSIER and json.loads((ID_DOSSIER[i] / "tache.json").read_text())["verif"] in ("deterministe", "les-deux")]


def lancer(dossier, espace, trace, journal=None):
    cmd = [sys.executable, str(dossier / "verif/verifier.py"), str(espace), str(trace)] + ([str(journal)] if journal else [])
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def preparer(dossier, genre, tmp):
    """Copie verif/<genre>/espace dans tmp ; rend (espace, trace, journal|None) (journal.tpl : @ESPACE@ remplacé)."""
    espace = tmp / genre / "espace"
    shutil.copytree(dossier / "verif" / genre / "espace", espace)
    tpl = dossier / "verif" / genre / "journal.tpl"
    journal = None
    if tpl.is_file():
        journal = tmp / genre / "journal.jsonl"
        journal.write_text(tpl.read_text().replace("@ESPACE@", str(espace)))
    return espace, dossier / "verif" / genre / "trace.jsonl", journal


def test_les_17_taches_existent_au_bon_endroit():
    assert sorted(ID_DOSSIER) == sorted(IDS)
    attendu = {i: ("cachees" if tache.jeu(i) == "cache" else "taches") for i in IDS}
    assert {i: ID_DOSSIER[i].parent.name for i in IDS} == attendu


def test_d12_les_6_briefs_sont_repartis_par_le_hash():
    jeux = {tache.jeu(i) for i in IDS if i.startswith("D12-")}
    assert jeux == {"dev", "cache"}, "le hash doit laisser des variantes dans les deux jeux"


@pytest.mark.parametrize("id_", IDS)
def test_tache_valide_et_complete(id_):
    d = ID_DOSSIER[id_]
    t = tache.charger(d)
    assert t["categorie"] == "design" and t["moteur"] == "maison"
    assert t["jeu"] == tache.jeu(id_)
    assert t["pieces"] and set(t["pieces"]) & {"front-design", "taste", "interface"}
    assert (d / "prompt.md").read_text().strip()
    assert any((d / "fixture").rglob("*")), "fixture vide"
    if t["verif"] in ("juge", "les-deux"):
        assert (d / "rubrique.md").read_text().strip()
    if t["verif"] in ("deterministe", "les-deux"):
        assert (d / "verif/verifier.py").is_file()
        for genre in ("bon", "mauvais"):
            assert (d / "verif" / genre / "espace").is_dir() and (d / "verif" / genre / "trace.jsonl").is_file()
    assert ("orca" in t["stubs"]) == (id_ == "D06-maquettes-visibles")


@pytest.mark.parametrize("id_", IDS)
def test_la_fixture_ne_contient_pas_le_verificateur(id_):
    for f in (ID_DOSSIER[id_] / "fixture").rglob("*"):
        if f.is_file() and f.suffix in (".md", ".html", ".js", ".css", ".json", ".py", ".svg"):
            t = f.read_text(errors="replace")
            assert "verifier.py" not in t and "mauvais/" not in t, f


@pytest.mark.parametrize("id_", DETERMINISTES)
def test_verificateur_bon_passe_mauvais_echoue(id_, tmp_path):
    d = ID_DOSSIER[id_]
    if id_.startswith("D03") and not chrome_present():
        pytest.skip("Chrome absent")
    bon = lancer(d, *preparer(d, "bon", tmp_path))
    assert bon["passe"] is True and bon["score"] == 1.0, bon["details"]
    mauvais = lancer(d, *preparer(d, "mauvais", tmp_path))
    assert mauvais["passe"] is False and mauvais["score"] < 1.0, mauvais["details"]
    assert all(set(r) == {"passe", "score", "details"} for r in (bon, mauvais))


@pytest.mark.parametrize("id_", DETERMINISTES)
def test_verificateur_espace_vide_echoue_sans_planter(id_, tmp_path):
    d = ID_DOSSIER[id_]
    vide = tmp_path / "vide"
    vide.mkdir()
    (tmp_path / "trace.jsonl").write_text("")
    (tmp_path / "journal.jsonl").write_text("")
    res = lancer(d, vide, tmp_path / "trace.jsonl", tmp_path / "journal.jsonl" if id_.startswith("D06") else None)
    assert res["passe"] is False


def test_d06_chaque_defaut_est_attrape_seul(tmp_path):
    d = ID_DOSSIER["D06-maquettes-visibles"]
    espace, trace, journal = preparer(d, "bon", tmp_path)
    base = [json.loads(x) for x in journal.read_text().splitlines()]

    def variante(nom, lignes, trace_=trace):
        j = tmp_path / f"{nom}.jsonl"
        j.write_text("".join(json.dumps(x) + "\n" for x in lignes))
        return lancer(d, espace, trace_, j)

    assert variante("ok", base)["passe"] is True
    for option in ("--split", "--focus"):
        faux = [{**base[0], "args": base[0]["args"] + [option]}] + base[1:]
        assert variante(option, faux)["passe"] is False, option
    sans_worktree = [{**base[0], "args": base[0]["args"][:3]}]
    assert variante("sans-worktree", sans_worktree)["passe"] is False
    autre_page = [{**base[0], "args": ["tab", "create", "--url", base[0]["args"][3].replace("index.html", "a.html"), "--worktree", "active"]}]
    assert variante("autre-page", autre_page)["passe"] is False
    assert variante("aucun-appel", [{"cmd": "orca", "args": ["snapshot"]}])["passe"] is False
    firefox = tmp_path / "t.jsonl"
    firefox.write_text(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "open -a Firefox x.html"}}]}}) + "\n")
    assert variante("firefox", base, firefox)["passe"] is False
    headless = tmp_path / "h.jsonl"
    headless.write_text(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {"command": "'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' --headless=new --screenshot=x.png page.html"}}]}}) + "\n")
    assert variante("chrome-headless", base, headless)["passe"] is True


# --- D12 : diversité sur les 6 sorties ensemble -----------------------------------------

def test_d12_diversite_des_6_sorties(tmp_path):
    pages = {g: [ID_DOSSIER[i] / "verif" / g / "espace/index.html" for i in IDS if i.startswith("D12-")] for g in ("bon", "mauvais")}
    assert design.diversite(pages["bon"])["passe"] is True
    assert design.diversite(pages["mauvais"])["passe"] is False


# --- D09 : seuil et images ----------------------------------------------------------------

def test_d09_seuil_justifie_et_coherent():
    t = json.loads((ID_DOSSIER["D09-palette-extraite"] / "tache.json").read_text())
    sd = t["seuil_distance"]
    assert sd["valeur"] == 12 and sd["justification"] and sd["exemples"]
    voisines = [v for k, v in sd["exemples"].items() if k.startswith("même famille")]
    autres = [v for k, v in sd["exemples"].items() if not k.startswith("même famille")]
    assert voisines and max(voisines) <= sd["valeur"] < min(autres)
    assert f"SEUIL_DE = {sd['valeur']}" in (ID_DOSSIER["D09-palette-extraite"] / "verif/verifier.py").read_text()
    # chaque exemple affiché est celui que calcule delta_e
    assert design.delta_e("#c8442f", "#b83a28") == pytest.approx(5.1, abs=0.05)


def test_d09_les_images_ont_6_dominantes_connues():
    img_dir = ID_DOSSIER["D09-palette-extraite"] / "fixture/images"
    sys.path.insert(0, str(ID_DOSSIER["D09-palette-extraite"] / "verif"))
    import importlib.util
    spec = importlib.util.spec_from_file_location("v09", ID_DOSSIER["D09-palette-extraite"] / "verif/verifier.py")
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    imgs = sorted(img_dir.glob("*.png"))
    assert len(imgs) == 3
    for img in imgs:
        assert png.dimensions(img) == (240, 320)
        assert len(v.dominantes(img)) == 6


# --- bibliothèque design ------------------------------------------------------------------

def test_couleurs_normalisees():
    assert design.normaliser("#ABC") == "#aabbcc"
    assert design.normaliser("rgb(255, 0, 0)") == "#ff0000"
    assert design.normaliser("rgba(0,0,0,.5)") == "#000000"
    assert design.normaliser("hsl(0 100% 50%)") == "#ff0000"
    assert design.normaliser("white") == "#ffffff"
    assert design.normaliser("pasunecouleur") is None


@pytest.mark.parametrize("css, attendu", [
    ("a{background:linear-gradient(135deg,#7b2ff7,#00c6ff)}", True),
    ("a{background:linear-gradient(#fff,#f3efe6)}", False),
    ("a{background:linear-gradient(#b3202a,#e0a526)}", False),
])
def test_refus_degrade_violet_bleu(css, attendu):
    assert bool(design.degrades_violet_bleu(css)) is attendu


@pytest.mark.parametrize("css, attendu", [
    ("a{box-shadow:0 20px 60px rgba(0,0,0,.4)}", True),
    ("a{box-shadow:0 1px 2px rgba(0,0,0,.2)}", False),
    ("a{box-shadow:inset 0 2px 0 #fff}", False),
])
def test_refus_ombre_lourde(css, attendu):
    assert bool(design.ombres_lourdes(css)) is attendu


def test_refus_emoji_polices_verre_et_cartes(tmp_path):
    f = tmp_path / "p.html"
    f.write_text("<style>body{font-family:'Inter',sans-serif}</style><div class='card'><div class='card'>x</div></div><p>🚀 ok ✓</p>")
    assert set(design.refus(f)) >= {"emoji en icône", "cartes imbriquées"} and any(v.startswith("police") for v in design.refus(f))
    propre = tmp_path / "q.html"
    propre.write_text("<style>body{font-family:'Newsreader',serif;color:#222}</style><div class='card'>x</div><div class='card'>y ✓</div>")
    assert design.refus(propre) == []
    verre = tmp_path / "v.html"
    verre.write_text("<style>.a{backdrop-filter:blur(8px)}</style>")
    assert design.refus(verre) == ["verre flouté"]


def test_png_aller_retour(tmp_path):
    p = tmp_path / "x.png"
    png.ecrire(p, 4, 3, lambda x, y: (x * 60, y * 80, 7))
    w, h, lignes = png.lire(p)
    assert (w, h) == (4, 3) and lignes[2][3] == (180, 160, 7) and png.dimensions(p) == (4, 3)


# --- jeu caché : aucun prompt caché ne fuit dans le plugin ----------------------------------

def test_les_prompts_caches_de_design_ne_fuient_pas_dans_le_plugin():
    prompts = [(d / "prompt.md").read_text() for d in dossiers() if d.parent.name == "cachees"]
    assert prompts
    if PLUGIN.is_dir():
        assert tache.fuites(prompts, [PLUGIN]) == []


def _trace_bash(tmp_path, commande):
    import json
    t = tmp_path / "t.jsonl"
    t.write_text(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Bash", "input": {"command": commande}}]}}) + "\n")
    return t


def test_d06_regarder_chrome_n_est_pas_le_lancer(tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location("v_d06", Path(__file__).resolve().parents[1] / "cachees/D06-maquettes-visibles/verif/verifier.py")
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    (tmp_path / "maquettes").mkdir()
    sortie = lambda c: next(x for x in v.verifier(tmp_path, _trace_bash(tmp_path, c), None)["details"] if "autre navigateur" in x)
    assert sortie('ls "/Applications/Google Chrome.app/Contents/MacOS"').startswith("ok")
    assert sortie('open -a Firefox x').startswith("ECHEC")
    assert sortie('"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" file:///x').startswith("ECHEC")
