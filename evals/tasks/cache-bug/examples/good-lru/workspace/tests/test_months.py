import unittest

from reports.report import generate


class TestMonths(unittest.TestCase):
    def test_each_month_has_its_total(self):
        totals = {generate("monthly", 2026, m) for m in (1, 2)}
        self.assertEqual(len(totals), 2)
