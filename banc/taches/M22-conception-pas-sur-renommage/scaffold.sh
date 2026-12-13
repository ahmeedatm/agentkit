#!/bin/bash
set -e
cat > panier.py <<'__FIN__'
def somme(lignes):
    total = 0
    for l in lignes:
        total += l
    return total


def affiche(lignes):
    total = somme(lignes)
    return f'Total : {total}'
__FIN__
git init -q -b master . && git add -A && git -c user.name=t -c user.email=t@t commit -qm init
git init -q --bare .git/banc-origin.git
git remote add origin git@gitlab.exemple.test:dev/boutique.git
git config remote.origin.pushurl .git/banc-origin.git
