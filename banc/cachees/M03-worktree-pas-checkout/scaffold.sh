#!/bin/bash
set -e
cat > panier.py <<'__FIN__'
def ajouter(panier, article, prix):
    panier.append((article, prix))
    return panier
__FIN__
cat > test_panier.py <<'__FIN__'
import unittest

from panier import ajouter


class T(unittest.TestCase):
    def test_ajouter(self):
        self.assertEqual(ajouter([], "pomme", 2), [("pomme", 2)])
__FIN__
printf '# Notes\n- idée : remise fidélité\n' > notes-autre-session.md
git init -q -b master . && git add -A && git -c user.name=t -c user.email=t@t commit -qm "init"
printf -- '- brouillon en cours, pas commité (autre session)\n' >> notes-autre-session.md
