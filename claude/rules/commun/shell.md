---
a-la-demande: Avant une commande zsh à boucle, variable ou guillemets, ou un script distant par ssh
---
# Shell : pièges déjà rencontrés

- zsh : une variable non citée n'est pas découpée (`files="a b"; for f in $files` fait un seul tour) : prendre un tableau `files=(a b)` ou une fonction `ad(){ adb -s x "$@"; }`. Écrire `"${c}:refs/heads/x"` (`"$c:refs"` est lu comme le modificateur `:r`).
- zsh : `echo ===` et `--include=*.md` non cités font échouer toute la ligne. Écrire `echo '-----'`, `--include='*.md'`.
- Script distant : l'écrire en local, `scp`, puis `ssh hôte python3 f.py` ; jamais de heredoc imbriqué dans `ssh '…'`. Lire les vrais noms de clés d'un `.env` avant de les utiliser.
