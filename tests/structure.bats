#!/usr/bin/env bats
# Repository structure: valid plugin, no chezmoi name, executable bits, generation up to date.

REPO="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"

@test "no chezmoi name in the repository" {
  run bash -c "git -C '$REPO' ls-files | grep -E '(^|/)(dot_|private_|executable_|symlink_)|\.tmpl\$'"
  [ "$status" -eq 1 ]
}

@test "claude plugin validate claude/ passes" {
  command -v claude >/dev/null || skip "claude not installed"
  run claude plugin validate "$REPO/claude"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "marketplace.json names agentkit and points to ./claude" {
  run python3 -c "import json,sys; d=json.load(open('$REPO/.claude-plugin/marketplace.json')); p=d['plugins'][0]; assert d['name']=='agentkit' and p['name']=='agentkit' and p['source']=='./claude'"
  [ "$status" -eq 0 ]
}

@test "no .sh script or bin/ binary without the executable bit" {
  run bash -c "cd '$REPO' && for f in \$(find claude -type f -name '*.sh') claude/bin/installer.py claude/bin/agentkit-hook-bridge claude/bin/ide; do [ -x \"\$f\" ] || echo \"\$f\"; done"
  [ -z "$output" ] || { echo "$output"; false; }
}

@test "generation is up to date" {
  run python3 "$REPO/tools/generate.py" --check
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "no personal detail (leak-check)" {
  run "$REPO/tests/leak-check.sh"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "no Claude name in the source (neutral text)" {
  run "$REPO/tests/neutral-text.sh"
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "neutral-text refuses an added TaskCreate" {
  cd "$REPO"
  printf 'Use %s for the list.\n' TaskCreate > .rulesync/test-name-file.md
  git add .rulesync/test-name-file.md
  run tests/neutral-text.sh
  git rm -qf --cached .rulesync/test-name-file.md; rm -f .rulesync/test-name-file.md
  [ "$status" -eq 1 ]
}

@test "neutral-text refuses an exception without a reason" {
  cd "$REPO"
  cp tests/neutral-text.allow "$BATS_TEST_TMPDIR/allow"
  printf '^\\.rulesync/models\\.json$\n' > tests/neutral-text.allow
  run tests/neutral-text.sh
  cp "$BATS_TEST_TMPDIR/allow" tests/neutral-text.allow
  [ "$status" -eq 1 ]
  [[ "$output" == *"without a reason"* ]]
}

@test "leak-check refuses an added personal detail" {
  cd "$REPO"
  printf 'ssh %s ls\n' nas > leak-test-file.txt
  git add leak-test-file.txt
  run tests/leak-check.sh
  git rm -qf --cached leak-test-file.txt; rm -f leak-test-file.txt
  [ "$status" -eq 1 ]
}

@test "leak-check refuses private tool names" {
  cd "$REPO"
  # The terms are split with empty quotes: this file is itself scanned by leak-check.
  for term in 's''f' 's''f-relay' 's''f_passeur' 'N''AS' 'the v''ault' 'V''ault/notes' 'AGENTKIT_V''AULT' 'find_v''ault' 'agentkit-per''so' \
    'x (s''f)' 'mon-v''ault' 'mon-v''ault/notes'; do
    printf '%s\n' "$term" > leak-test-file.txt
    git add leak-test-file.txt
    run tests/leak-check.sh
    git rm -qf --cached leak-test-file.txt; rm -f leak-test-file.txt
    [ "$status" -eq 1 ] || { echo "not refused: $term"; false; }
  done
  printf '%s\n' 'bin/private-index' 'AGENTKIT_CONFIG' 'transfer' > leak-test-file.txt
  git add leak-test-file.txt
  run tests/leak-check.sh
  git rm -qf --cached leak-test-file.txt; rm -f leak-test-file.txt
  [ "$status" -eq 0 ] || { echo "$output"; false; }
}

@test "pre-push refuses another history, alone or merged into the current one" {
  cd "$BATS_TEST_TMPDIR"
  git init -q r && cd r
  g() { git -c user.name=t -c user.email=t@example.invalid -c commit.gpgsign=false "$@"; }
  g commit -q --allow-empty -m new
  git update-ref refs/remotes/origin/main HEAD
  new="$(git rev-parse HEAD)"
  old="$(g commit-tree -m old "$(git rev-parse HEAD^{tree})")"
  run bash "$REPO/.githooks/pre-push" <<< "refs/heads/a $new refs/heads/a 0000000000000000000000000000000000000000"
  [ "$status" -eq 0 ]
  run bash "$REPO/.githooks/pre-push" <<< "refs/heads/b $old refs/heads/b 0000000000000000000000000000000000000000"
  [ "$status" -eq 1 ]
  merged="$(g commit-tree -m merged -p "$new" -p "$old" "$(git rev-parse HEAD^{tree})")"
  run bash "$REPO/.githooks/pre-push" <<< "refs/heads/c $merged refs/heads/c 0000000000000000000000000000000000000000"
  [ "$status" -eq 1 ]
  run bash "$REPO/.githooks/pre-push" <<< "(delete) 0000000000000000000000000000000000000000 refs/heads/b $old"
  [ "$status" -eq 0 ]
}
