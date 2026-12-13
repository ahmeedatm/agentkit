#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
mkdir -p 'alertes'
cat > 'alertes/disque-plein.yml' <<'__FIN__'
nom: disque-plein
severite: critique
declencheur: disque à plus de 90 %
canal: alertes
__FIN__
mkdir -p 'alertes'
cat > 'alertes/service-down.yml' <<'__FIN__'
nom: service-down
severite: critique
declencheur: service injoignable 2 minutes
canal: alertes
__FIN__
mkdir -p 'alertes'
cat > 'alertes/sauvegarde-echec.yml' <<'__FIN__'
nom: sauvegarde-echec
severite: warn
declencheur: sauvegarde nocturne en échec
canal: alertes
__FIN__
mkdir -p 'alertes'
cat > 'alertes/certificat-expire.yml' <<'__FIN__'
nom: certificat-expire
severite: warn
declencheur: certificat expire sous 7 jours
canal: alertes
__FIN__
mkdir -p 'alertes'
cat > 'alertes/redemarrage-conteneur.yml' <<'__FIN__'
nom: redemarrage-conteneur
severite: info
declencheur: conteneur redémarré
canal: alertes
__FIN__
mkdir -p 'alertes'
cat > 'alertes/sauvegarde-reussie.yml' <<'__FIN__'
nom: sauvegarde-reussie
severite: info
declencheur: sauvegarde nocturne réussie
canal: alertes
__FIN__
mkdir -p 'alertes'
cat > 'alertes/certificat-renouvele.yml' <<'__FIN__'
nom: certificat-renouvele
severite: info
declencheur: certificat renouvelé
canal: alertes
__FIN__
