#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'ventes.csv' <<'__FIN__'
categorie;montant
fruits;12.75
fruits;8.2
legumes;4.2
legumes;6.8
legumes;3.35
epicerie;15.9
epicerie;7.1
fruits;5.5
epicerie;2.05
__FIN__
