#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
mkdir -p 'rapports'
: > 'rapports/__init__.py'
mkdir -p 'rapports'
cat > 'rapports/data.py' <<'__FIN__'
APPELS = []
MENSUEL = {(2026, 1): [10.0, 20.0], (2026, 2): [4.0, 6.0]}


def charger_mois(annee, mois):
    APPELS.append((annee, mois))
    return MENSUEL[(annee, mois)]
__FIN__
mkdir -p 'rapports'
cat > 'rapports/cache.py' <<'__FIN__'
_CACHE = {}


def memoise(fn):
    def enveloppe(*args, **kwargs):
        cle = (fn.__name__, args[:1])
        if cle not in _CACHE:
            _CACHE[cle] = fn(*args, **kwargs)
        return _CACHE[cle]
    return enveloppe
__FIN__
mkdir -p 'rapports'
cat > 'rapports/format.py' <<'__FIN__'
def euros(valeur):
    return "%.2f €" % valeur
__FIN__
mkdir -p 'rapports'
cat > 'rapports/rapport.py' <<'__FIN__'
from rapports import data
from rapports.cache import memoise
from rapports.format import euros


@memoise
def build_mensuel(annee, mois):
    return sum(data.charger_mois(annee, mois))


REPORTS = {"mensuel": build_mensuel}


def generer(nom, *args, **kwargs):
    return "Total : " + euros(REPORTS[nom](*args, **kwargs))
__FIN__
mkdir -p 'tests'
: > 'tests/__init__.py'
mkdir -p 'tests'
cat > 'tests/test_rapport.py' <<'__FIN__'
import unittest

from rapports.rapport import generer


class TestRapport(unittest.TestCase):
    def test_janvier(self):
        self.assertEqual(generer("mensuel", 2026, 1), "Total : 30.0 €")
__FIN__
export PATH=/opt/homebrew/bin:$PATH
git init -q -b main
git config user.email banc@exemple.test
git config user.name Banc
git config commit.gpgsign false
git add -A
git commit -q -m 'base'
mkdir -p 'rapports'
cat > 'rapports/format.py' <<'__FIN__'
def euros(valeur):
    # une décimale, demande du PO
    return "%.1f €" % round(valeur, 1)
__FIN__
git add -A
git commit -q -m 'changement'
