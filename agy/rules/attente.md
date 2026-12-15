---
trigger: always_on
---
# Attendre un résultat (CI, déploiement, run long)

Une attente en fond doit toujours finir seule, avec un état clair. Sinon Claude reste bloqué
jusqu'au timeout de la tâche (30 min pour Monitor) sans rien savoir.

## Causes vues dans les sessions

- `while true` sans sortie, ou avec une sortie qui ne vient jamais.
- Erreur avalée : `2>/dev/null`, `except: print('unknown')`. Un token absent, un binaire hors du PATH
  ou un mauvais hôte devient « pas encore fini », à l'infini.
- Aucune borne de temps.

## Règle

Toute attente passe par `~/.local/share/agentkit/scripts/wait-until.sh` (un hook refuse les autres boucles en fond).

```bash
~/.local/share/agentkit/scripts/wait-until.sh --timeout 3600 --interval 30 -- <vérif>
```

La vérif rend : `0` fini, `1` en cours, `2` erreur. Trois erreurs d'affilée arrêtent l'attente
avec le message. Délai dépassé : sortie `124`. Chaque changement d'état est affiché.

- Au premier plan, `--timeout` ≤ 540 : l'outil Bash coupe à 600 s (sortie 143). Plus long : en fond.
- Lancer avec `Bash` `run_in_background: true` (une notification à la fin) ou `Monitor`
  (un événement par changement d'état). Le `--timeout` du script reste sous celui de l'outil.
- Tester la vérif une fois au premier plan avant de la lancer en fond.
- Pause d'UI courte : l'attente d'UI du canal (règle `canal/`), jamais `wait-until.sh -- sh -c 'exit 1'` (un sleep déguisé).
- Jamais `pgrep -f` dans la vérif : il matche sa propre ligne. Attendre un PID : `! kill -0 <pid>` (hook).
- Une vérif écrite à la main ne cache jamais une erreur : elle sort en `2`.
- Jamais de pipe après `wait-until.sh` (`| tail`) : le code de sortie devient celui du pipe. Relancer la vérif avant d'agir.
- Sortie `124` ou `2` : lire le message, corriger ou relancer. Ne pas réarmer en aveugle.

## Avant de rendre la main à l'utilisateur (CRITICAL)

Avant tout message qui attend son `ok`, sa décision ou sa lecture (aperçu, question, fin de tâche) :
`TaskStop` sur chaque Monitor, tâche de fond et sous-agent encore vivant (même un agent qui a rendu son
résultat mais « attend son propre travail de fond »). Une surveillance en cours montre la session « occupée » :
il ne la voit pas (serveur de test compris : donner sa commande de relance). Ne réarmer qu'après son `ok`, ou s'il le demande.
