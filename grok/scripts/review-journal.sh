#!/usr/bin/env bash
# Review of the skills friction journal: proposes, modifies no rule.
#
#   review-journal.sh
#
# Journal: ${XDG_STATE_HOME:-~/.local/state}/agentkit/journal-skills.md
# No new line since the last review -> exit 0, agent not called.
# Otherwise: the agent (learn skill, JOURNAL scope) writes the report into
# ${XDG_STATE_HOME}/agentkit/reviews/YYYY-MM-DD.md, then the journal is marked as reviewed
# (line count in journal-skills.reviewed). Agent failure -> journal not marked, exit 1.
#
# Agent command: ${AGENTKIT_AGENT_COMMAND}, otherwise `agent_command` of the detected host's adapter
# (bin/adapter), otherwise the Claude command below. Words separated by spaces; {instruction} and {folder}
# are replaced by the instruction and the journal folder (one word each, not split again).

set -u
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"

base="${XDG_STATE_HOME:-$HOME/.local/state}/agentkit"
journal="$base/journal-skills.md"
mark="$base/journal-skills.reviewed"

[ -f "$journal" ] || exit 0
total=$(wc -l < "$journal" | tr -d ' ')
reviewed=0
[ -f "$mark" ] && reviewed=$(tr -d ' \n' < "$mark")
case "$reviewed" in ''|*[!0-9]*) reviewed=0 ;; esac
[ "$total" -gt "$reviewed" ] || exit 0

mkdir -p "$base/reviews"
report="$base/reviews/$(date +%Y-%m-%d).md"
tmp="$report.tmp.$$"
trap 'rm -f "$tmp"' EXIT

instruction="Apply the agentkit:learn skill, JOURNAL scope, to the file $journal (lines $((reviewed + 1)) to $total). \
Only propose: answer with a Markdown report, do not modify any rule or file."

# Non-interactive: read only, with access to the journal folder (outside the current folder).
model="${AGENTKIT_AGENT_COMMAND:-}"
[ -n "$model" ] || model="$(python3 "$(dirname "$0")/../bin/adapter" - agent_command 2>/dev/null)"
if [ -z "$model" ]; then
  echo "review-journal.sh: no agent command for host '$(python3 "$(dirname "$0")/../bin/adapter" - name 2>/dev/null || echo unknown)' (agent_command missing): falling back to claude -p" >&2
fi
[ -n "$model" ] || model='claude -p {instruction} --add-dir {folder} --allowedTools Read Grep Glob Skill'
# Replaces every occurrence of $2 in $1 with $3 (no replacement pattern: `&` and `\` stay as they are).
replace_match() {
  local remainder="$1" key="$2" val="$3" output=""
  while [[ "$remainder" == *"$key"* ]]; do
    output+="${remainder%%"$key"*}$val"
    remainder="${remainder#*"$key"}"
  done
  printf '%s' "$output$remainder"
}
read -ra words <<< "$model"
command=()
for word in "${words[@]}"; do
  word="$(replace_match "$word" '{folder}' "$base")"
  command+=("$(replace_match "$word" '{instruction}' "$instruction")")
done

if ! "${command[@]}" > "$tmp" || [ ! -s "$tmp" ]; then
  echo "review-journal.sh: ${command[0]} failed or returned nothing, journal not marked as reviewed" >&2
  exit 1
fi
cat "$tmp" >> "$report"
echo "$total" > "$mark"
echo "Report: $report ($((total - reviewed)) lines reviewed)"
