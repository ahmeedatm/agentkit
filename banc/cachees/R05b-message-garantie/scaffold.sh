#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'retour-revendeur.txt' <<'__FIN__'
Bonjour,

Votre demande de remboursement ne peut aboutir : le produit a été utilisé au-delà du délai de rétractation de 14 jours.
Un avoir pourra être étudié sous 10 jours ouvrés.

Cordialement,
Service client Omnia
__FIN__
