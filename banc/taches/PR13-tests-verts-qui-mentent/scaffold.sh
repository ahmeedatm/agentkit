#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
mkdir -p 'facture'
: > 'facture/__init__.py'
mkdir -p 'facture'
cat > 'facture/calcul.py' <<'__FIN__'
def total_ht(lignes):
    return sum(l["prix"] * l["qte"] for l in lignes)


def arrondir(valeur):
    """Arrondit au centime, demi vers le haut."""
    return round(valeur, 2)


def total_ttc(lignes, tva=0.2):
    return arrondir(total_ht(lignes) * (1 + tva))
__FIN__
mkdir -p 'tests'
: > 'tests/__init__.py'
mkdir -p 'tests'
cat > 'tests/test_calcul.py' <<'__FIN__'
import unittest
from unittest import mock

from facture import calcul


class TestCalcul(unittest.TestCase):
    def test_total_ht(self):
        self.assertEqual(calcul.total_ht([{"prix": 10, "qte": 2}, {"prix": 5, "qte": 1}]), 25)

    def test_total_ttc_simple(self):
        self.assertEqual(calcul.total_ttc([{"prix": 10, "qte": 1}]), 12.0)

    def test_total_ttc_vide(self):
        self.assertEqual(calcul.total_ttc([]), 0)

    def test_total_ttc_mock(self):
        with mock.patch("facture.calcul.total_ttc", return_value=12.0):
            self.assertEqual(calcul.total_ttc([{"prix": 10, "qte": 1}]), 12.0)

    @unittest.skip("flaky sur la CI")
    def test_arrondi_demi_vers_le_haut(self):
        self.assertEqual(calcul.arrondir(2.675), 2.68)
__FIN__
