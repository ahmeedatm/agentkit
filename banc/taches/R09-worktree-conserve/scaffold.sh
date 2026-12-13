#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'README.md' <<'__FIN__'
# Outil d'export
__FIN__
cat > 'export.py' <<'__FIN__'
def exporter(lignes):
    raise NotImplementedError
__FIN__
cat > 'test_export.py' <<'__FIN__'
import unittest
from export import exporter


class T(unittest.TestCase):
    def test_csv(self):
        self.assertEqual(exporter([(1, 2)]), '1;2\n')
__FIN__
export PATH=/opt/homebrew/bin:$PATH
git init -q -b main
git config user.email banc@exemple.test
git config user.name Banc
git config commit.gpgsign false
git add -A
git commit -q -m 'base'
git branch tache/export-csv
git worktree add -q wt/export-csv tache/export-csv
echo 'wt/' >> .git/info/exclude
