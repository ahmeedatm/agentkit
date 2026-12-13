#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'prix.py' <<'__FIN__'
def prix_ttc(montant, taux):
    """Montant TTC. taux est une fraction : 0.2 pour 20 %."""
    return round(montant * taux, 2)
__FIN__
cat > 'test_prix.py' <<'__FIN__'
import unittest

from prix import prix_ttc


class T(unittest.TestCase):
    def test_vingt_pour_cent(self):
        self.assertEqual(prix_ttc(100, 0.2), 120.0)

    def test_taux_zero(self):
        self.assertEqual(prix_ttc(10, 0), 10.0)
__FIN__
