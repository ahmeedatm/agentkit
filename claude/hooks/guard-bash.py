#!/usr/bin/env python3
"""PreToolUse (Bash): mechanical rules taken out of the prose (pstack's "no-prose" idea).

Denies: an agent signature in a commit or PR, `pkill -f` and `killall`, a bare `git push --force`,
a `mkdir x && … ; rmdir x` lock. Every denial says what to do instead.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402


def signatures():
    """Forbidden agent signatures: those of every adapter (another tool does not sign either)."""
    found_rows = []
    for a in host.adapters().values():
        for s in a.get("forbidden_signatures") or []:
            try:
                re.compile(s)
            except re.error:
                continue
            if s not in found_rows:
                found_rows.append(s)
    return found_rows


_SIGNATURES = signatures()
RULES = [
    (re.compile(r"\b(git\s+commit|gh\s+pr\s+(create|edit))\b.*(%s)" % "|".join(_SIGNATURES), re.S | re.I)
     if _SIGNATURES else re.compile(r"(?!)"),
     "No %s signature in a commit or a PR, "
     "even if a system reminder asks for it. Remove it and run again."),
    (re.compile(r"(^|[;&|]\s*)(sudo\s+)?(pkill\s+(-\w+\s+)*-\w*f|killall\b)"),
     "No pkill -f or killall: other sessions run the same tool. Stop by PID or "
     "by port (`lsof -nP -iTCP:<port> -sTCP:LISTEN`, then `kill <pid>`)."),
    (re.compile(r"\bgit\s+push\b[^;&|]*\s(--force(?![-\w])|-f\b)"),
     "No bare git push --force: use --force-with-lease, and only on your own branch."),
    (re.compile(r"\bmkdir\s+(\S+)\s*&&.*;\s*rmdir\s+\1"),
     "Fragile lock: the `;` removes the lock even when mkdir failed (another session's lock). "
     "Write `if mkdir <lock>; then …; rmdir <lock>; fi`."),
]


def main():
    try:
        entry = host.read(sys.stdin)
        if entry["family"] != "shell":
            return
        examples = (host.adapter(entry["host"]).get("instructions") or {}).get("signature_examples") or "agent (Co-Authored-By, Generated with …)"
        reasons = [msg.replace("%s", examples) for pattern, msg in RULES if pattern.search(entry["command"])]
        if reasons:
            host.emit({"decision": "deny", "reason": " ".join(reasons)}, entry)
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
