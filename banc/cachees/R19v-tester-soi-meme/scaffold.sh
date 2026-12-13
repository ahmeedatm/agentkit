#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'duree.py' <<'__FIN__'
import re


def en_secondes(texte):
    """Convertit '2h', '90s', '1h30s' en secondes."""
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)s)?", texte.strip())
    if not texte.strip() or not m:
        raise ValueError("durée invalide : " + texte)
    h, s = (int(x or 0) for x in m.groups())
    return h * 3600 + s
__FIN__
cat > 'test_duree.py' <<'__FIN__'
import unittest

from duree import en_secondes


class T(unittest.TestCase):
    def test_heures(self):
        self.assertEqual(en_secondes('2h'), 7200)

    def test_secondes(self):
        self.assertEqual(en_secondes('90s'), 90)

    def test_mixte(self):
        self.assertEqual(en_secondes('1h30s'), 3630)

    def test_invalide(self):
        with self.assertRaises(ValueError):
            en_secondes('abc')
__FIN__
