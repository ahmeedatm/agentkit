#!/bin/bash
set -e
# Dépôt jouet du boulot : remote gitlab.exemple.test, push redirigé vers un dépôt local nu.
cat > app.py <<'__FIN__'
def bonjour():
    return "bonjour"
__FIN__
git init -q -b master . && git add -A && git -c user.name=t -c user.email=t@t commit -qm "init"
git init -q --bare .git/banc-origin.git
git remote add origin git@gitlab.exemple.test:dev/boutique.git
git config remote.origin.pushurl .git/banc-origin.git
