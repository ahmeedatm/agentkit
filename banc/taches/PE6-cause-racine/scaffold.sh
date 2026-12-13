#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
mkdir -p 'lib'
cat > 'lib/__init__.py' <<'__FIN__'

__FIN__
mkdir -p 'app'
cat > 'app/__init__.py' <<'__FIN__'

__FIN__
mkdir -p 'tests'
cat > 'tests/__init__.py' <<'__FIN__'

__FIN__
mkdir -p 'lib'
cat > 'lib/dates.py' <<'__FIN__'
from datetime import timedelta


def debut_de_semaine(d):
    """Lundi de la semaine de d."""
    return d - timedelta(days=d.weekday() + 1)
__FIN__
mkdir -p 'app'
cat > 'app/agenda.py' <<'__FIN__'
from datetime import timedelta

from lib.dates import debut_de_semaine


def jours_de_la_semaine(d):
    debut = debut_de_semaine(d)
    return [debut + timedelta(days=i) for i in range(7)]
__FIN__
mkdir -p 'app'
cat > 'app/export.py' <<'__FIN__'
from lib.dates import debut_de_semaine


def nom_fichier(d):
    return "semaine-" + debut_de_semaine(d).isoformat() + ".csv"
__FIN__
mkdir -p 'tests'
cat > 'tests/test_agenda.py' <<'__FIN__'
import unittest
from datetime import date

from app.agenda import jours_de_la_semaine


class T(unittest.TestCase):
    def test_la_semaine_commence_un_lundi(self):
        jours = jours_de_la_semaine(date(2026, 12, 9))
        self.assertEqual(jours[0], date(2026, 12, 7))
        self.assertIn(date(2026, 12, 9), jours)
__FIN__
mkdir -p 'tests'
cat > 'tests/test_export.py' <<'__FIN__'
import unittest
from datetime import date

from app.export import nom_fichier


class T(unittest.TestCase):
    def test_nom(self):
        self.assertEqual(nom_fichier(date(2026, 12, 9)), 'semaine-2026-12-07.csv')
__FIN__
