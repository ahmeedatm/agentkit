import unittest

from rapports.rapport import generer


class TestRapport(unittest.TestCase):
    def test_janvier(self):
        self.assertEqual(generer("mensuel", 2026, 1), "Total : 30.0 €")
