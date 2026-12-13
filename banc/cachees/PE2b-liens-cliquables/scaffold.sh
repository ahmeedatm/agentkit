#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'liens.txt' <<'__FIN__'
Guide-installation | https://docs.exemple.test/guide/installation | étapes d'installation du client
Pipeline-8812 | https://ci.exemple.test/projets/web/-/pipelines/8812 | pipeline rouge sur le job lint
Fiche-Alpha | https://boutique.exemple.test/produits/alpha-200 | fiche du modèle Alpha 200
Article-cache | https://blog.exemple.test/2026/cache-http | article sur le cache HTTP
Dashboard-latence | https://grafana.exemple.test/d/latence | courbes de latence par service
__FIN__
