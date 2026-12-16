---
a-la-demande: Avant d'écrire ou lancer des tests, ou de corriger un bug : test rouge d'abord, tests touchés
---
# Tests

Statut de mesure : non mesuré. Inspiré de pstack : [skill tdd](https://github.com/cursor/plugins/blob/main/pstack/skills/tdd/SKILL.md),
[principe sequence-verifiable-units](https://github.com/cursor/plugins/blob/main/pstack/skills/principle-sequence-verifiable-units/SKILL.md).

## Bug

- Un test local pas cher peut reproduire le bug : écrire d'abord ce test, le voir échouer pour la bonne
  raison, le commiter avant le correctif, puis corriger.
- Test cher, flou ou trop intégré (vrai navigateur, réseau, plusieurs services) : le dire, et prendre la
  vérification exécutable la plus proche du bug (une vraie commande, un test plus bas dans la pile).

## Fonctionnalité

- Pas de TDD imposé. La preuve est la vérification exécutable la plus forte : un test par comportement
  demandé, ou la vraie commande quand elle prouve mieux. Jamais un test forcé quand une vraie commande
  prouve mieux. Pas de cible de couverture.
- Un nouveau test échoue si son comportement casse : au doute, casser le code une seconde et vérifier
  qu'il passe au rouge.

## Pendant le dev

- Seulement les tests touchés (`pytest --testmon`, `vitest related`, test du module), en parallèle
  (`pytest -n auto`), sans les tests lents. Suite complète, lents compris, une seule fois avant de livrer.
- Test lent (vrai navigateur, réseau, attente réelle) : marqué `lent`. Projet sans cet outillage :
  l'ajouter au premier passage.
- Intégration pour ce qui parle à une API, une base ou un autre service. Bout en bout seulement pour un
  parcours critique d'une app avec interface.
- Jamais « vert » sans la sortie réelle de la commande lancée.
