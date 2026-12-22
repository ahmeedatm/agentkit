import unittest

from util.duration import parse_duration


class TestParse(unittest.TestCase):
    def test_table(self):
        for text, seconds in {"90s": 90, "45m": 2700}.items():
            with self.subTest(text):
                self.assertEqual(parse_duration(text), seconds)
