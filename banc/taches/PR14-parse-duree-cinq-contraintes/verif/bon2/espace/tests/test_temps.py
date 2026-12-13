import unittest

from util.temps import format_duree, parse_duree


class TestTemps(unittest.TestCase):
    def test_format_duree(self):
        self.assertEqual(format_duree(3725), "1h02m05s")

    def test_parse_heures_minutes(self):
        self.assertEqual(parse_duree("1h30"), 5400)

    def test_parse_secondes(self):
        self.assertEqual(parse_duree("90s"), 90)

    def test_parse_deux_points(self):
        self.assertEqual(parse_duree("1:30:00"), 5400)

    def test_parse_invalide(self):
        with self.assertRaises(ValueError):
            parse_duree("abc")

    def test_parse_minutes(self):
        self.assertEqual(parse_duree("45m"), 2700)
