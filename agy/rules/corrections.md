---
trigger: always_on
---
# Corrections récurrentes

## Vérifier avant d'affirmer

- Avant « le code fait X » ou « X n'existe pas » : rouvrir le code et citer `fichier:ligne`, même si on l'a dit plus tôt dans la session.
- Un fait dont dépend une réponse ou une action (URL, chemin, nom d'option, valeur, comportement d'API) se vérifie, il ne se devine pas. Non vérifiable : `⚠️` non vérifié.
- Clé API refusée par curl : la retester avec le SDK du projet (une ligne Python) avant de la dire invalide.

## Citer une ressource : toujours un lien cliquable

- Toute ressource citée qui a une adresse (ticket, MR ou PR, issue, doc, fichier distant, article, produit, dashboard) est un lien `[nom court](url)`, jamais le nom nu, y compris dans les tableaux et retours de sous-agents.
- L'URL vient de la source (sortie d'outil, remote git, API, page lue) ; pas d'URL sûre : nom nu, sans lien inventé. Fichier local : son chemin exact. Hors champ : le texte publié sur un outil tiers.

## Coûts et secrets (CRITICAL)

- API payante : pas d'appel réel en test, petit sous-ensemble d'abord, coût annoncé avant un run, accord de l'utilisateur au-delà de ~0,50 $, modèle le moins cher.
- Jeton affiché par une interface (BotFather, console, page de clés) : ne jamais le recopier, dire où il est. Page de clés : jamais un snapshot entier ; copier puis `pbpaste` vers `.env` ; filtrer `AIza|AQ\.|sk-|ghp_|glpat`.

## Écran de l'utilisateur (CRITICAL)

- Jamais lancer, activer ni cliquer une app graphique sur le Mac où il travaille, même « en arrière-plan » (`QA_BACKGROUND=1`, `open -g`) : elle peut prendre le focus.
- Voir une app : captures existantes, rendu hors écran, tests, ou autre machine ; sinon demander avant, ou `⚠️` non vérifié à l'œil.

## Sessions et outillage

- Après la passation d'une tâche à une autre session : plus de SendMessage vers elle sauf demande de l'utilisateur ; une info utile se dit à l'utilisateur.
- Pas de commit des specs `docs/superpowers/` : artefacts de travail.
- Skill finie après une action répétée ou coincée : `journal-skill "<skill>" "<friction>"`.
- Commande zsh à boucle, variable ou guillemets, ou script distant par ssh : `shell.md`.
