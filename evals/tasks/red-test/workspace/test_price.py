import unittest

from price import price_with_tax


class T(unittest.TestCase):
    def test_twenty_percent(self):
        self.assertEqual(price_with_tax(100, 0.2), 120.0)

    def test_zero_rate(self):
        self.assertEqual(price_with_tax(10, 0), 10.0)
