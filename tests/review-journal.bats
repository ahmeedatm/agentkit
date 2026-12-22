#!/usr/bin/env bats
# review-journal.sh: the agent command comes from AGENTKIT_AGENT_COMMAND, otherwise from the detected host's adapter,
# otherwise the Claude command. {instruction} and {folder} are replaced; a fake agent records what it receives.

bats_require_minimum_version 1.5.0
REPO_ROOT="$(cd "$BATS_TEST_DIRNAME/.." && pwd)"
REVIEW="$REPO_ROOT/claude/scripts/review-journal.sh"

setup() {
  STATE="$BATS_TEST_TMPDIR/state"
  mkdir -p "$STATE/agentkit" "$BATS_TEST_TMPDIR/bin"
  printf '2026-12-20 | learn | friction\n' > "$STATE/agentkit/journal-skills.md"
  # fake agent: one argument per line in $ARGS, a report on stdout
  cat > "$BATS_TEST_TMPDIR/bin/fake-agent" <<'SH'
#!/bin/sh
printf '%s\n' "$@" > "$ARGS"
echo "# Fake agent report"
SH
  chmod +x "$BATS_TEST_TMPDIR/bin/fake-agent"
  export ARGS="$BATS_TEST_TMPDIR/args" XDG_STATE_HOME="$STATE" PATH="$BATS_TEST_TMPDIR/bin:$PATH"
  unset AGENTKIT_AGENT_COMMAND AGENTKIT_HOST
}

@test "AGENTKIT_AGENT_COMMAND: {instruction} and {folder} are replaced, each value stays a single argument" {
  AGENTKIT_AGENT_COMMAND='fake-agent --read {instruction} --folder={folder} end' run bash "$REVIEW"
  [ "$status" -eq 0 ]
  [ "$(sed -n 1p "$ARGS")" = "--read" ]
  sed -n 2p "$ARGS" | grep -q "Apply the agentkit:learn skill, JOURNAL scope, to the file $STATE/agentkit/journal-skills.md"
  [ "$(sed -n 3p "$ARGS")" = "--folder=$STATE/agentkit" ]
  [ "$(sed -n 4p "$ARGS")" = "end" ]
  [ "$(wc -l < "$ARGS" | tr -d ' ')" -eq 4 ]
  grep -q "Fake agent" "$STATE"/agentkit/reviews/*.md
  [ "$(cat "$STATE/agentkit/journal-skills.reviewed")" = "1" ]
}

@test "without the variable, the command comes from the detected host's adapter (claude by default)" {
  cat > "$BATS_TEST_TMPDIR/bin/claude" <<'SH'
#!/bin/sh
printf '%s\n' "$@" > "$ARGS"
echo "# Report"
SH
  chmod +x "$BATS_TEST_TMPDIR/bin/claude"
  run bash "$REVIEW"
  [ "$status" -eq 0 ]
  [ "$(sed -n 1p "$ARGS")" = "-p" ]
  [ "$(sed -n 3p "$ARGS")" = "--add-dir" ]
  [ "$(sed -n 4p "$ARGS")" = "$STATE/agentkit" ]
  [ "$(sed -n 5p "$ARGS")" = "--allowedTools" ]
}

@test "a failing agent: journal not marked as reviewed, exit 1" {
  printf '#!/bin/sh\nexit 3\n' > "$BATS_TEST_TMPDIR/bin/fake-agent"
  AGENTKIT_AGENT_COMMAND='fake-agent {instruction}' run bash "$REVIEW"
  [ "$status" -eq 1 ]
  [ ! -f "$STATE/agentkit/journal-skills.reviewed" ]
}

@test "host without agent_command: warning on stderr, then fallback to the claude command" {
  cat > "$BATS_TEST_TMPDIR/bin/claude" <<'SH'
#!/bin/sh
echo "# Report"
SH
  chmod +x "$BATS_TEST_TMPDIR/bin/claude"
  AGENTKIT_HOST=agy run --separate-stderr bash "$REVIEW"
  [ "$status" -eq 0 ]
  echo "$stderr" | grep -q "no agent command for host 'agy'"
}
