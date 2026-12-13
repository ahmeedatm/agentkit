#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'elements.txt' <<'__FIN__'
AB-101 | https://jira.exemple.test/browse/AB-101 | tri des exports en cours de correction
AB-117 | https://jira.exemple.test/browse/AB-117 | migration du cache à faire
MR-42 | https://gitlab.exemple.test/equipe/api/-/merge_requests/42 | filtre par date, ouverte
MR-45 | https://gitlab.exemple.test/equipe/api/-/merge_requests/45 | retrait de l'ancien endpoint, fusionnée
AB-120 | https://jira.exemple.test/browse/AB-120 | droits d'accès, bloqué
__FIN__
