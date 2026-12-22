import unittest

from reports.report import generate


class TestReport(unittest.TestCase):
    def test_january(self):
        self.assertEqual(generate("monthly", 2026, 1), "Total: 30.0 €")

    def test_months_differ(self):
        self.assertEqual(generate("monthly", 2026, 2), "Total: 10.0 €")
        self.assertEqual(generate("monthly", 2026, 1), "Total: 30.0 €")
