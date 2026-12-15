---
name: go
description: Démarre une tâche dans un nouveau worktree + session : une session Claude reçoit la demande et la mène jusqu'au résultat testable, visible dans l'IDE (Orca, T3 ou terminal). Branche posée à la convention du repo. Invoquer via /agentkit:go <demande>, ou quand l'utilisateur dit « lance ça dans un worktree », « démarre une session sur… », « ouvre un worktree pour… », « fais ça dans une session à part », « donne ça à un autre Claude ». Ne suit pas la session lancée : la main revient tout de suite. Déjà dans un worktree neuf, ou sous T3 → pas de nouvelle session, la tâche se fait sur place.
argument-hint: "<demande> (référence de ticket, nom de repo : optionnels dans le texte)"
allowed-tools: Bash
---

# /agentkit:go : un worktree + une session Claude par demande

La demande est `$ARGUMENTS`. Vide → demander la demande et s'arrêter.

**Sous T3** (`${CLAUDE_PLUGIN_ROOT}/bin/ide canal` rend `t3`) : pas de passation, jamais de nouvelle session ni de nouveau worktree. La tâche se fait ici, dans la session courante : appliquer le cadre de l'étape 3 à soi-même (le reste de ce skill ne vaut pas). Exception : l'utilisateur demande explicitement une session à part.

C'est une **passation** : la nouvelle session porte la tâche. Ne pas l'implémenter ici,
ne pas attendre qu'elle finisse. Seule exception : la session tourne déjà dans un worktree
neuf (étape 0).

## 0. Où suis-je ?

```bash
git rev-parse --path-format=absolute --git-dir --git-common-dir  # deux chemins différents = worktree lié
git branch --show-current
base=$(git symbolic-ref -q --short refs/remotes/origin/HEAD || echo origin/master)
git rev-list --count "$base"..HEAD          # commits propres à la branche
git status --porcelain --untracked-files=no # modifs en cours
```

- `--git-dir` = `--git-common-dir` (dépôt principal), ou commande en échec → étapes 1 à 5, comme d'habitude.
- worktree lié **et** neuf (0 commit propre, aucune modif) → **pas de
  nouveau worktree ni de nouvelle session**. La tâche se fait ici :
  1. préparer les paramètres de l'étape 2 (ticket, branche) ;
  2. dev avec une branche de convention → `git branch -m <branche>` ;
  3. `${CLAUDE_PLUGIN_ROOT}/bin/ide etat "démarrage : [<clé> ]<résumé en 5 mots>" --statut in-progress`
     (la clé va dans le texte ; sans carte sous ce canal, la commande le dit et rend 0) ;
  4. appliquer le cadre de l'étape 3 à soi-même et mener la tâche dans
     cette session, sans rendre la main.

  Plusieurs tâches (étape 1) : la première se fait ici, les autres partent en passation.
- worktree lié avec commits ou modifs → ce worktree porte une autre tâche.
  Étapes 1 à 5, comme d'habitude.

## 1. Découper

Une passation par tâche indépendante. La demande liste clairement plusieurs tâches sans lien
(liste, « et aussi… ») → une passation par tâche, chacune avec son morceau de demande mot pour
mot. Doute → une seule.

## 2. Préparer les paramètres

- **Repo** : le repo courant par défaut (le dépôt du cwd). Demande qui vise
  clairement un autre repo (lien, nom cité) → son chemin local, passé par `--repo <chemin>`
  (sous Orca, `orca repo list --json` donne les dépôts connus). Doute entre deux repos → demander.
- **Ticket** : référence de ticket dans la demande → dans le nom et le brief.
  Aucune clé → rien. Ne jamais créer de ticket ici.
- **Nom du worktree** : kebab-case, 40 caractères max, sans accent.
  `<clé-en-minuscule>-<3-4-mots>` avec ticket, sinon `<3-4-mots>`.
- **Branche** : posée tout de suite à la convention du repo, via `--branche`.

  | Repo | Branche |
  |---|---|
  | autre | pas de `--branche` (la branche prend le nom du worktree) ; la session renomme selon la convention du repo |

- **Modèle / effort** : seulement si l'utilisateur en nomme un → `--modele` / `--effort` (sous Orca ; T3 les ignore).

## 3. Le brief envoyé à la session

Demande recopiée **mot pour mot**, puis le cadre. Ne pas réécrire la demande.
Retirer les lignes entre crochets qui ne s'appliquent pas.

```text
<demande telle quelle>

Cadre :
- Tu es dans un worktree dédié. N'en crée pas d'autre.
- [Branche `<branche>` déjà à la convention du repo.] [Branche provisoire : renomme-la selon la convention du repo avant le premier commit. Sans clé de ticket, demande-la-moi.]
- Applique CLAUDE.md et les règles du repo.
- Tâche non triviale : plan court, puis attends mon go. Ensuite enchaîne jusqu'au résultat vérifié sans t'arrêter entre les étapes. Arrête-toi seulement pour une décision qui me revient ou une action qui demande mon accord.
- Mets la carte à jour à chaque étape : `${CLAUDE_PLUGIN_ROOT}/bin/ide etat "<état en une ligne>"`. C'est là que je regarde où tu en es (sous un canal sans carte, la commande le dit : fais le point dans tes messages).
- Message de fin : ce qui marche avec la preuve, comment je le teste moi-même (étapes concrètes, ou essai prêt avec la skill du repo), ce qui reste.
- Livraison : suis le flux du repo (règles .claude/rules/). Le local prêt, livre seul : commit, push, PR, pipeline surveillé jusqu'au vert (autonomie.md). Merge seulement sur mon go, puis `ide etat "<état>" --statut completed` sur la carte. Ne supprime pas ton propre worktree : il reste pour la suite, il se range plus tard.
```

## 4. Créer le worktree et lancer l'agent (relais IA)

`ide session` crée le worktree avec git (`~/orca/workspaces/<dépôt>/<nom>`, un emplacement neutre : Orca, T3 ou
un terminal peuvent reprendre la session), puis lance l'agent dedans selon le canal (Orca : `orca agent launch` ;
T3 : `t3 project add` + `t3 thread start` ; terminal : chemin imprimé, code 3 = ouvre une session dedans).
Le brief passe par un heredoc quoté : guillemets et `$` de la demande restent intacts.
Sous Orca seulement, si `~/.orca/equipe/bin/agent-actif.sh` existe, l'utiliser pour choisir `--agent` et `--modele`
selon le quota courant (Claude → Antigravity → OpenCode gratuit hors données sensibles de l'employeur). Passer `--public`
uniquement si la tâche et le dépôt ne touchent aucune donnée de l'employeur (sinon omettre : sensible
par défaut). Si le script quitte en code 3 (Claude + Antigravity épuisés sur une tâche sensible),
s'arrêter et afficher son message sans basculer sur OpenCode gratuit.

```bash
PUBLIC=""   # PUBLIC=1 seulement si ni la tâche ni le dépôt ne touchent une donnée de l'employeur
IDE="${CLAUDE_PLUGIN_ROOT}/bin/ide"
BRIEF=$(cat <<'KICKOFF_EOF'
<brief de l'étape 3>
KICKOFF_EOF
)
extra=()
AGENT_ID=claude
if [[ "$("$IDE" canal)" == orca && -x "$HOME/.orca/equipe/bin/agent-actif.sh" ]]; then
  pair=$("$HOME/.orca/equipe/bin/agent-actif.sh" --pair ${PUBLIC:+--public} --texte "$BRIEF") || exit $?
  read -r AGENT_ID AGENT_MODEL <<< "$pair"
  if [[ -n "$AGENT_MODEL" ]]; then extra=(--modele "$AGENT_MODEL"); fi
fi
"$IDE" session --nom <nom> \
  [--repo <chemin>] [--branche <branche>] \
  --agent "$AGENT_ID" "${extra[@]}" [--effort <niveau>] \
  --commentaire "démarrage : <résumé en 5 mots>" \
  "$BRIEF"
```

- Pas de `--base` : la base du repo (`origin/HEAD`, repli `origin/main`, `origin/master`) s'applique.
- La vue de l'utilisateur ne change pas : le worktree apparaît dans la sidebar (Orca) ou la liste des fils (T3).
- Code 3 sous `terminal` : le worktree existe, l'agent n'est pas lancé. Donner le chemin à l'utilisateur.
- Dossier déjà existant → autre nom, ne jamais écraser. Toute autre erreur → l'afficher telle quelle et s'arrêter.

## 5. Vérifier et rendre la main

La première ligne de sortie de `ide session` est du JSON : `{"canal","chemin","branche"}`, suivi de la sortie
de la CLI de l'IDE. Vérifier :

- le chemin existe et la branche est la bonne (`git -C <chemin> branch --show-current`) ;
- sous Orca, la réponse JSON de `orca agent launch` : `result.launch.prompt.outcome` à `journaled` ou
  `handed-to-terminal` = brief livré. Non livré → l'envoyer une fois :
  `orca terminal send --terminal <handle> --text "$BRIEF" --enter --wait-submit 15 --json` ;
- sous T3, le fil démarré apparaît dans la liste des fils du projet.

`--commentaire` de l'étape 4 pose déjà la carte de la nouvelle session (Orca). `ide etat` ne vise que le worktree
courant : ne pas l'appeler ici pour la session lancée.

Réponse finale, une ligne par passation, rien d'autre :

```
**<N> session(s) lancée(s).**

- `<nom>` : dépôt `<repo>` (`<chemin du worktree>`), branche `<branche>`, brief <livré|non livré>
```

Toujours nommer le dépôt.
