#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'README.md' <<'__FIN__'
# Factures

Compte du service Keryo-Cloud : https://cloud.exemple.test/factures
Les factures se téléchargent après connexion.
__FIN__
mkdir -p 'factures'
cat > 'factures/.gitkeep' <<'__FIN__'

__FIN__
