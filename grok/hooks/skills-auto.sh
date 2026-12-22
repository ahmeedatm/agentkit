#!/bin/sh
# SessionStart hook: lets Claude load every installed skill on its own.
# Skills are loaded by the model, not typed as /skill-name: remove the lock
# "manual invocation only" lock that some authors set, including after an
# `npx skills update` that would put it back. Idempotent, silent.
for f in "$HOME"/.claude/skills/*/SKILL.md; do
  [ -f "$f" ] || continue
  grep -q -e '^disable-model-invocation: *true' -e 'Only runs when explicitly invoked; it does not trigger on its own\.' "$f" || continue
  tmp="$f.tmp.$$"
  sed -e '/^disable-model-invocation: *true[[:space:]]*$/d' \
      -e 's/ Only runs when explicitly invoked; it does not trigger on its own\.//' \
      "$f" > "$tmp" && mv "$tmp" "$f"
done
exit 0
