import unittest

from app.price import price_with_tax
from app.stock import reserve


class TestApp(unittest.TestCase):
    def test_price_with_tax(self):
        self.assertEqual(price_with_tax(10, 0.2), 12.0)

    def test_reserve(self):
        self.assertEqual(reserve({"a": 5}, "a", 2), 3)
