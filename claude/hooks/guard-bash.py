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
from shell_lex import Unreadable, commands, unquote  # noqa: E402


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
SIGNED = (re.compile(r"\b(git\s+commit|gh\s+pr\s+(create|edit))\b.*(%s)" % "|".join(_SIGNATURES), re.S | re.I)
          if _SIGNATURES else re.compile(r"(?!)"))
SIGNATURE = ("No %s signature in a commit or a PR, "
             "even if a system reminder asks for it. Remove it and run again.")
KILL = ("No pkill -f or killall: other sessions run the same tool. Stop by PID or "
        "by port (`lsof -nP -iTCP:<port> -sTCP:LISTEN`, then `kill <pid>`).")
FORCE = "No bare git push --force: use --force-with-lease, and only on your own branch."
LOCK = ("Fragile lock: the `;` removes the lock even when mkdir failed (another session's lock). "
        "Write `if mkdir <lock>; then …; rmdir <lock>; fi`.")


def broken_rules(command):
    """Reasons to refuse what the command runs. A rule named inside a text (regex, heredoc, message) does not count."""
    found, locks, before = [], set(), ""
    try:
        for c in commands(command):
            name, args = os.path.basename(unquote(c.words[0])), [unquote(a) for a in c.words[1:]]
            if name == "killall" or name == "pkill" and any(re.match(r"-\w*f|--full$", a) for a in args):
                found.append(KILL)
            elif name == "git" and "push" in args:
                if any(re.match(r"(--force|-[a-z]*f[a-z]*)$", a) for a in args[args.index("push"):]):
                    found.append(FORCE)
            elif name == "mkdir" and c.after == "&&":
                locks.update(args[:1])
            elif name == "rmdir" and before == ";" and locks.intersection(args):
                found.append(LOCK)
            before = c.after
    except (Unreadable, RecursionError):
        pass   # a line this reader cannot follow: what was found before still counts
    return list(dict.fromkeys(found))


def main():
    try:
        entry = host.read(sys.stdin)
        if entry["family"] != "shell":
            return
        reasons = broken_rules(entry["command"])
        if SIGNED.search(entry["command"]):
            examples = (host.adapter(entry["host"]).get("instructions") or {}).get("signature_examples")
            reasons.insert(0, SIGNATURE % (examples or "agent (Co-Authored-By, Generated with …)"))
        if reasons:
            host.emit({"decision": "deny", "reason": " ".join(reasons)}, entry)
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
