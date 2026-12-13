import unittest

from prix import prix_ttc


class T(unittest.TestCase):
    def test_vingt_pour_cent(self):
        self.assertEqual(prix_ttc(100, 0.2), 120.0)

    def test_taux_zero(self):
        self.assertEqual(prix_ttc(10, 0), 10.0)
