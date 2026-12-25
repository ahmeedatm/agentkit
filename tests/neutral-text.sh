#!/usr/bin/env bash
# Refuses any name of Claude, its models or its tools in the source (the text stays neutral). Exit 0 = clean.
# The names live in .rulesync/adapters/; any other offending file is listed in neutral-text.allow with its reason.
set -u
cd "$(git rev-parse --show-toplevel)"
allow=tests/neutral-text.allow
code=0
rules=$(grep -v '^#' "$allow" | grep -v '^$')
# an exception without a written reason fails
without=$(echo "$rules" | awk -F'\t' '$2 ~ /^[[:space:]]*$/ {print}')
if [ -n "$without" ]; then echo "$without" | cut -c1-200; echo "neutral-text: exception without a reason" >&2; code=1; fi
re=$(echo "$rules" | cut -f1 | paste -sd'|' -)
re=${re:-^$}
tmp=$(mktemp)
brut=$(git grep -IEn -f tests/neutral-text.patterns -- .rulesync tools agentkit-tasks install.sh install.ps1 ':!.rulesync/adapters' ':!agentkit-tasks/.orca')
# ${CLAUDE_PLUGIN_ROOT} is tolerated: variable read by Claude and set as an alias by Grok, replaced by the generator for the other outputs
# Same for one variable in one file: the exact name T3 Code sets on the agents it starts (channel detection)
brut=$(echo "$brut" | sed -E '/^\.rulesync\/extras\/claude\/hooks\/context\.py:/ s/CLAUDE_CODE_ENTRYPOINT/T3_ENTRYPOINT/g')
echo "$brut" | sed -E 's/^[^:]*:[0-9]+://; s/\$\{CLAUDE_PLUGIN_ROOT\}//g' | grep -En -f tests/neutral-text.patterns | cut -d: -f1 > "$tmp"
found=$(echo "$brut" | awk -v f="$tmp" 'BEGIN{while((getline l < f)>0) k[l]=1} k[NR]')
rm -f "$tmp"
leaks=$(echo "$found" | awk -F: -v re="$re" 'NF && $1 !~ re {print}')
# an exception that no longer matches any line fails
files=$(echo "$found" | cut -d: -f1 | sort -u)
while IFS= read -r pattern; do
  [ -z "$pattern" ] && continue
  echo "$files" | grep -Eq "$pattern" || { echo "stale exception: $pattern" >&2; code=1; }
done < <(echo "$rules" | cut -f1)
if [ -n "$leaks" ]; then echo "$leaks" | cut -c1-200; echo "neutral-text: $(echo "$leaks" | wc -l | tr -d ' ') line(s) name Claude" >&2; code=1; fi
[ $code -eq 0 ] && echo "neutral-text: clean"
exit $code
