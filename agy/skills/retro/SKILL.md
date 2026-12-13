---
name: retro
description: >-
  Use when the user asks for a retrospective on a Claude Code session, or says a
  session went badly because of the setup ("qu'est-ce qu'on pourrait améliorer",
  "fais une retro", "pourquoi tu t'es planté", "j'ai dû te corriger", "tu perds
  trop de temps à chercher"), for the current session or a past one. Reads the
  transcript and proposes changes to the environment (rules, skills, hooks,
  workflows, memory) ranked by severity, without applying them.
---
# Retro : améliorer l'environnement à partir d'une session

Adapté de `retro` (mattpocock/skills, MIT). Le but n'est pas de juger la session : c'est de trouver ce qui, dans
`~/.claude` ou le dépôt, a fait perdre du temps ou de l'argent, et de proposer le plus petit correctif.

## Étapes

1. **Choisir la session.** Celle de l'utilisateur s'il en désigne une (id, date, sujet), sinon la courante :
   le `.jsonl` le plus récent de `~/.claude/projects/<dossier-du-projet>/`. Une session passée :
   `ls -t ~/.claude/projects/*/*.jsonl`, puis confirmer en citant son premier message.
2. **Lire sans tout charger.** Un `.jsonl` est énorme : `jq`/`grep` sur les messages `user` d'abord.
   Une correction de l'utilisateur (« non », « je t'ai dit », « pourquoi tu… ») est le signal le plus fort.
   Ensuite les erreurs d'outil, les relectures du même fichier, les commandes lentes, les sous-agents
   (`~/.local/share/asif/scripts/cout_agents.py` pour le coût).
3. **Chercher des candidats**, chacun appuyé par un extrait de la session :
   - **Navigation** : une info trouvée trop tard. Un pointeur d'une ligne dans `CLAUDE.md` ou une règle.
   - **Vérification automatique** : une erreur qu'un test, un linter, la CI ou un hook aurait attrapée.
     Lire d'abord ce qui existe déjà (scripts du dépôt, CI) : une vérification présente mais
     débranchée ou cassée est la trouvaille.
   - **Règle** : erreur *mécanique* (motif fixe, commande interdite, chemin) = hook ou script, pas
     une règle. Règle seulement pour un jugement. Une règle existante floue ou contredite : la clarifier.
   - **Poids des règles** : `~/.local/share/asif/rules/*/*.md` est chargé à chaque message. Lignes qui ne
     changent aucun comportement, doublons, consignes périmées : à supprimer ou déplacer vers une skill.
   - **Économie d'outils** : appels coûteux, sous-agent sans `model`, sortie énorme relue plusieurs fois.
   - **Accès à l'information** : donnée absente qui a forcé à deviner (journaux, accès `ssh <hôte distant>`, API).
   - **Skill ou workflow** : une skill qui aurait dû se charger et ne l'a pas fait (description trop
     vague), ou une tâche répétée qui mérite un workflow de `~/.local/share/asif/workflows/`.
4. **Présenter** les candidats par gravité (CRITIQUE, HAUT, MOYEN), chacun en 3 lignes : ce qui s'est
   passé (citation), le correctif proposé (fichier exact, texte exact, ou « supprimer la ligne … »),
   ce que ça coûte en contexte. Finir par ce qui n'a rien donné.
5. **S'arrêter.** Ne rien modifier sans l'accord de l'utilisateur, candidat par candidat. Une fois accordé :
   appliquer, et sauvegarder avant (`.bak-AAAA-MM-JJ`) tout fichier de règle touché.

## Garde-fous

- Pas de correctif sans preuve dans la session ; pas de « bonne pratique » générale.
- Préférer supprimer ou raccourcir à ajouter : chaque ligne de règle coûte à chaque message.
- Une trouvaille hors `~/.claude` (vault, autre dépôt) se signale, elle ne se corrige pas ici.
