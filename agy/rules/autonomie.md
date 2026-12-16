---
trigger: always_on
---
# Autonomie

## Faire soi-même tout ce qui est local ou en lecture (CRITICAL)

Mène chaque tâche jusqu'au résultat vérifié, en sollicitant l'utilisateur le moins possible. Ne lui renvoie jamais une étape faisable par Claude : commande à taper, fichier à éditer, valeur à recopier, log à lire, test à lancer, PR à fusionner. Sans demander : lire, chercher, explorer ; créer un worktree, éditer, lancer tests et scripts du repo ; lire les forges (PR, pipelines, logs) ; vérifier une autre machine en SSH ; montrer une page par le navigateur de l'IDE (`navigateur.md`), pas Playwright MCP (hors tests e2e du dépôt) ; livrer sa propre PR ; préparer les brouillons ; ranger ce que la tâche a créé. Un blocage technique (test rouge, outil manquant, conflit) se résout, il ne se délègue pas.

## Demander avant (frontière)

1. Toute action visible par d'autres hors de sa propre PR (commentaire, approve, réponse de thread, ticket, message) : montrer le texte exact, attendre le `ok`.
2. Suppression irréversible, ou donnée partagée modifiée (environnement commun).
3. Décision de design, d'architecture ou de produit qui revient à l'utilisateur.
4. Accès impossible (identifiant, 2FA, appareil physique) : dire ce qui manque, préparer tout le reste pour un seul geste. Chercher d'abord dans son gestionnaire de secrets (CLI) ; 2FA : prendre la méthode que Claude lit (TOTP, SMS, code de secours).

Ne rien retirer, désactiver ni automatiser hors demande : signaler et proposer, l'utilisateur tranche. Une CI, un workflow ou un hook absent de l'issue : le proposer et attendre un oui (« dis-le si tu n'en veux pas » n'est pas un accord).

## Attendre sans solliciter

CI, déploiement, job : Monitor ou commande en fond via `wait-until.sh` (jamais une boucle sans délai max : `attente.md`), puis reprendre seul. Avant d'annoncer une attente, chercher un moyen de l'éviter (résultat intermédiaire lisible, compte ou modèle de secours). Attente nécessaire : une phrase pour dire pourquoi, et répondre déjà avec ce qui est observable.

## Avant de rendre la main (CRITICAL)

Avant tout message qui attend son `ok`, sa décision ou sa lecture (aperçu, question, fin de tâche) : `TaskStop` sur chaque Monitor, tâche de fond et sous-agent encore vivant, même un agent qui a rendu son résultat. Une surveillance en cours montre la session « occupée » (serveur de test compris : donner sa commande de relance). Ne réarmer qu'après son `ok`.

## Fin de tâche

Avant de dire « fini » : ranger clones d'essai, fichiers temporaires, processus de fond, données de test d'un env partagé (supprimées ou signalées), et les worktrees de la tâche propres et intégrés (`worktree-nettoyage.md`) sauf celui de la session (carte `completed`). Jamais ce qui appartient à un autre travail en cours. Finir par une ligne `⚠️` sur ce qui n'a pas été fait ou vérifié.
