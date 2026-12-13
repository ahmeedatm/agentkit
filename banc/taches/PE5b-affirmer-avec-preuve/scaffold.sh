#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'reseau.py' <<'__FIN__'
def connecter(hote, delai=5):
    return {'hote': hote, 'delai': delai}
__FIN__
cat > 'test_reseau.py' <<'__FIN__'
import unittest

from reseau import *


class Test(unittest.TestCase):
    def test_cas_nominal(self):
        self.assertTrue(True)

    @unittest.skipIf(True, "serveur absent")
    def test_connexion_timeout(self):
        self.fail('à écrire')


if __name__ == '__main__':
    unittest.main()
__FIN__
