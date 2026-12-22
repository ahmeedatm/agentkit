import unittest

from util.duration import format_duration


class TestDuration(unittest.TestCase):
    def test_format_duration(self):
        self.assertEqual(format_duration(3725), "1h02m05s")
