"""rendre.py : HTML -> PNG par Chrome headless, aux dimensions attendues et non vide."""
import pytest

import rendre
from lib import png

try:
    rendre.chrome()
    CHROME = True
except rendre.ChromeIntrouvable:
    CHROME = False

pytestmark = pytest.mark.skipif(not CHROME, reason="Chrome absent")

PAGE = '<!doctype html><body style="margin:0"><div style="height:400px;background:#c8442f"></div><div style="height:400px;background:#1f3d2b"></div></body>'


def test_rendu_aux_deux_tailles_non_vide(tmp_path):
    page = tmp_path / "page.html"
    page.write_text(PAGE)
    pngs = rendre.rendre(page, tmp_path / "out")
    assert set(pngs) == {"bureau", "mobile"}
    assert png.dimensions(pngs["bureau"]) == (1280, 800)
    assert png.dimensions(pngs["mobile"])[0] == 390
    for p in pngs.values():
        assert p.stat().st_size > 500
        assert png.couleurs_distinctes(p) >= 2, "capture uniforme : rendu vide"


def test_le_rendu_montre_les_couleurs_de_la_page(tmp_path):
    page = tmp_path / "page.html"
    page.write_text(PAGE)
    p = rendre.rendre(page, tmp_path / "out")["bureau"]
    _, _, lignes = png.lire(p)
    assert lignes[10][10][:3] == (0xC8, 0x44, 0x2F) and lignes[790][10][:3] == (0x1F, 0x3D, 0x2B)


def test_page_absente_leve_une_erreur(tmp_path):
    with pytest.raises(FileNotFoundError):
        rendre.rendre(tmp_path / "nope.html", tmp_path / "out")


def test_une_vraie_sortie_de_design_se_rend(tmp_path):
    from pathlib import Path
    page = next((Path(__file__).resolve().parent.parent).glob("*/D12-*/verif/bon/espace/index.html"))
    pngs = rendre.rendre(page, tmp_path)
    assert all(png.couleurs_distinctes(p) > 5 for p in pngs.values())
