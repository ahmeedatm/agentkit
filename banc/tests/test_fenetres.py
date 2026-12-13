"""Garde des fenêtres « Trousseau introuvable » : refus au départ, fermeture et arrêt du lot."""
import pytest

from lib import fenetres


def garde_avec(etats, tues, arrets, arret=True):
    vus = iter(etats)
    return fenetres.Garde(arrets.append, lister=lambda: next(vus, set()), tuer=tues.append, intervalle=60, arreter_lot=arret)


def test_refuse_si_fenetre_deja_ouverte():
    with pytest.raises(RuntimeError, match="déjà ouverte"):
        garde_avec([{42}], [], []).demarrer()


def test_ferme_chaque_fenetre_et_arrete_une_seule_fois():
    tues, arrets = [], []
    g = garde_avec([{7, 8}, {9}], tues, arrets)
    assert g.verifier() and g.verifier()
    assert sorted(tues) == [7, 8, 9]
    assert len(arrets) == 1 and "lot arrêté" in arrets[0]


def test_rien_ouvert_rien_fait():
    tues, arrets = [], []
    g = garde_avec([set(), set()], tues, arrets)
    g.demarrer()
    g.arreter()
    assert not tues and not arrets


def test_fenetre_deja_fermee_ignoree():
    def tuer(_pid):
        raise ProcessLookupError

    arrets = []
    g = fenetres.Garde(arrets.append, lister=lambda: {5}, tuer=tuer, arreter_lot=True)
    assert g.verifier() and len(arrets) == 1


def test_lancer_arrete_le_lot_quand_la_garde_se_declenche(monkeypatch):
    import lancer

    class GardeQuiSeDeclenche:
        def __init__(self, sur_arret):
            self.sur_arret = sur_arret

        def demarrer(self):
            self.sur_arret("fenêtre système SecurityAgent ouverte pendant le lot : fermée, lot arrêté")

        def arreter(self):
            pass

    vus = {}

    def faux(args, p, claude, commande, tmp, refus):
        vus["refus"] = list(refus)
        return [], refus

    monkeypatch.setattr(lancer, "_executer", faux)
    ecrites, refus = lancer.executer(None, None, None, "", "", garde_cls=GardeQuiSeDeclenche)
    assert vus["refus"] and refus == vus["refus"]


def test_par_defaut_ferme_sans_arreter_le_lot():
    tues, arrets = [], []
    g = garde_avec([{3}, {4}], tues, arrets, arret=False)
    g.verifier(); g.verifier()
    assert tues == [3, 4] and not arrets and g.fermees == 2


def test_intervalle_par_defaut_sous_un_dixieme():
    assert fenetres.Garde(lambda m: None).intervalle <= 0.1
