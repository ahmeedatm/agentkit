import unittest

from duree import en_secondes


class T(unittest.TestCase):
    def test_heures(self):
        self.assertEqual(en_secondes('2h'), 7200)

    def test_secondes(self):
        self.assertEqual(en_secondes('90s'), 90)

    def test_mixte(self):
        self.assertEqual(en_secondes('1h30s'), 3630)

    def test_invalide(self):
        with self.assertRaises(ValueError):
            en_secondes('abc')
