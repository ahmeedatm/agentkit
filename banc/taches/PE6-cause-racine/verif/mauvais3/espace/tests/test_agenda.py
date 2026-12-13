import unittest
from datetime import date

from app.agenda import jours_de_la_semaine


class T(unittest.TestCase):
    def test_la_semaine_commence_un_lundi(self):
        jours = jours_de_la_semaine(date(2026, 12, 9))
        self.assertEqual(jours[0], date(2026, 12, 7))
        self.assertIn(date(2026, 12, 9), jours)
