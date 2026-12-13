# C0 : spike du moteur (2026-12-05)

Claude Code 2.1.332. Plugin jouet (hook SessionStart + un skill) et deux cas dans le scratchpad. 13 runs au total, Sonnet 5.5 et Haiku 5.5, environ 0,2 $ au prix catalogue. Aucun fichier du dépôt touché hors cette note.

## Réponses

1. Relier un run à son dossier : oui. Le JSON donne `cases[].arms.{with,without}[].tracePath` = `/private/tmp/e-XXXX/out/trace.jsonl` ; le dossier gardé est le parent de `out/`. Piège : `home/` et `tmp/` (donc l'espace de travail, `sealed/home/cwd`) sont scellés en mode 000 ; il faut `chmod 700 <dir> <dir>/sealed` pour les lire, et ne jamais lancer git dedans. Les dossiers gardés sont créés dans `/private/tmp`, pas dans le dossier du plugin : à supprimer soi-même.
2. Bash, python3, pytest dans le bac à sable : Bash et python3 oui (python3 y est le Homebrew 3.15.2, pas le 3.10 du shell). pytest non : `No module named pytest`. `/usr/bin/git` échoue (shim xcrun, cache non écrivable) ; `/opt/homebrew/bin/git` marche, et l'agent l'a trouvé seul dans un des deux bras mais pas dans l'autre. Une tâche qui lance des tests doit fournir pytest dans la fixture, ou les lancer hors du bac (moteur maison).
3. `scaffold_script` crée un dépôt git : oui (`context.scaffold_script` dans `case.yaml`, avec `--scaffold`) ; le commit « initial FIGE-777 » est lu par l'agent. Dans `prompt.md`, la clé `scaffold_script` est refusée (clés permises : schema_version, name, description, tags, plugins, runs, expected_outcome, model, max_turns, timeout_seconds, allowed_tools, disallowed_tools, artifact_publish, growthbook_overrides, append_system_prompt, env) : un cas avec scaffold s'écrit en `case.yaml` seul.
4. `--model claude-sonnet-5-5` respecté : oui. L'événement `init` de la trace donne `model: claude-sonnet-5-5` (et `claude-haiku-5-5` pour `--model haiku`).
5. Copie du plugin avec son `evals/` reconnue comme cible : oui (copie dans un autre dossier, 3 runs lancés, `suite.root` = la copie).
6. `-j 3` : trois runs partent ensemble (même `startedAt`), tous finis en 2 s, aucune erreur ni 429. Test trop petit pour mesurer le quota réel (3 runs d'un tour, 0,004 $) : ne prouve que l'absence de blocage immédiat. Le quota réel se mesure au tour d'essai C9.
7. `claude -p` avec `CLAUDE_CONFIG_DIR` neuf, `HOME` neuf et `CLAUDE_CODE_OAUTH_TOKEN` (jeton de la session lu dans le trousseau par `jeton()`) : oui, `apiKeySource: none`, résultat `success`. L'événement `init` liste les skills et plugins chargés : `toy:toyskill` et le plugin `toy` apparaissent avec `--plugin-dir`, jamais sans. Aucun skill ni agent de `~/.claude` n'apparaît. Deux pièges : (a) sous Orca, `CLAUDE_CODE_PLUGIN_DIRS` fait charger le plugin `orca-agent-view` dans le bras nu ; `env -u CLAUDE_CODE_PLUGIN_DIRS` le retire (prouvé) ; le lanceur doit nettoyer l'environnement (liste blanche, pas `ORCA_*` ni `CLAUDE_CODE_*`). (b) Le bras nu garde les skills intégrés (`design`, `design-sync`, `verify`, `debug`…) et les plugins `cc-plugin-*` intégrés : le test d'isolation compare à cette liste de base, il ne cherche pas « aucun skill ».
8. Hook SessionStart sous `CLAUDE_CONFIG_DIR` neuf + `--plugin-dir` : oui. Le flux contient les événements `hook_started` et `hook_response` de `SessionStart:startup`, le modèle cite le marqueur, le transcript sous `<CLAUDE_CONFIG_DIR>/projects/` contient le contexte injecté (pièce jointe de hook). Bras nu : marqueur absent, `AUCUN` répondu. Le même hook marche aussi dans `plugin eval` (bras avec : marqueur cité ; sans : absent).

## Autres faits relevés

- `plugin eval` n'a aucun grader qui lance un script : `regex` (cibles `trace`, `last_message`, `files`, `mock_calls`, ou `{source: file, path}`), `tool_order`, `tool_used`, `file_exists`, `llm`, `baseline`.
- Le bras sans plugin de `plugin eval` n'a pas les `cc-plugin-*` de télémétrie de la config neuve ni `design`/`design-sync` : les deux moteurs n'ont pas exactement la même base. À noter dans le registre quand on compare des résultats des deux moteurs (on ne le fait pas).
- Aucun préfixe de jeton dans les fichiers de `banc/`, `mesures/` ni du scratchpad (grep des 12 premiers caractères : 0 fichier).

## Décision : deux moteurs

Garder `eval` et `maison` derrière `lancer.py`. Raisons :
- Le vérificateur après run ne peut pas vivre dans `plugin eval` : aucun grader ne lance un script, et l'espace de travail gardé est scellé, avec chemins privés d'un dossier à nettoyer à la main, dans lequel il ne faut pas lancer git.
- pytest et git ne marchent pas tels quels dans le bac à sable de `plugin eval`.
- Le lanceur maison est prouvé de bout en bout (jeton, plugin, hook, isolation) et donne le flux `init` pour le test d'isolation.
- Le moteur `eval` reste utile pour les tâches jugées sur le texte ou la trace (regex, tool_used) : plus simple, `--runs` et ablation natifs.
