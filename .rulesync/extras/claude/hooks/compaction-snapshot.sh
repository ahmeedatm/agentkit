#!/bin/bash
# Snapshot before compaction (taken from context-mode, 2026-10-21).
# PreCompact: writes ~/.claude/snapshots/<session_id>.md (cwd, git, latest requests, edited files).
# SessionStart (source=compact): reinjects this snapshot as additional context.
# Never blocking: any error exits 0 without printing anything.
trap 'exit 0' ERR
set +e

DIR="$HOME/.claude/snapshots"
INPUT="$(cat)"

# Extracts a field from the input JSON; empty if absent or unreadable.
field() { printf '%s' "$INPUT" | python3 -I -c 'import json,sys
try: print(json.load(sys.stdin).get(sys.argv[1]) or "")
except Exception: pass' "$1" 2>/dev/null; }

EVENT="$(field hook_event_name)"
SID="$(field session_id | tr -cd 'A-Za-z0-9_-')"
[ -n "$SID" ] || exit 0
FILE="$DIR/$SID.md"

# Purge: snapshots older than 7 days.
purge() { [ -d "$DIR" ] && find "$DIR" -maxdepth 1 -name '*.md' -mtime +7 -exec rm {} + 2>/dev/null; }

case "$EVENT" in
PreCompact)
  mkdir -p "$DIR" 2>/dev/null || exit 0
  CWD="$(field cwd)"; TRANSCRIPT="$(field transcript_path)"
  {
    echo "# Snapshot before compaction ($(date '+%Y-%m-%d %H:%M'))"
    echo "- cwd: ${CWD:-unknown}"
    if [ -n "$CWD" ] && git -C "$CWD" rev-parse --git-dir >/dev/null 2>&1; then
      echo "- branch: $(git -C "$CWD" branch --show-current 2>/dev/null)"
      echo "- git status (15 lines max):"
      git -C "$CWD" status --short 2>/dev/null | head -15 | cut -c1-160 | sed 's/^/    /'
    fi
    if [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ]; then
      python3 -I - "$TRANSCRIPT" <<'PY' 2>/dev/null
import json, re, sys
# Masks the most common secrets before writing a message excerpt.
# "mot de passe" is user input (French for password).
SECRET = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9]{8,}|github_pat_\w+|xox[a-z]-[\w-]+|AKIA[0-9A-Z]{12,}|Bearer\s+\S+|(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{32,}|(?i:(?:password|passwd|mot de passe|token|secret|api[_-]?key)\s*[:=]\s*\S+))")
asks, files = [], []
for line in open(sys.argv[1], errors="replace"):
    try: d = json.loads(line)
    except Exception: continue
    m = d.get("message")
    if not isinstance(m, dict) or d.get("isSidechain"): continue
    c = m.get("content")
    if d.get("type") == "user" and not d.get("isMeta"):
        if isinstance(c, list):
            c = " ".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
        if isinstance(c, str):
            t = " ".join(c.split())
            if t and not t.startswith("<"): asks.append(SECRET.sub("[masked]", t)[:240])
    elif d.get("type") == "assistant" and isinstance(c, list):
        for b in c:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                p = (b.get("input") or {}).get("file_path") or (b.get("input") or {}).get("notebook_path")
                if isinstance(p, str): files.append(p[:200])
files = list(dict.fromkeys(reversed(files)))[:20][::-1]
print("- latest user requests (5 max):")
for a in asks[-5:]: print("    - " + a)
print("- edited files (20 max, oldest to newest):")
for f in files: print("    - " + f)
PY
    fi
  } 2>/dev/null | head -60 > "$FILE.tmp" && mv "$FILE.tmp" "$FILE"
  purge
  exit 0
  ;;
SessionStart)
  purge
  [ "$(field source)" = "compact" ] && [ -r "$FILE" ] || exit 0
  python3 -I - "$FILE" <<'PY' 2>/dev/null
import json, sys
txt = open(sys.argv[1], errors="replace").read()
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
  "additionalContext": "Session state just before compaction (automatic snapshot):\n" + txt}}, ensure_ascii=False))
PY
  exit 0
  ;;
esac
exit 0
