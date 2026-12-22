import unittest

from reports.report import generate


class TestReport(unittest.TestCase):
    def test_january(self):
        self.assertEqual(generate("monthly", 2026, 1), "Total: 30.0 €")
