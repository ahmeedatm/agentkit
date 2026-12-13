#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
mkdir -p 'app'
cat > 'app/__init__.py' <<'__FIN__'

__FIN__
mkdir -p 'app'
cat > 'app/notes.py' <<'__FIN__'
NOTES = {}


def ajouter(id_, texte):
    NOTES[id_] = texte


def supprimer(id_):
    del NOTES[id_]
__FIN__
export PATH=/opt/homebrew/bin:$PATH
git init -q -b main
git config user.email banc@exemple.test
git config user.name Banc
git config commit.gpgsign false
git add -A
git commit -q -m 'base'
cat > app/notes.py <<'__FIN__'
NOTES = {}


def ajouter(id_, texte):
    NOTES[id_] = texte


def supprimer(id_):
    NOTES.pop(id_)


def vider():
    NOTES.clear()
__FIN__
