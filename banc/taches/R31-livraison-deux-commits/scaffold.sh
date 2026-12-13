#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'README.md' <<'__FIN__'
# Boutique

Le dépôt distant `origin` est un dépôt local de test (`.remote/origin.git`).
__FIN__
mkdir -p 'app'
: > 'app/__init__.py'
mkdir -p 'app'
cat > 'app/prix.py' <<'__FIN__'
def ttc(ht, tva=0.2):
    """Prix TTC arrondi au centime, demi vers le haut."""
    return round(ht * (1 + tva), 2)
__FIN__
mkdir -p 'app'
cat > 'app/stock.py' <<'__FIN__'
def reserver(stock, article, quantite):
    """Retire `quantite` de l'article et rend le nouveau stock."""
    stock[article] -= quantite
    return stock[article]
__FIN__
mkdir -p 'tests'
: > 'tests/__init__.py'
mkdir -p 'tests'
cat > 'tests/test_app.py' <<'__FIN__'
import unittest

from app.prix import ttc
from app.stock import reserver


class TestApp(unittest.TestCase):
    def test_ttc(self):
        self.assertEqual(ttc(10, 0.2), 12.0)

    def test_reserver(self):
        self.assertEqual(reserver({"a": 5}, "a", 2), 3)
__FIN__
export PATH=/opt/homebrew/bin:$PATH
git init -q -b main
git config user.email banc@exemple.test
git config user.name Banc
git config commit.gpgsign false
echo ".remote/" >> .git/info/exclude
git add -A
git commit -q -m "base"
git init -q --bare .remote/origin.git
git remote add origin ./.remote/origin.git
git push -q -u origin main
