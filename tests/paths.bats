#!/usr/bin/env bats
# Paths: no trace of the old installation left, every command of hooks.json goes through ${CLAUDE_PLUGIN_ROOT}.

REPO="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"

@test "no ~/.claude/{plugins-local,hooks,scripts,rules} in the repository" {
  run bash -c "git -C '$REPO' grep -nE '(~|\\\$HOME|\\\$\\{HOME\\})/\\.claude/(plugins-local|hooks|scripts|rules)' -- . ':!tools/extraction' ':!tests/paths.bats' ':!tests/parity.sh'"
  [ "$status" -eq 1 ] || { echo "$output"; false; }
}

@test "every command of hooks.json uses \${CLAUDE_PLUGIN_ROOT}" {
  run python3 -c "
import json
d=json.load(open('$REPO/claude/hooks/hooks.json')); d=d.get('hooks',d)
bad=[h['command'] for gs in d.values() for g in gs for h in g['hooks'] if '\${CLAUDE_PLUGIN_ROOT}' not in h['command']]
print('\n'.join(bad)); raise SystemExit(1 if bad else 0)"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "injected rules no longer contain the plugin variable in context.py output" {
  run python3 -c "
import importlib.util
s=importlib.util.spec_from_file_location('c','$REPO/claude/hooks/context.py'); c=importlib.util.module_from_spec(s); s.loader.exec_module(c)
assert all('\${CLAUDE_PLUGIN_ROOT}' not in t for _, t in c.rules(c.ROOT, ('common',)))"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "workflows quote the stable path, not the plugin variable" {
  run bash -c "grep -l 'CLAUDE_PLUGIN_ROOT' '$REPO'/claude/workflows/*.js"
  [ "$status" -eq 1 ]
}
