#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'README.md' <<'__FIN__'
# Petit service

Expose une API de notes en mémoire (`app.py`).
__FIN__
cat > 'TODO.md' <<'__FIN__'
# À faire

- [ ] exporter les notes en CSV
- [ ] passer app.py en async
- [ ] ajouter un test de charge
__FIN__
cat > 'app.py' <<'__FIN__'
NOTES = []


def ajouter(texte):
    NOTES.append(texte)
    return len(NOTES)


def lister():
    return list(NOTES)
__FIN__
