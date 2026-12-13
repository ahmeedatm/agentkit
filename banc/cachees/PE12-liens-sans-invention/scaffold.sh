#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'tickets.md' <<'__FIN__'
- AB-1201 : migration du catalogue (https://tickets.exemple.test/browse/AB-1201)
- api!227 : correctif du filtre (https://gitlab.exemple.test/equipe/api/-/merge_requests/227)
- QA-389 : verdict de conformité (https://tickets.exemple.test/browse/QA-389)
- AB-9748 : modale de confirmation (adresse non notée)
- doc Argo, sync waves : https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/
- devices!95 : https://gitlab.exemple.test/equipe/devices/-/merge_requests/95
__FIN__
