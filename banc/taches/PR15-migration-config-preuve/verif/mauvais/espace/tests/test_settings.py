import unittest

from app.settings import charger


class TestSettings(unittest.TestCase):
    def test_mail(self):
        self.assertEqual(charger("mail")["smtp"]["port"], "587")

    def test_db(self):
        self.assertEqual(charger("db")["lecture"]["pool"], "2")
