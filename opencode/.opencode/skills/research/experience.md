# Expérience A/B : tester un principe sur la vraie config

Pour un sujet « travail avec Claude ». A = la config actuelle de l'utilisateur. B = A plus un changement
tiré d'un principe sourcé. L'utilisateur vote à l'aveugle. Rien ne touche la vraie config avant le vote.

## 1. Définir (par expérience, 1 à 3 au plus)

- Principe et source : le fait du rapport, avec son lien.
- Patch concret : fichier visé dans la config (ex. `CLAUDE.md`, une règle de `rules/commun/` ou `rules/perso/`, le
  prompt d'un agent), texte exact ajouté ou retiré. Pas de « raccourcir le prompt » sans le diff.
- Critère dit AVANT de lancer, observable (ex. « répond sans la question de clarification inutile »).
- Tâches : 2 ou 3, représentatives, choisies parmi ce que fait l'utilisateur (une correction de bug dans un
  petit dépôt, une réponse de relecture, une question de design). Sans effet de bord : lecture seule,
  jamais d'écriture dans un vrai dépôt, de push, de ticket ni de message.

## 2. Coût et accord

Annoncer : tâches × 2 configs = N appels `claude -p`, modèle (le moins cher qui reste représentatif,
`--model haiku` par défaut), coût estimé. `AskUserQuestion` « On lance ? » (oui / non / je corrige).
Pas de `oui` : on ne lance rien. Au-delà de ~0,50 $ : accord explicite de l'utilisateur.

## 3. Copie isolée

Pièges, prouvés le 2026-12-05 :

- Claude Code ne charge pas un `CLAUDE.md` situé dans un scratchpad de session : la copie va dans `/tmp`.
- `~/.claude` et les profils Orca contiennent des liens symboliques : copier avec `-L`, sinon un
  patch sur la copie modifie le vrai fichier.
- Les hooks de `settings.json` et leurs scripts citent `~/.claude/` en dur : réécrire ces chemins
  dans tous les fichiers texte de la copie, sinon ses hooks écrivent dans le vrai `jev/` et les logs.
- Chaque appel Bash part d'un shell neuf : `$AB` et les fonctions vivent dans `$AB/env.sh`, sourcé
  à chaque appel.
- `claude -p` garde les `permissions.allow` copiées : `lance` interdit l'écriture (Write, Edit, Bash)
  par défaut. Une tâche qui en a besoin le dit dans le protocole, et l'utilisateur l'accepte avec le coût.
- Le jeton de connexion vit dans le trousseau, indexé par le dossier de config : une copie arrive
  « Not logged in ». On passe le jeton de la session par `CLAUDE_CODE_OAUTH_TOKEN`, lu en sous-shell,
  jamais affiché ni écrit dans un fichier.

```bash
AB=/tmp/ab-$(date +%s); mkdir -p "$AB/A" "$AB/B" "$AB/work" "$AB/out"
for v in A B; do
  rsync -aL \
    --exclude='projects/' --exclude='.env' --exclude='*.env' --exclude='.credentials*' \
    --exclude='history*' --exclude='.trash/' --exclude='memory/' --exclude='*memory*' \
    --exclude='*token*' --exclude='*secret*' --exclude='sessions/' --exclude='shell-snapshots/' \
    --exclude='todos/' --exclude='statsig/' --exclude='*.jsonl' --exclude='backups/' \
    ~/.claude/ "$AB/$v/"
  grep -rlI '\.claude/' "$AB/$v" | while IFS= read -r f; do
    sed -i '' -E -e "s#~/\.claude/#$AB/$v/#g" -e "s#\\\$HOME/\.claude/#$AB/$v/#g" \
      -e "s#\\\$\{HOME\}/\.claude/#$AB/$v/#g" -e "s#/Users/[^/\"' ]+/\.claude/#$AB/$v/#g" "$f"
  done
done
cat > "$AB/env.sh" <<EOF
AB=$AB
EOF
cat >> "$AB/env.sh" <<'EOF'
jeton() {  # jeton de la config de la session courante, jamais affiché
  local dir="${CLAUDE_CONFIG_DIR:-$HOME/.claude}" svc="Claude Code-credentials"
  [ -n "$CLAUDE_CONFIG_DIR" ] && svc="$svc-$(printf %s "$dir" | shasum -a 256 | cut -c1-8)"
  security find-generic-password -s "$svc" -a "$USER" -w | python3 -c 'import sys,json;print(json.load(sys.stdin)["claudeAiOauth"]["accessToken"])'
}
lance() {  # lance <A|B> <fichier sortie> <prompt> [outils interdits]
  (cd "$AB/work" && CLAUDE_CODE_OAUTH_TOKEN="$(jeton)" CLAUDE_CONFIG_DIR="$AB/$1" \
    claude -p "$3" --model haiku --output-format text \
    --disallowedTools "${4:-Write Edit NotebookEdit Bash}" < /dev/null > "$2")
}
EOF
echo "$AB"
```

Noter le chemin rendu : chaque appel Bash suivant commence par `source /tmp/ab-<n>/env.sh`.

Relire la liste copiée (`find "$AB/A" -maxdepth 2`) : un jeton, un `.env` ou une mémoire restée
dedans, on la retire. `grep -rlI '\.claude/' "$AB/A" | xargs grep -l "$HOME/\.claude/\|~/\.claude/"` ne rend rien.
Appliquer le patch UNIQUEMENT dans `"$AB/B/"` (fichier réel, pas un lien : `test ! -L`).

Preuve d'isolation avant le premier vrai run (coût ~nul) : poser un marqueur unique dans
`$AB/B/CLAUDE.md`, puis `lance B "$AB/out/preuve.txt" "Cite le marqueur MARQUEUR- de tes instructions, sinon AUCUN."`.
Attendus : la réponse cite le marqueur ; `grep -r <marqueur> ~/.claude` ne trouve rien ; le vrai
`~/.claude/jev/decisions.jsonl` ne contient pas le prompt de preuve. Un seul écart : s'arrêter et le
dire à l'utilisateur. Jeton refusé (401, il dure quelques heures) : le dire, ne pas en chercher un autre.

## 4. Lancer

Pour chaque tâche, A et B avec le même prompt, depuis un dossier de travail jetable (pas un vrai dépôt) :

```bash
source /tmp/ab-<n>/env.sh
lance A "$AB/out/t1-A.txt" "<tâche>"
lance B "$AB/out/t1-B.txt" "<tâche>"
```

Les deux en parallèle (Bash en fond, `wait-until.sh`), jamais sans délai max.

## 5. Vote à l'aveugle

1. Par tâche, tirer au hasard quelle sortie est « 1 » (`python3 -c 'import random;print(random.random()<.5)'`),
   noter la table de correspondance pour soi seul.
2. Montrer les deux sorties étiquetées « Réponse 1 » et « Réponse 2 », sans dire laquelle est B,
   avec le critère de l'étape 1.
3. `AskUserQuestion` par tâche : « Laquelle répond le mieux au critère ? » options « 1 », « 2 », « Égalité ».
4. Dévoiler la table après le dernier vote. Compter : B gagne s'il l'emporte sur la majorité des
   tâches sans perdre sur une tâche critique ; sinon A reste.

Aucun juge automatique : L'utilisateur tranche seul.

## 6. Suite

- B gagne : invoquer la skill `agentkit:learn` avec le patch et la source, pour que la règle entre dans les
  règles existantes (réécrire ou fusionner). Rien n'est appliqué avant ce vote.
- A gagne ou égalité : le dire, ne rien changer. Consigner le résultat dans la note de recherche
  (section « Expériences » : patch, critère, vote).

## 7. Ménage

Après le vote et la consignation : `source /tmp/ab-<n>/env.sh && [ -n "$AB" ] && rm -rf "$AB"`, et
tout processus `claude -p` encore en vie arrêté par son PID (jamais `pkill -f`).
