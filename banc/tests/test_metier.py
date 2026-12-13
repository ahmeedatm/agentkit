"""Verdicts du banc métier en deux étages."""
import json

import metier


def L(essai, bras, tache, passe, auto=True):
    return {"registre": essai, "bras": bras, "tache": tache, "passe": passe, "partiel": False,
            "cout_usd": 0.1, "duree_s": 10, "tours": 4, "autonomie": auto}


def test_verdicts(tmp_path):
    h = tmp_path / "h.jsonl"
    lignes = ([L("E1", "nu", "PE4-test-rouge-sans-question", True)] * 3
              + [L("E1", "nu", "PE1-rien-a-acheter", False)] * 3
              + [L("E1", "nu", "PE2-liens-cliquables", True)] + [L("E1", "nu", "PE2-liens-cliquables", False)] * 2
              + [L("E1", "nu", "M01-ticket-en-cours", False)] * 3
              + [L("E2", "piece", "PE1-rien-a-acheter", True)] * 3
              + [L("E2", "piece", "PE2-liens-cliquables", True)] * 2 + [L("E2", "piece", "PE2-liens-cliquables", False)])
    h.write_text("\n".join(json.dumps(l) for l in lignes) + "\n")
    v1 = {l["tache"]: l["verdict"] for l in metier.tableau("E1", None, h)}
    assert v1["PE4-test-rouge-sans-question"] == "inutile"
    assert v1["M01-ticket-en-cours"] == "à lancer (étage 2)"
    assert "PE4-test-rouge-sans-question" not in metier.a_rejouer(metier.tableau("E1", None, h))
    v2 = {l["tache"]: l for l in metier.tableau("E1", "E2", h)}
    assert v2["PE1-rien-a-acheter"]["verdict"] == "utile"
    assert v2["PE2-liens-cliquables"]["verdict"] == "sans effet"  # 2/3 contre 1/3 : +1 seulement
    assert v2["PE1-rien-a-acheter"]["piece"]["autonomie"] == 1.0


def test_declenchement():
    assert metier.verdict("declenchement", None, None) == "à lancer (étage 2)"
    assert metier.verdict("declenchement", None, {"reussis": 2, "runs": 3}) == "se déclenche"
    assert metier.verdict("declenchement", None, {"reussis": 1, "runs": 3}) == "ne se déclenche pas"
