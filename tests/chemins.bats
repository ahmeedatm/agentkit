#!/usr/bin/env bats
# Chemins : plus aucune trace de l'ancienne installation, chaque commande de hooks.json passe par ${CLAUDE_PLUGIN_ROOT}.

REPO="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"

@test "aucun ~/.claude/{plugins-local,hooks,scripts,rules} dans le dépôt" {
  run bash -c "git -C '$REPO' grep -nE '(~|\\\$HOME|\\\$\\{HOME\\})/\\.claude/(plugins-local|hooks|scripts|rules)' -- . ':!tools/extraction' ':!chemins-avant-apres.tsv' ':!tests/chemins.bats' ':!tests/parite-avant-apres.sh' ':!banc'"
  [ "$status" -eq 1 ] || { echo "$output"; false; }
}

@test "chaque commande de hooks.json utilise \${CLAUDE_PLUGIN_ROOT}" {
  run python3 -c "
import json
d=json.load(open('$REPO/claude/hooks/hooks.json')); d=d.get('hooks',d)
mauvais=[h['command'] for gs in d.values() for g in gs for h in g['hooks'] if '\${CLAUDE_PLUGIN_ROOT}' not in h['command']]
print('\n'.join(mauvais)); raise SystemExit(1 if mauvais else 0)"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "les règles injectées ne contiennent plus la variable du plugin à la sortie de contexte.py" {
  run python3 -c "
import importlib.util
s=importlib.util.spec_from_file_location('c','$REPO/claude/hooks/contexte.py'); c=importlib.util.module_from_spec(s); s.loader.exec_module(c)
assert all('\${CLAUDE_PLUGIN_ROOT}' not in t for _, t in c.regles(c.RACINE, ('commun',)))"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "les workflows citent le chemin stable, pas la variable du plugin" {
  run bash -c "grep -l 'CLAUDE_PLUGIN_ROOT' '$REPO'/claude/workflows/*.js"
  [ "$status" -eq 1 ]
}
