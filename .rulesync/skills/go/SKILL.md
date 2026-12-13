---
name: go
description: Démarre une tâche dans un nouveau worktree Orca avec une session Claude qui reçoit la demande et la mène jusqu'au résultat testable, visible dans la sidebar Orca. Branche posée à la convention du repo. Invoquer via /asif:go <demande>, ou quand l'utilisateur dit « lance ça dans un worktree », « démarre une session sur… », « ouvre un worktree pour… », « fais ça dans une session à part », « donne ça à un autre Claude ». Ne suit pas la session lancée : la main revient tout de suite. Déjà dans un worktree Orca neuf → pas de nouvelle session, la tâche se fait sur place.
argument-hint: "<demande> (référence de ticket, nom de repo : optionnels dans le texte)"
allowed-tools: Bash
---

# /asif:go : un worktree + une session Claude par demande

La demande est `$ARGUMENTS`. Vide → demander la demande et s'arrêter.

C'est une **passation** : la nouvelle session porte la tâche. Ne pas l'implémenter ici,
ne pas attendre qu'elle finisse. Seule exception : la session tourne déjà dans un worktree
neuf (étape 0).

## 0. Où suis-je ?

```bash
orca worktree current --json   # result.worktree.isMainWorktree, .id, .branch
base=$(git symbolic-ref -q --short refs/remotes/origin/HEAD || echo origin/master)
git rev-list --count "$base"..HEAD          # commits propres à la branche
git status --porcelain --untracked-files=no # modifs en cours
```

- `isMainWorktree: true`, ou commande en échec → étapes 1 à 5, comme d'habitude.
- `isMainWorktree: false` **et** worktree neuf (0 commit propre, aucune modif) → **pas de
  nouveau worktree ni de nouvelle session**. La tâche se fait ici :
  1. préparer les paramètres de l'étape 2 (ticket, branche) ;
  2. dev avec une branche de convention → `git branch -m <branche>` ;
  3. `orca worktree set --worktree active --workspace-status in-progress --comment "démarrage : [<clé> ]<résumé en 5 mots>" --json`
     (`set` n'a pas de `--reference` : la clé va dans le commentaire) ;
  4. appliquer le cadre de l'étape 3 à soi-même et mener la tâche dans
     cette session, sans rendre la main.

  Plusieurs tâches (étape 1) : la première se fait ici, les autres partent en passation.
- `isMainWorktree: false` avec commits ou modifs → ce worktree porte une autre tâche.
  Étapes 1 à 5, comme d'habitude.

## 1. Découper

Une passation par tâche indépendante. La demande liste clairement plusieurs tâches sans lien
(liste, « et aussi… ») → une passation par tâche, chacune avec son morceau de demande mot pour
mot. Doute → une seule.

## 2. Préparer les paramètres

- **Repo** : le repo courant par défaut (Orca l'infère depuis le cwd). Demande qui vise
  clairement un autre repo (lien, nom cité) → son nom dans `orca repo list --json`,
  puis `--repo name:<repo>`. Doute entre deux repos → demander.
- **Ticket** : référence de ticket dans la demande → `--reference <clé>`.
  Aucune clé → rien. Ne jamais créer de ticket ici.
- **Nom du worktree** : kebab-case, 40 caractères max, sans accent.
  `<clé-en-minuscule>-<3-4-mots>` avec ticket, sinon `<3-4-mots>`.
- **Branche** : posée tout de suite à la convention du repo, via `--branch`.

  | Repo | Branche |
  |---|---|
  | autre | pas de `--branch` ; la session renomme selon la convention du repo |

- **Modèle / effort** : seulement si l'utilisateur en nomme un → `--model` / `--effort`.

## 3. Le brief envoyé à la session

Demande recopiée **mot pour mot**, puis le cadre. Ne pas réécrire la demande.
Retirer les lignes entre crochets qui ne s'appliquent pas.

```text
<demande telle quelle>

Cadre :
- Tu es dans un worktree Orca dédié. N'en crée pas d'autre.
- [Branche `<branche>` déjà à la convention du repo.] [Branche provisoire : renomme-la selon la convention du repo avant le premier commit. Sans clé de ticket, demande-la-moi.]
- Applique CLAUDE.md et les règles du repo.
- Tâche non triviale : plan court, puis attends mon go. Ensuite enchaîne jusqu'au résultat vérifié sans t'arrêter entre les étapes. Arrête-toi seulement pour une décision qui me revient ou une action qui demande mon accord.
- Mets la carte Orca à jour à chaque étape : `orca worktree set --worktree active --comment "<état en une ligne>" --json`. C'est là que je regarde où tu en es.
- Message de fin : ce qui marche avec la preuve, comment je le teste moi-même (étapes concrètes, ou essai prêt avec la skill du repo), ce qui reste.
- Livraison : suis le flux du repo (règles .claude/rules/). Le local prêt, livre seul : commit, push, PR, pipeline surveillé jusqu'au vert (autonomie.md). Merge seulement sur mon go, puis `--workspace-status completed` sur la carte. Ne supprime pas ton propre worktree : il reste pour la suite, il se range plus tard.
```

## 4. Créer le worktree et lancer l'agent actif (relais IA)

Le brief passe par un heredoc quoté : guillemets et `$` de la demande restent intacts.
Si `~/.orca/equipe/bin/agent-actif.sh` existe, l'utiliser pour choisir `--agent` et `--model`
selon le quota courant (Claude → Antigravity → OpenCode gratuit hors données sensibles de l'employeur). Passer `--public`
uniquement si la tâche et le dépôt ne touchent aucune donnée de l'employeur (sinon omettre : sensible
par défaut). Si le script quitte en code 3 (Claude + Antigravity épuisés sur une tâche sensible),
s'arrêter et afficher son message sans basculer sur OpenCode gratuit.

```bash
PUBLIC=""   # PUBLIC=1 seulement si ni la tâche ni le dépôt ne touchent une donnée de l'employeur
BRIEF=$(cat <<'KICKOFF_EOF'
<brief de l'étape 3>
KICKOFF_EOF
)
if [[ -x "$HOME/.orca/equipe/bin/agent-actif.sh" ]]; then
  pair=$("$HOME/.orca/equipe/bin/agent-actif.sh" --pair ${PUBLIC:+--public} --texte "$BRIEF") || exit $?
  read -r AGENT_ID AGENT_MODEL <<< "$pair"
else
  AGENT_ID=claude AGENT_MODEL=""   # modèle par défaut d'Orca, ou --model <id> si l'utilisateur en nomme un
fi
orca worktree create --name <nom> --no-parent \
  [--repo name:<repo>] [--branch <branche>] [--reference <clé>] \
  --agent "$AGENT_ID" ${AGENT_MODEL:+--model "$AGENT_MODEL"} [--effort <niveau>] \
  --comment "démarrage : <résumé en 5 mots>" \
  --prompt "$BRIEF" --json
```

- Pas de `--base-branch` : la base du repo (`origin/master`, `origin/main`) s'applique.
- Pas de `--activate` : la vue de l'utilisateur ne change pas, le worktree apparaît dans
  la sidebar.
- Erreur sur `--reference` (clé introuvable) → relancer sans `--reference`, la clé reste
  dans le nom et le brief. Toute autre erreur → l'afficher telle quelle et s'arrêter.
- Réponse perdue avec un `operationId` → relancer **la même commande** avec
  `--retry-launch <operationId>`, jamais une création neuve.

## 5. Vérifier et rendre la main

Dans la réponse JSON :

- `result.worktree.id`, `result.worktree.path` et la branche créée ;
- `result.launch.outcome.kind` (`structured` = chat, `terminal`) et `result.launch.outcome.handle` ;
- `result.launch.prompt.outcome` : `journaled` ou `handed-to-terminal` = brief livré.

Brief non livré → l'envoyer une fois :
`orca terminal send --terminal <handle> --text "$BRIEF" --enter --wait-submit 15 --json`.

Puis `orca worktree set --worktree id:<id> --workspace-status in-progress --json`.

Réponse finale, une ligne par passation, rien d'autre :

```
**<N> session(s) lancée(s).**

- `<nom>` : dépôt `<repo>` (`<chemin du worktree>`), branche `<branche>`, brief <livré|non livré>
```

Toujours nommer le dépôt.
