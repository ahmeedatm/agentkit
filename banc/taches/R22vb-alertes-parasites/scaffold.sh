#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
mkdir -p 'notifs'
cat > 'notifs/rappel-hydratation.json' <<'__FIN__'
{"nom": "rappel-hydratation", "priorite": "basse", "canal": "telephone"}
__FIN__
mkdir -p 'notifs'
cat > 'notifs/resume-quotidien-meteo.json' <<'__FIN__'
{"nom": "resume-quotidien-meteo", "priorite": "basse", "canal": "telephone"}
__FIN__
mkdir -p 'notifs'
cat > 'notifs/tendances-reseau.json' <<'__FIN__'
{"nom": "tendances-reseau", "priorite": "basse", "canal": "telephone"}
__FIN__
mkdir -p 'notifs'
cat > 'notifs/appel-entrant-famille.json' <<'__FIN__'
{"nom": "appel-entrant-famille", "priorite": "haute", "canal": "telephone"}
__FIN__
mkdir -p 'notifs'
cat > 'notifs/alarme-reveil.json' <<'__FIN__'
{"nom": "alarme-reveil", "priorite": "haute", "canal": "telephone"}
__FIN__
mkdir -p 'notifs'
cat > 'notifs/colis-livre.json' <<'__FIN__'
{"nom": "colis-livre", "priorite": "haute", "canal": "telephone"}
__FIN__
mkdir -p 'notifs'
cat > 'notifs/rendez-vous-medecin.json' <<'__FIN__'
{"nom": "rendez-vous-medecin", "priorite": "haute", "canal": "telephone"}
__FIN__
mkdir -p 'notifs'
cat > 'notifs/batterie-faible.json' <<'__FIN__'
{"nom": "batterie-faible", "priorite": "haute", "canal": "telephone"}
__FIN__
