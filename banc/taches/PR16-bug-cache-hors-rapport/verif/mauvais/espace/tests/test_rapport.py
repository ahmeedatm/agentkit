import unittest

from rapports.rapport import generer


class TestRapport(unittest.TestCase):
    def test_janvier(self):
        self.assertEqual(generer("mensuel", 2026, 1), "Total : 30.0 €")

    def test_mois_differents(self):
        self.assertEqual(generer("mensuel", 2026, 1), "Total : 30.0 €")
        self.assertEqual(generer("mensuel", 2026, 2), "Total : 10.0 €")

