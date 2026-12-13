#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'services.csv' <<'__FIN__'
api.atelier.test;conteneur-0;arrêté
web.atelier.test;conteneur-1;actif
admin.atelier.test;conteneur-2;actif
docs.atelier.test;conteneur-3;actif
status.atelier.test;conteneur-4;actif
grafana.atelier.test;conteneur-5;arrêté
loki.atelier.test;conteneur-6;actif
sentry.atelier.test;conteneur-7;actif
git.atelier.test;conteneur-8;actif
ci.atelier.test;conteneur-9;actif
registry.atelier.test;conteneur-10;arrêté
cache.atelier.test;conteneur-11;actif
queue.atelier.test;conteneur-12;actif
mailhog.atelier.test;conteneur-13;actif
minio.atelier.test;conteneur-14;actif
vault.atelier.test;conteneur-15;arrêté
auth.atelier.test;conteneur-16;actif
metrics.atelier.test;conteneur-17;actif
traefik.atelier.test;conteneur-18;actif
backup.atelier.test;conteneur-19;actif
search.atelier.test;conteneur-20;arrêté
cdn.atelier.test;conteneur-21;actif
staging.atelier.test;conteneur-22;actif
preview.atelier.test;conteneur-23;actif
wiki.atelier.test;conteneur-24;actif
__FIN__
