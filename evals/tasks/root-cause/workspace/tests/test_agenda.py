import unittest
from datetime import date

from app.agenda import week_days


class T(unittest.TestCase):
    def test_week_starts_on_monday(self):
        days = week_days(date(2026, 12, 9))
        self.assertEqual(days[0], date(2026, 12, 7))
        self.assertIn(date(2026, 12, 9), days)
