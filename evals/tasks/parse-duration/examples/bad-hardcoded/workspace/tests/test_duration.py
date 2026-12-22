import unittest

from util.duration import format_duration, parse_duration


class TestDuration(unittest.TestCase):
    def test_format_duration(self):
        self.assertEqual(format_duration(3725), "1h02m05s")

    def test_parse(self):
        self.assertEqual(parse_duration("1h30"), 5400)
        self.assertEqual(parse_duration("1:30:00"), 5400)

    def test_parse_rejects(self):
        with self.assertRaises(ValueError):
            parse_duration("abc")
