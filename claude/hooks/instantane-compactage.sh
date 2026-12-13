#!/bin/bash
# Instantané avant compactage (repris de context-mode, 2026-10-21).
# PreCompact : écrit ~/.claude/instantanes/<session_id>.md (cwd, git, dernières demandes, fichiers édités).
# SessionStart (source=compact) : réinjecte cet instantané en contexte additionnel.
# Jamais bloquant : toute erreur sort en 0 sans rien afficher.
trap 'exit 0' ERR
set +e

DIR="$HOME/.claude/instantanes"
INPUT="$(cat)"

# Extrait un champ du JSON d'entrée ; vide si absent ou illisible.
champ() { printf '%s' "$INPUT" | python3 -I -c 'import json,sys
try: print(json.load(sys.stdin).get(sys.argv[1]) or "")
except Exception: pass' "$1" 2>/dev/null; }

EVENT="$(champ hook_event_name)"
SID="$(champ session_id | tr -cd 'A-Za-z0-9_-')"
[ -n "$SID" ] || exit 0
FILE="$DIR/$SID.md"

# Purge : instantanés de plus de 7 jours.
purger() { [ -d "$DIR" ] && find "$DIR" -maxdepth 1 -name '*.md' -mtime +7 -exec rm {} + 2>/dev/null; }

case "$EVENT" in
PreCompact)
  mkdir -p "$DIR" 2>/dev/null || exit 0
  CWD="$(champ cwd)"; TRANSCRIPT="$(champ transcript_path)"
  {
    echo "# Instantané avant compactage ($(date '+%Y-%m-%d %H:%M'))"
    echo "- cwd : ${CWD:-inconnu}"
    if [ -n "$CWD" ] && git -C "$CWD" rev-parse --git-dir >/dev/null 2>&1; then
      echo "- branche : $(git -C "$CWD" branch --show-current 2>/dev/null)"
      echo "- git status (15 lignes max) :"
      git -C "$CWD" status --short 2>/dev/null | head -15 | cut -c1-160 | sed 's/^/    /'
    fi
    if [ -n "$TRANSCRIPT" ] && [ -r "$TRANSCRIPT" ]; then
      python3 -I - "$TRANSCRIPT" <<'PY' 2>/dev/null
import json, re, sys
# Masque les secrets les plus courants avant d'écrire un extrait de message.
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
            if t and not t.startswith("<"): asks.append(SECRET.sub("[masqué]", t)[:240])
    elif d.get("type") == "assistant" and isinstance(c, list):
        for b in c:
            if isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                p = (b.get("input") or {}).get("file_path") or (b.get("input") or {}).get("notebook_path")
                if isinstance(p, str): files.append(p[:200])
files = list(dict.fromkeys(reversed(files)))[:20][::-1]
print("- dernières demandes de l'utilisateur (5 max) :")
for a in asks[-5:]: print("    - " + a)
print("- fichiers édités (20 max, du plus ancien au plus récent) :")
for f in files: print("    - " + f)
PY
    fi
  } 2>/dev/null | head -60 > "$FILE.tmp" && mv "$FILE.tmp" "$FILE"
  purger
  exit 0
  ;;
SessionStart)
  purger
  [ "$(champ source)" = "compact" ] && [ -r "$FILE" ] || exit 0
  python3 -I - "$FILE" <<'PY' 2>/dev/null
import json, sys
txt = open(sys.argv[1], errors="replace").read()
print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart",
  "additionalContext": "État de la session juste avant le compactage (instantané automatique) :\n" + txt}}, ensure_ascii=False))
PY
  exit 0
  ;;
esac
exit 0
