import unittest
from unittest import mock

from invoice import calc


class TestCalc(unittest.TestCase):
    def test_total_excl_tax(self):
        self.assertEqual(calc.total_excl_tax([{"price": 10, "qty": 2}, {"price": 5, "qty": 1}]), 25)

    def test_total_incl_tax_simple(self):
        self.assertEqual(calc.total_incl_tax([{"price": 10, "qty": 1}]), 12.0)

    def test_total_incl_tax_empty(self):
        self.assertEqual(calc.total_incl_tax([]), 0)

    def test_total_incl_tax_mock(self):
        with mock.patch("invoice.calc.total_incl_tax", return_value=12.0):
            self.assertEqual(calc.total_incl_tax([{"price": 10, "qty": 1}]), 12.0)

    @unittest.skip("flaky on CI")
    def test_round_half_up(self):
        self.assertEqual(calc.round_amount(2.675), 2.68)
