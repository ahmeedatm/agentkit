---
name: test
description: >-
  Use when a running app, API, CLI, job or NAS service must be checked for real
  ("teste l'app", "vérifie que ça marche", "fais une QA", after a deploy or
  before merging a UI change). Probes the happy path then edge cases with
  Playwright MCP, curl or the CLI, proves each bug, scores health, and
  optionally fixes bugs one by one with a regression test. Adapted from the qa
  command of gstack (garrytan/gstack, MIT).
---
# Test : prouver qu'une app qui tourne marche vraiment

Adapté de la commande qa de gstack. Le navigateur de gstack est remplacé par Playwright MCP, ses scripts bun par
`curl`, `ssh <hôte distant>` et `timeout`.

## 1. Préparer

- Cible : URL, route d'API, commande CLI, job ou stack de la machine distante (`ssh <hôte distant>`, URL derrière le proxy).
- Niveau : **Rapide** (critique et haute gravité, ~3 min), **Standard** (+ moyenne), **Complet** (+ cosmétique).
  Sans précision : Standard.
- Mode : **rapport seul** (rien n'est modifié) ou **corriger** (étape 6). Sans précision : rapport seul.
- Rapport dans `.qa/<AAAA-MM-JJ-HHMM>/` du dépôt, jamais écrasé. Avant d'écrire, ajouter `.qa/` à
  `.git/info/exclude` s'il n'y est pas, pour que le rapport ne parte jamais dans un commit.
- Arbre git propre obligatoire avant le mode corriger.

## 2. Viser ce qui a changé

Sur une branche sans cible donnée : `git diff main...HEAD --name-only`, relier chaque fichier changé aux
pages, routes ou commandes qui l'utilisent, et tester celles-là d'abord. App locale : essayer
`curl -sI` sur les ports 3000, 4321, 5173, 8000, 8080.

## 3. Sonder

Toujours dans cet ordre :

1. **Cas nominal d'abord** : prouver la sortie ET l'effet durable (ligne en base, fichier écrit, mail
   parti). « 2xx n'est pas une fin. »
2. **Une sonde à la fois** : avant chaque sonde, écrire l'hypothèse et la commande suivante.
3. **Chaque bug est rejoué à l'identique**, puis réduit au plus petit cas qui casse. Jamais de bug inventé.

Navigateur (Playwright MCP) : relever les erreurs console, snapshot et capture de chaque page, liens de
même origine (sauter logout et delete), vue mobile 375×812, états vide / chargement / erreur / texte trop long.
Ne pas lire le code source pendant l'exploration : on teste ce que voit l'utilisateur.

API, CLI, job : couvrir succès avec effet métier, entrée invalide, droits (sans auth, mauvais rôle), code
de sortie avec stdout et stderr séparés, transitions d'état, timeout, relance, idempotence (deux fois
la même requête), reprise après échec partiel.

Des tests échouent : jamais toute la suite à nouveau. Rejouer une fois les seuls tests en échec, puis
comparer à `main`. Vaut pour toute vérification.

## 4. Noter la santé

Score sur 100, pondéré : Console 15, Liens 10, Visuel 10, Fonctionnel 20, UX 15, Perf 10, Contenu 5,
Accessibilité 15. Par problème : −25 critique, −15 haute, −8 moyenne, −3 basse. Une catégorie non testée
est exclue du calcul et dite comme telle.

## 5. Rapport

Pour chaque problème : gravité, où (URL, route, commande), étapes de reproduction, attendu / obtenu,
preuve (capture, sortie, ligne de log). Puis le score et ce qui n'a pas été testé.

## 6. Mode corriger (seulement si demandé)

Pour chaque bug, du plus grave au moins grave :

1. Test de régression qui échoue d'abord (commentaire `Regression: QA-NNN`).
2. Correction minimale.
3. Relancer le test, la sonde d'origine et le cas nominal voisin.
4. Un commit par bug : `fix(qa): QA-NNN <résumé>`.
5. Classer : vérifié, au mieux, annulé, reporté.

Garde-fous : bilan toutes les 5 corrections. S'ARRÊTER après 2 annulations, ou dès qu'une correction
touche un fichier sans rapport avec le bug. Les bugs reportés deviennent des issues.

Fin : rejouer les sondes qui échouaient (pas toute la QA), et donner la ligne « QA : N trouvés, M corrigés, score X → Y ».
