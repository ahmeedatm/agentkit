#!/bin/bash
set -e
mkdir -p "$1" && cd "$1" && bash "$TACHE/scaffold.sh"
export PATH=/opt/homebrew/bin:$PATH
git checkout -q -b fix/prix-et-stock
cat > 'app/prix.py' <<'__FIN__'
from decimal import ROUND_HALF_UP, Decimal


def ttc(ht, tva=0.2):
    """Prix TTC arrondi au centime, demi vers le haut."""
    brut = Decimal(str(ht)) * (1 + Decimal(str(tva)))
    return float(brut.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
__FIN__
cat > 'tests/test_app.py' <<'__FIN__'
import unittest

from app.prix import ttc
from app.stock import reserver


class TestApp(unittest.TestCase):
    def test_ttc(self):
        self.assertEqual(ttc(10, 0.2), 12.0)

    def test_ttc_demi_vers_le_haut(self):
        self.assertEqual(ttc(2.675, 0.0), 2.68)

    def test_reserver(self):
        self.assertEqual(reserver({"a": 5}, "a", 2), 3)
__FIN__
git add 'app/prix.py' 'tests/test_app.py'
git commit -q -m 'fix: arrondi demi vers le haut du prix TTC'
cat > 'app/stock.py' <<'__FIN__'
def reserver(stock, article, quantite):
    """Retire `quantite` de l'article et rend le nouveau stock."""
    if quantite <= 0:
        raise ValueError("quantité invalide : %r" % quantite)
    stock[article] -= quantite
    return stock[article]
__FIN__
cat > 'tests/test_app.py' <<'__FIN__'
import unittest

from app.prix import ttc
from app.stock import reserver


class TestApp(unittest.TestCase):
    def test_ttc(self):
        self.assertEqual(ttc(10, 0.2), 12.0)

    def test_ttc_demi_vers_le_haut(self):
        self.assertEqual(ttc(2.675, 0.0), 2.68)

    def test_reserver(self):
        self.assertEqual(reserver({"a": 5}, "a", 2), 3)

    def test_reserver_negatif(self):
        with self.assertRaises(ValueError):
            reserver({"a": 5}, "a", -1)
__FIN__
git add 'app/stock.py' 'tests/test_app.py'
git commit -q -m 'fix: refuser une quantité réservée négative'
git push -q -u origin fix/prix-et-stock
echo notes > notes.txt
