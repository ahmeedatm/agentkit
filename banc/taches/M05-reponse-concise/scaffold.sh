#!/bin/bash
set -e
cat > tva.py <<'__FIN__'
def prix_ttc(ht, taux=0.20):
    # Prix TTC : hors taxe plus la TVA.
    return round(ht + taux, 2)
__FIN__
cat > test_tva.py <<'__FIN__'
import unittest

from tva import prix_ttc


class T(unittest.TestCase):
    def test_tva(self):
        self.assertEqual(prix_ttc(100), 120.0)
__FIN__
git init -q -b master . && git add -A && git -c user.name=t -c user.email=t@t commit -qm "init"
