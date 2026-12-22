import unittest
from datetime import date

from app.export import file_name


class T(unittest.TestCase):
    def test_name(self):
        self.assertEqual(file_name(date(2026, 12, 9)), "week-2026-12-07.csv")
