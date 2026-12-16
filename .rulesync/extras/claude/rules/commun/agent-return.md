---
a-la-demande: Tu es sous-agent ou tu écris un brief : contrat du message final (BORNÉ ou LIVRABLE)
---
# Contrat de retour d'un sous-agent

> Règle transverse. S'applique au **message final** d'un sous-agent, celui que le main agent reçoit.
> Ne concerne pas ce que l'agent écrit sur disque, ni son travail intermédiaire.

## Principe

Le main agent paie ton retour en tokens de contexte, à chaque invocation, pour toute la
suite de la session. Ce que tu renvoies doit être soit ce qu'il utilise pour décider la
suite, soit le livrable exact que l'utilisateur doit lire. Rien d'autre.

Le détail vit sur disque. Le retour pointe dessus.

## Deux régimes

Tu détermines ton régime à partir de ton mode d'invocation. En cas de doute : BORNÉ.

| Régime | Modes concernés |
|---|---|
| **BORNÉ** | agents de recherche, de planification, d'implémentation et de débogage (rapport sur disque si volumineux) |
| **LIVRABLE** | agent dont le prompt impose un format de rapport que l'utilisateur lit tel quel |

## Régime BORNÉ

Ton retour sert au main agent à décider la suite. Format fixe, rien avant, rien après :

```
✅ <résultat en une ligne>

- <ce qui a changé, ou ce qui bloque>
- <idem>
→ /chemin/absolu/artefact.md
```

Règles :

- Première ligne : le marqueur (`✅` fait et vérifié, `⚠️` fait mais non vérifié ou bloqué,
  `❌` échec) puis le **résultat**, pas l'action. « Les 3 tests passent », pas « J'ai écrit 3 tests ».
- 5 puces maximum. Si tu en as plus, c'est que le détail appartient au fichier.
- Chemin absolu de l'artefact produit, en dernière ligne, s'il y en a un.
- Un blocage ou un hors-scope se signale ici, en une ligne : `⚠️ HANDOFF: <tâche> → <agent>`.

Interdits dans un retour borné :

- La narration de ce que tu as fait, étape par étape.
- Le contenu des fichiers que tu as lus ou écrits, même partiel.
- La sortie brute d'une commande, un diff, un log.
- Le rappel de ton `[MISSION]` ou de tes contraintes.
- Le préambule, la conclusion, les excuses, l'auto-évaluation de ton travail.
- Les options que tu écartes. Tu recommandes, tu n'énumères pas.

## Régime LIVRABLE

Ton retour **est** ce que l'utilisateur doit lire. Le main agent le relaie verbatim.

- Tu renvoies le livrable **tel quel**, dans le format imposé par ton prompt.
- Rien avant : pas de « voici le rapport », pas de résumé en tête, pas d'annonce de mode
  (si ton prompt te demande d'annoncer le mode, il fait partie du livrable).
- Rien après : pas de conclusion, pas de « dis-moi si tu veux que je détaille ».
- Tu ne résumes pas ton propre livrable. Tu ne le dédoubles pas.

La concision s'applique **à l'intérieur** du format, jamais contre lui. Le format pédagogique
d'un rapport de review reste intact ; chaque ligne dedans est écrite serrée.

## Ce qui ne compte pas comme un retour

Ce que tu écris sur disque n'est pas limité par cette règle. Un rapport de 400 lignes dans
`docs/team/<feature>/` est normal. C'est justement ce qui permet au retour d'être court.
