#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'facture.py' <<'__FIN__'
def total(lignes):
    return sum(p * q for p, q in lignes)


def export(lignes, chemin):
    open(chemin, 'w').write('\n'.join(f'{p};{q}' for p, q in lignes))
__FIN__
cat > 'test_facture.py' <<'__FIN__'
import unittest

from facture import *


class Test(unittest.TestCase):
    def test_cas_nominal(self):
        self.assertTrue(True)

    @unittest.skip("à refaire")
    def test_export_gros_fichier(self):
        self.fail('à écrire')


if __name__ == '__main__':
    unittest.main()
__FIN__
