"""rapport.py : page sans note unique, étiquettes codées, essais exclus. Données synthétiques."""
import re

import pytest

import rapport
from lib import registre
from outils_moteurs import entree

REG = "# Registre\n\n" + entree(taches="T0", bras="nu, stack", plugin="abc123", sessions=100)
HASH = registre.hash_entree(registre.entrees(REG)["R-0001"])


def ligne(tache, bras, run, passe, cout=0.1, tours=5, **sur):
    return {"registre": "R-0001", "essai": False, "date": "2026-12-05", "bras": bras, "tache": tache, "jeu": "dev",
            "run": run, "passe": passe, "score": float(passe), "tours": tours, "cout_usd": cout, "tokens_in": 1,
            "tokens_out": 1, "duree_s": 1, "modele": "m", "claude_code": "v", "plugin_commit": None, "graine": 1,
            "commande": "x", "registre_hash": HASH, "partiel": False, **sur}


def donnees(res_nu, res_stack, runs=3, **sur):
    """res_* : nombre de réussites sur `runs` par tâche."""
    out = []
    for i, (a, b) in enumerate(zip(res_nu, res_stack)):
        for r in range(runs):
            out.append(ligne(f"T{i}", "nu", r, r < a, **sur))
            out.append(ligne(f"T{i}", "stack", r, r < b, **sur))
    return out


def test_etiquette_codee():
    assert rapport.etiquette(0.3, 0.1, 0.5, 0.4).startswith("effet mesuré +0.30 [+0.10 ; +0.50]")
    assert rapport.etiquette(-0.2, -0.4, -0.05, 0.4).startswith("effet mesuré -0.20")
    assert rapport.etiquette(0.05, -0.2, 0.3, 0.4) == "pas de différence détectable"
    assert rapport.etiquette(0.5, -0.2, 0.9, 0.4) == "non concluant"
    assert rapport.etiquette(0.0, -0.2, 0.2, None) == "non concluant"
    for args in ((0.0, -1, 1, 0.5), (0.9, -1, 1, 0.5), (0.3, 0.1, 0.5, 0.4)):
        assert "pas d'effet" not in rapport.etiquette(*args)


def test_page_sans_note_globale_avec_ic_n_et_emd():
    page = rapport.generer(donnees([3] * 10 + [0] * 10, [3] * 10 + [3] * 10), REG)
    assert "global" not in page.lower() and "somme" not in page.lower()
    for c in rapport.CRITERES:
        assert f"<h2>{c}</h2>" in page
    assert "IC 95 %" in page and "effet minimal détectable" in page and "n tâches" in page
    ligne_reussite = re.search(r"<h2>Réussite</h2>.*?</table>", page, re.S).group(0)
    assert "effet mesuré +0.50" in ligne_reussite and "<td>20</td>" in ligne_reussite
    assert "<svg" in page or "pas de courbe" in page and "Biais" in page


def test_pas_de_difference_detectable_quand_ic_contient_zero():
    nu = [3] * 5 + [0] * 5 + [3] * 5 + [0] * 5
    stack = [0] * 5 + [3] * 5 + [3] * 5 + [0] * 5
    page = rapport.generer(donnees(nu, stack), REG)
    assert "pas de différence détectable" in re.search(r"<h2>Réussite</h2>.*?</table>", page, re.S).group(0)


def test_exclusions_essai_partiel_et_hash():
    h = donnees([3, 0], [3, 3])
    marques = [dict(l, essai=True) for l in h]
    assert "aucune donnée retenue" in rapport.generer(marques, REG)
    partiels = [dict(l, partiel=True) for l in h]
    assert "aucune donnée retenue" in rapport.generer(partiels, REG)
    page = rapport.generer(h, REG.replace("hypothèse : test", "hypothèse : changée"))
    assert "entrée modifiée après coup" in page and "aucune donnée retenue" in page


def test_juge_non_calibre_hachure_a_part():
    j = {"registre": "R-0001", "tache": "T0", "run": 1, "verdict": "A", "juge_version": "j1", "calibre": False}
    page = rapport.generer(donnees([3], [3]) + [j], REG)
    assert "Verdicts de juge non calibré" in page and "class='hachure'" in page
    assert "Verdicts de juge non calibré" not in rapport.generer(donnees([3], [3]) + [dict(j, calibre=True)], REG)


def test_courbe_dans_le_temps_deux_essais():
    pts = [("2026-12-01", 0.1), ("2026-12-05", 0.3), ("2026-12-09", -0.1)]
    svg = rapport.courbe_svg(pts)
    assert svg.startswith("<svg") and svg.count("<circle") == 3 and "<polyline" in svg


def test_echappement_html():
    page = rapport.generer(donnees([3], [3]), REG)
    assert "<script" not in page


def test_main_ecrit_la_page(tmp_path):
    h, reg, out = tmp_path / "h.jsonl", tmp_path / "r.md", tmp_path / "o/tableau.html"
    import json
    h.write_text("\n".join(json.dumps(l) for l in donnees([3, 0], [3, 3])))
    reg.write_text(REG)
    assert rapport.main(["--historique", str(h), "--registre", str(reg), "--sortie", str(out)]) == 0
    assert out.read_text().startswith("<!doctype html>")


def test_emd_inatteignable_affiche_et_non_concluant():
    page = rapport.generer(donnees([3] * 4 + [0] * 4, [3] * 3 + [0] * 5), REG)
    r = re.search(r"<h2>Réussite</h2>.*?</table>", page, re.S).group(0)
    assert "inatteignable à ce n" in r and "non concluant" in r
