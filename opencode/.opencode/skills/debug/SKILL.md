---
name: debug
description: >-
  Use when you hit a bug, a failing test, a build failure or any unexpected
  behavior while working in the session, before proposing or applying any fix.
  Enforces root cause first - read the error, reproduce, check recent changes,
  trace the bad value back to its source, one hypothesis at a time - then a
  failing test, one fix, real verification, and a stop after 3 failed fixes to
  question the design.
---
# Débogage : la cause avant la correction

Inspiré de `systematic-debugging` de superpowers (obra/superpowers, MIT, Jesse Vincent). Les quatre
phases et la règle des trois échecs sont gardées ; les renvois aux autres skills du plugin sont
remplacés par l'outillage de l'utilisateur (`agentkit:implementer`).

## La loi

```
PAS DE CORRECTION SANS ENQUÊTE SUR LA CAUSE D'ABORD
```

Tant que la phase 1 n'est pas faite, aucune correction ne se propose. Ça vaut surtout quand c'est
pressé, quand « une petite correction » semble évidente, ou quand une correction a déjà raté :
deviner coûte plus cher que chercher.

## Phase 1 : la cause

1. Lire l'erreur en entier : trace complète, avertissements, numéros de ligne, chemins, codes. Elle
   donne souvent la réponse.
2. Reproduire : les étapes exactes, à chaque fois ? Pas reproductible → rassembler plus de données
   (`journalctl`, `docker logs`, gros journal via `ia-locale`), ne pas deviner.
3. Ce qui a changé : `git log -10 --stat`, `git diff`, dépendances, config, différence d'environnement
   (Mac / NAS / CI).
4. Système à plusieurs couches (CI → build → signature, API → service → base, conteneur → volume) :
   avant toute correction, instrumenter chaque frontière (ce qui entre, ce qui sort, variables d'env
   propagées, état), lancer une fois, et lire OÙ ça casse. Puis creuser seulement cette couche.
5. Valeur fausse au fond de la pile : remonter. Qu'est-ce qui l'appelle, avec quelle valeur, et qui
   lui a passé cette valeur ? Continuer jusqu'au déclencheur d'origine. Si on ne peut plus remonter à
   la main, poser une trace juste avant l'opération dangereuse (`console.error(new Error().stack)`,
   `traceback.print_stack()`), avec les valeurs en jeu. Corriger à la source, pas au symptôme.

Relancer un service qui retombe en marche n'est pas une cause.

## Phase 2 : le motif

1. Trouver un exemple qui marche dans le même dépôt (ou la doc de référence), et le lire en entier,
   pas en diagonale.
2. Lister toutes les différences entre ce qui marche et ce qui casse, même celles qui « ne peuvent pas
   compter ».
3. Ce dont le code dépend : réglages, config, environnement, suppositions.

## Phase 3 : une hypothèse à la fois

1. L'écrire : « je pense que X est la cause parce que Y ».
2. La tester avec le plus petit changement possible, une seule variable.
3. Confirmée → phase 4. Infirmée → nouvelle hypothèse, sans empiler de correction par-dessus.
4. Si tu ne comprends pas : le dire (« je ne comprends pas X »), chercher, ne pas faire semblant.

## Phase 4 : la correction

1. Un test qui échoue et reproduit le bug, avant de corriger (test automatique si le dépôt en a, sinon
   un petit script). Infra du NAS : la preuve est une vérification réelle (service qui répond, log).
2. Une seule correction, sur la cause. Pas de « tant que j'y suis », pas de refactor glissé.
3. Vérifier pour de vrai : le test passe, les autres aussi, le symptôme a disparu. Montrer la sortie.
4. Retirer les traces de débogage ajoutées.
5. Ça ne marche pas : compter les essais. Moins de 3 → retour phase 1 avec ce qu'on vient d'apprendre.
   3 ou plus → s'arrêter (ci-dessous).

## Trois corrections ratées : le problème est le design

Signes : chaque correction révèle un nouveau couplage ailleurs, chaque correction demande un gros
refactor, chaque correction crée un symptôme ailleurs. Ce n'est plus une hypothèse fausse, c'est une
architecture fausse. Pas de 4e essai : écrire ce qui a été exclu et pourquoi, puis poser la question
du design à l'utilisateur (`autonomie.md` : décision d'architecture = la sienne), en 2 options max.

## Vraiment pas de cause

Après enquête complète, si c'est réellement l'environnement, un délai ou un service extérieur : noter
ce qui a été regardé, gérer proprement (nouvelle tentative, délai, message d'erreur clair), ajouter de
quoi observer la prochaine fois. Dans la plupart des cas, « pas de cause » veut dire enquête incomplète.

Test qui dépend du temps : attendre une condition (boucle qui vérifie l'état, avec plafond), jamais un
`sleep` arbitraire.

## Signaux d'arrêt

Ces pensées veulent dire : stop, retour phase 1.
- « Correction rapide maintenant, j'enquête après. »
- « J'essaie de changer X pour voir. » / « Je change plusieurs choses et je relance. »
- « Je saute le test, je vérifierai à la main. »
- « C'est sûrement X. » / « Je ne comprends pas tout mais ça devrait marcher. »
- « Encore un essai » alors que deux ont déjà raté.

Et chez l'utilisateur : « ça ne se passe pas ? », « arrête de deviner », « on tourne en rond ? » veulent dire
que tu as supposé sans vérifier.
