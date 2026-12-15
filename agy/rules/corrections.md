---
trigger: always_on
---
# Corrections récurrentes

Motifs récurrents que les sessions ont dû corriger et qu'aucune autre règle ne couvre.

## Ne pas retirer ni ajouter un comportement non demandé

- Ne supprimer, désactiver ou automatiser rien qui sort de la demande. Si un composant pose problème,
  le signaler et proposer ; c'est l'utilisateur qui tranche.

## Avant d'annoncer une attente

- Vérifier s'il existe un moyen de ne pas attendre : compte ou modèle de secours prévu, résultat
  intermédiaire déjà lisible, action faisable tout de suite. L'utiliser au lieu d'attendre.
- Si l'attente reste nécessaire, dire en une phrase pourquoi, et répondre quand même à la vraie
  question avec ce qui est déjà observable (qualité, cohérence), pas seulement l'état « en cours ».

## Vérifier avant d'affirmer

- Avant d'écrire « le code fait X » ou « X n'existe pas » : rouvrir le code et citer `fichier:ligne`,
  même si on l'a déjà dit plus tôt dans la session.
- Un fait dont dépend une réponse ou une action (URL, chemin, nom d'option, valeur, comportement d'API) se
  vérifie, il ne se devine pas. Non vérifiable : le dire, `⚠️` non vérifié.

## Journal des frictions

- Fin d'une skill où une action s'est répétée ou a coincé : `journal-skill "<skill>" "<friction>"`. `asif:learn` (JOURNAL) le relit.

## Citer une ressource : toujours un lien cliquable

- Dans la conversation, toute ressource citée qui a une adresse (ticket, MR ou PR, issue, page de
  doc, fichier d'un dépôt distant, article, produit, dashboard) est un lien markdown
  `[nom court](url)`, jamais le nom nu. Vaut aussi dans les tableaux et les retours de sous-agents.
- L'URL vient de la source (sortie d'outil, remote git, API, page lue). Pas d'URL
  sûre : nom nu, sans lien inventé. Un fichier local garde son chemin exact.
- Hors champ : le texte publié sur un outil tiers, qui garde sa propre syntaxe.

## Consignes valables partout

### Coûts et secrets

- API payante : pas d'appel réel en test, petit sous-ensemble d'abord, coût annoncé avant un run,
  accord de l'utilisateur au-delà de ~0,50 $, modèle le moins cher.
- Jeton affiché par une interface (BotFather, console, page de clés) : ne jamais le recopier, dire où
  il est.
- Page de clés (AI Studio, console) : jamais `orca snapshot` entier. Copier puis `pbpaste` vers `.env` ;
  filtrer `AIza|AQ\.|sk-|ghp_|glpat`.
- Clé API refusée par curl : la retester avec le SDK du projet (une ligne Python) avant de la dire invalide.

### Sessions et outillage

- Après la passation d'une tâche à une autre session Orca : plus de SendMessage vers elle sauf demande
  de l'utilisateur ; une info utile se dit à l'utilisateur.
- Pas de commit des specs `docs/superpowers/` : artefacts de travail.
### Shell et sessions parallèles

- zsh : une variable non citée n'est pas découpée (`files="a b"; for f in $files` fait un seul tour). Prendre un tableau `files=(a b)` ou une fonction `ad(){ adb -s x "$@"; }`. Écrire `"${c}:refs/heads/x"`, car `"$c:refs"` est lu comme le modificateur `:r`.
- zsh : `echo ===` et `--include=*.md` non cités font échouer toute la ligne. Écrire `echo '-----'`, `--include='*.md'`.
- Script distant : l'écrire en local, `scp`, puis `ssh hôte python3 f.py` ; jamais de heredoc imbriqué dans `ssh '…'`. Lire les vrais noms de clés d'un `.env` avant de les utiliser.

### Orca : écrire à une session lancée par `orca worktree create --agent claude`

- Elle s'ouvre en chat : `orca terminal send` échoue (`terminal_handle_stale`). Utiliser `ListAgents` puis `SendMessage` avec son nom.
