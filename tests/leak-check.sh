#!/usr/bin/env bash
# Refuses any personal detail (vault, machines, IPs, employer) in the public repository. Exit 0 = clean.
set -u
cd "$(git rev-parse --show-toplevel)"
# patterns.local (not committed): details specific to the author's machine, not published either
patterns=tests/leak-check.patterns
if [ -f tests/leak-check.patterns.local ]; then patterns=$(mktemp); cat tests/leak-check.patterns tests/leak-check.patterns.local > "$patterns"; fi
leaks=$(git grep -IEn -f "$patterns" -- . ':!.gitleaks.toml' | awk '
  BEGIN { FS = "\t"; n = 0 }
  FILENAME == ARGV[1] {
    if ($0 ~ /^#/ || $0 ~ /^[[:space:]]*$/) next
    n++; path[n] = $1; pattern[n] = (NF >= 3 ? $2 : "")
    next
  }
  {
    i1 = index($0, ":"); p = substr($0, 1, i1 - 1); rest = substr($0, i1 + 1)
    i2 = index(rest, ":"); text = substr(rest, i2 + 1)
    for (k = 1; k <= n; k++) {
      if (p ~ path[k] && (pattern[k] == "" || text ~ pattern[k])) next
    }
    print
  }
' tests/leak-check.allow -)
if [ -n "$leaks" ]; then echo "$leaks" | cut -c1-200; echo "leak-check: $(echo "$leaks" | wc -l | tr -d ' ') personal line(s)" >&2; exit 1; fi
echo "leak-check: clean"
