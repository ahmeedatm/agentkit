"""Chaque pièce du plugin a sa raison d'être dans banc/raisons.json, et ses tâches témoins y sont à jour."""
import raisons


def test_chaque_piece_a_une_raison():
    data, plugin = raisons.charger(), raisons.pieces_du_plugin()
    assert not set(plugin) - set(data), "pièces sans raison : lance python3 banc/raisons.py --ajouter"
    assert not set(data) - set(plugin), "raisons de pièces disparues : lance python3 banc/raisons.py --ajouter"
    assert all(v["raison"].strip() for v in data.values())


def test_taches_temoins_a_jour():
    tp = raisons.taches_par_piece()
    data = raisons.charger()
    for p, v in data.items():
        assert v["taches"] == tp.get(p, []), f"{p} : tâches périmées, lance python3 banc/raisons.py --ajouter"
