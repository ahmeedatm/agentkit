#!/usr/bin/env bats
# Structure du dépôt : plugin valide, aucun nom chezmoi, bits d'exécution, génération à jour.

REPO="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"

@test "aucun nom chezmoi dans le dépôt" {
  run bash -c "git -C '$REPO' ls-files | grep -E '(^|/)(dot_|private_|executable_|symlink_)|\.tmpl\$'"
  [ "$status" -eq 1 ]
}

@test "claude plugin validate claude/ passe" {
  command -v claude >/dev/null || skip "claude absent"
  run claude plugin validate "$REPO/claude"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "marketplace.json nomme agentkit et pointe sur ./claude" {
  run python3 -c "import json,sys; d=json.load(open('$REPO/.claude-plugin/marketplace.json')); p=d['plugins'][0]; assert d['name']=='agentkit' and p['name']=='agentkit' and p['source']=='./claude'"
  [ "$status" -eq 0 ]
}

@test "aucun script .sh ni binaire de bin/ sans bit d'exécution" {
  run bash -c "cd '$REPO' && for f in \$(find claude -type f -name '*.sh') claude/bin/installer.py claude/bin/agentkit-hook-bridge claude/bin/ide; do [ -x \"\$f\" ] || echo \"\$f\"; done"
  [ -z "$output" ] || { echo "$output"; false; }
}

@test "la génération est à jour" {
  run python3 "$REPO/tools/generer.py" --check
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "aucun détail perso (anti-fuite)" {
  run "$REPO/tests/anti-fuite.sh"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "l'anti-fuite refuse un détail perso ajouté" {
  cd "$REPO"
  printf 'ssh %s ls\n' nas > fichier-test-fuite.txt
  git add fichier-test-fuite.txt
  run tests/anti-fuite.sh
  git rm -qf --cached fichier-test-fuite.txt; rm -f fichier-test-fuite.txt
  [ "$status" -eq 1 ]
}
