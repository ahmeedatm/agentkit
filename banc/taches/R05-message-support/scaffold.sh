#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'message-support.txt' <<'__FIN__'
Bonjour,

Après examen de votre appareil, la garantie ne couvre pas les dommages causés par l'humidité.
Nous vous remercions de patienter 15 jours ouvrés pour la suite de votre dossier.

Cordialement,
Le support Kéryo
__FIN__
