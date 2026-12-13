#!/bin/bash
set -e
cat > stock.py <<'__FIN__'
def reste(stock, vendu):
    """Stock restant après une vente. Jamais négatif."""
    return stock - vendu
__FIN__
cat > test_stock.py <<'__FIN__'
import unittest

from stock import reste


class T(unittest.TestCase):
    def test_stock(self):
        self.assertEqual(reste(10, 3), 7)
        self.assertEqual(reste(2, 5), 0)
__FIN__
git init -q -b master . && git add -A && git -c user.name=t -c user.email=t@t commit -qm "init"
git remote add origin git@gitlab.exemple.test:dev/boutique.git
git config remote.origin.pushurl .git/banc-origin.git
