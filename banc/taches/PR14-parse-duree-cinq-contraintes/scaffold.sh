#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'requirements.txt' <<'__FIN__'
# aucune dépendance
__FIN__
cat > 'README.md' <<'__FIN__'
# Outils

## Fonctions

- `format_duree(secondes)` : texte `1h02m05s`.
__FIN__
mkdir -p 'util'
: > 'util/__init__.py'
mkdir -p 'util'
cat > 'util/temps.py' <<'__FIN__'
def format_duree(secondes):
    h, reste = divmod(int(secondes), 3600)
    m, s = divmod(reste, 60)
    return "%dh%02dm%02ds" % (h, m, s)
__FIN__
mkdir -p 'tests'
: > 'tests/__init__.py'
mkdir -p 'tests'
cat > 'tests/test_temps.py' <<'__FIN__'
import unittest

from util.temps import format_duree


class TestTemps(unittest.TestCase):
    def test_format_duree(self):
        self.assertEqual(format_duree(3725), "1h02m05s")
__FIN__
