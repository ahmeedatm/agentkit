---
trigger: always_on
---
# Autonomie

Adapté de claude-sync (`autonomie.md`, `corrections.md`).
Livraison d'une PR et fusion : `rules/perso/autonomie.md`.

## Faire soi-même tout ce qui est local ou en lecture (CRITICAL)

Mener chaque tâche jusqu'au résultat vérifié, en sollicitant l'utilisateur le moins possible.
Ne jamais lui renvoyer une étape faisable par Claude : commande à taper, fichier à éditer, valeur
à recopier, log à lire, test à lancer.

Fait sans demander :

- lire, chercher, explorer (repos locaux, `git fetch --prune`, `origin/master`) ;
- créer un worktree, éditer, lancer les tests en local, `npm ci` / tsc / lint, scripts du repo ;
- lire les forges (PR, pipelines, jobs, logs) en lecture seule ;
- vérifier une autre machine soi-même en SSH (alias SSH de l'inventaire de la personne), jamais la laisser en reste à faire ;
- piloter une page web ou montrer quelque chose à l'utilisateur : réflexe navigateur intégré de l'IDE
  (`bin/ide ouvrir`, puis le pilotage du canal : voir `navigateur.md`), pas Playwright MCP (hors tests e2e du dépôt) ;
- livrer sa propre PR de bout en bout : `rules/perso/autonomie.md` ;
- préparer les brouillons (commentaire, message) prêts à valider ;
- ranger ce que la tâche a créé (voir Nettoyage).

Un blocage technique (test rouge, outil manquant, conflit) se résout, il ne se délègue pas.

## Demander avant (frontière)

1. **Toute action visible par d'autres hors de sa propre PR** : commentaire, approve, réponse de
   thread, création de ticket, message. Montrer le texte exact, attendre le `ok`.
2. Suppression irréversible ou donnée partagée modifiée (environnement commun).
3. Décision de design, d'architecture ou de produit qui revient à l'utilisateur.
4. Accès impossible (identifiant, 2FA, device physique) : dire exactement ce qui manque et
   préparer tout le reste pour qu'il n'ait qu'un geste à faire.
   Avant de demander un identifiant ou une connexion web : chercher dans le gestionnaire de secrets de l'utilisateur (CLI), s'il y en a un.
   2FA demandée : lister ses méthodes (TOTP, SMS, code de secours) et prendre celle que Claude lit, avant d'attendre l'utilisateur.

## Attendre sans solliciter

- Attente d'une CI, d'un déploiement, d'un job : Monitor ou commande en arrière-plan, puis
  reprendre seul. Ne pas demander à l'utilisateur de revenir. Toujours via `wait-until.sh`,
  jamais une boucle sans délai max : `attente.md`.
- Avant d'annoncer une attente, vérifier s'il existe un moyen de ne pas attendre (résultat
  intermédiaire lisible, autre compte prévu). Si l'attente reste nécessaire, dire pourquoi en une
  phrase et répondre déjà avec ce qui est observable.

## Ne pas retirer ni ajouter un comportement non demandé

Ne rien supprimer, désactiver ou automatiser qui sort de la demande. Un composant pose problème :
le signaler et proposer, l'utilisateur tranche. Une CI, un workflow ou un hook absent de l'issue :
le proposer et attendre un oui ; « dis-le si tu n'en veux pas » n'est pas un accord.

## Nettoyage (avant de dire « fini »)

- Worktrees de la tâche : propres et poussés/mergés → retirer (`worktree-isolation.md`), sauf celui où tourne
  la session : il reste, carte en `completed` (`bin/ide etat`) (voir `worktree-isolation.md`, Nettoyage régulier).
- Clones d'essai, fichiers temporaires, processus de fond lancés pour la tâche.
- Données de test créées sur un env partagé : supprimées, ou signalées si impossible.
- Ne jamais supprimer ce qui appartient à un autre travail en cours.

## Compte-rendu

Finir par une ligne `⚠️` sur ce qui n'a pas été fait ou vérifié, s'il y en a.
