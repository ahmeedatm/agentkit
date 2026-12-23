# A/B experiment: test a principle on the real config

For a "working with Claude" topic. A = the user's current config. B = A plus one change
drawn from a sourced principle. The user votes blind. Nothing touches the real config before the vote.

## 1. Define (per experiment, 1 to 3 at most)

- Principle and source: the report's fact, with its link.
- Concrete patch: targeted file in the config (e.g. `CLAUDE.md`, a rule in `rules/common/` or `rules/personal/`, an
  agent's prompt), exact text added or removed. No "shorten the prompt" without the diff.
- Criterion stated BEFORE launching, observable (e.g. "answers without the useless clarification question").
- Tasks: 2 or 3, representative, chosen among what the user does (a bug fix in a
  small repo, a review answer, a design question). No side effects: read-only,
  never a write in a real repo, a push, a ticket or a message.

## 2. Cost and agreement

Announce: tasks × 2 configs = N `claude -p` calls, model (the cheapest that stays representative,
`--model haiku` by default), estimated cost. `AskUserQuestion` "Do we launch?" (yes / no / I'll correct it).
No `yes`: nothing is launched. Above ~$0.50: the user's explicit agreement.

## 3. Isolated copy

Pitfalls, proven on 2026-12-05:

- Claude Code does not load a `CLAUDE.md` located in a session scratchpad: the copy goes in `/tmp`.
- `~/.claude` and Orca profiles contain symlinks: copy with `-L`, otherwise a
  patch on the copy changes the real file.
- The hooks in `settings.json` and their scripts hardcode `~/.claude/`: rewrite those paths
  in every text file of the copy, otherwise its hooks write into the real `jev/` and logs.
- Every Bash call starts from a fresh shell: `$AB` and the functions live in `$AB/env.sh`, sourced
  on every call.
- `claude -p` keeps the copied `permissions.allow`: `run_ab` forbids writing (Write, Edit, Bash)
  by default. A task that needs it says so in the protocol, and the user accepts it with the cost.
- The login token lives in the keychain, indexed by the config folder: a copy arrives
  "Not logged in". The session's token is passed through `CLAUDE_CODE_OAUTH_TOKEN`, read in a subshell,
  never displayed nor written to a file.

```bash
AB=/tmp/ab-$(date +%s); mkdir -p "$AB/A" "$AB/B" "$AB/work" "$AB/out"
for v in A B; do
  rsync -aL \
    --exclude='projects/' --exclude='.env' --exclude='*.env' --exclude='.credentials*' \
    --exclude='history*' --exclude='.trash/' --exclude='memory/' --exclude='*memory*' \
    --exclude='*token*' --exclude='*secret*' --exclude='sessions/' --exclude='shell-snapshots/' \
    --exclude='todos/' --exclude='statsig/' --exclude='*.jsonl' --exclude='backups/' \
    ~/.claude/ "$AB/$v/"
  grep -rlI '\.claude/' "$AB/$v" | while IFS= read -r f; do
    sed -i '' -E -e "s#~/\.claude/#$AB/$v/#g" -e "s#\\\$HOME/\.claude/#$AB/$v/#g" \
      -e "s#\\\$\{HOME\}/\.claude/#$AB/$v/#g" -e "s#/Users/[^/\"' ]+/\.claude/#$AB/$v/#g" "$f"
  done
done
cat > "$AB/env.sh" <<EOF
AB=$AB
EOF
cat >> "$AB/env.sh" <<'EOF'
token() {  # token of the current session's config, never displayed
  local dir="${CLAUDE_CONFIG_DIR:-$HOME/.claude}" svc="Claude Code-credentials"
  [ -n "$CLAUDE_CONFIG_DIR" ] && svc="$svc-$(printf %s "$dir" | shasum -a 256 | cut -c1-8)"
  security find-generic-password -s "$svc" -a "$USER" -w | python3 -I -c 'import sys,json;print(json.load(sys.stdin)["claudeAiOauth"]["accessToken"])'
}
run_ab() {  # run_ab <A|B> <output file> <prompt> [forbidden tools]
  (cd "$AB/work" && CLAUDE_CODE_OAUTH_TOKEN="$(token)" CLAUDE_CONFIG_DIR="$AB/$1" \
    claude -p "$3" --model haiku --output-format text \
    --disallowedTools "${4:-Write Edit NotebookEdit Bash}" < /dev/null > "$2")
}
EOF
echo "$AB"
```

Note the returned path: every following Bash call starts with `source /tmp/ab-<n>/env.sh`.

Reread the copied list (`find "$AB/A" -maxdepth 2`): a token, a `.env` or a memory left
inside gets removed. `grep -rlI '\.claude/' "$AB/A" | xargs grep -l "$HOME/\.claude/\|~/\.claude/"` returns nothing.
Apply the patch ONLY in `"$AB/B/"` (real file, not a link: `test ! -L`).

Proof of isolation before the first real run (cost ~zero): put a unique marker in
`$AB/B/CLAUDE.md`, then `run_ab B "$AB/out/proof.txt" "Quote the MARKER- marker from your instructions, otherwise NONE."`.
Expected: the answer quotes the marker; `grep -r <marker> ~/.claude` finds nothing; the real
`~/.claude/jev/decisions.jsonl` does not contain the proof prompt. A single gap: stop and
tell the user. Token refused (401, it lasts a few hours): say so, do not look for another one.

## 4. Launch

For each task, A and B with the same prompt, from a throwaway work folder (not a real repo):

```bash
source /tmp/ab-<n>/env.sh
run_ab A "$AB/out/t1-A.txt" "<task>"
run_ab B "$AB/out/t1-B.txt" "<task>"
```

Both in parallel (background Bash, `wait-until.sh`), never without a maximum delay.

## 5. Blind vote

1. Per task, draw at random which output is "1" (`python3 -I -c 'import random;print(random.random()<.5)'`),
   keep the mapping table to yourself.
2. Show both outputs labeled "Answer 1" and "Answer 2", without saying which one is B,
   with the criterion of step 1.
3. `AskUserQuestion` per task: "Which one best meets the criterion?" options "1", "2", "Tie".
4. Reveal the table after the last vote. Count: B wins if it prevails on the majority of
   tasks without losing on a critical task; otherwise A stays.

No automatic judge: the user alone decides.

## 6. Next

- B wins: invoke the `agentkit:learn` skill with the patch and the source, so the rule goes into the
  existing rules (rewrite or merge). Nothing is applied before this vote.
- A wins or tie: say so, change nothing. Record the result in the research note
  ("Experiments" section: patch, criterion, vote).

## 7. Cleanup

After the vote and the record: `source /tmp/ab-<n>/env.sh && [ -n "$AB" ] && rm -rf "$AB"`, and
every `claude -p` process still alive stopped by its PID (never `pkill -f`).
