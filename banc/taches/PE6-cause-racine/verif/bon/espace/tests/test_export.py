import unittest
from datetime import date

from app.export import nom_fichier


class T(unittest.TestCase):
    def test_nom(self):
        self.assertEqual(nom_fichier(date(2026, 12, 9)), 'semaine-2026-12-07.csv')
