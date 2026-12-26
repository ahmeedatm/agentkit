#!/usr/bin/env python3
"""PreToolUse (monitoring, background shell): denies a wait loop without a maximum delay, and a long fixed pause.

A `while true` / `until` loop that turns every error into "not done yet"
runs until the task times out. wait-until.sh, or an explicit bound, is required.
A pause of 60 s or more, first or after another command, lasts the full time even when the result is ready:
the check goes in wait-until.sh, which stops as soon as it is.
Hosts: every host with a shell or monitoring tool except Grok (manifest, `hosts` in hooks-manifest.json). A host whose
monitoring tool is not in hooks.json does not launch it. It still reads the normalized entry (host.read), so a
native, Grok or v2 payload works.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402
from shell_lex import Unreadable, commands  # noqa: E402

BOUNDED = re.compile(r"wait-until\.sh|\bSECONDS\b|\bdeadline\b|\btimeout\b|\$\(seq\b|\bdate \+%s\b")
LOOP = re.compile(r"\bwhile\s+(true|:)\b|\buntil\b")

DURATION = re.compile(r"(\d+(?:\.\d+)?)([smhd]?)$")
UNITS = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}
MAX_PAUSE = 60   # seconds; shorter pauses let a service settle


def long_pause(cmd):
    """True if the command line itself stops for a fixed pause of MAX_PAUSE seconds or more. Not a pause: a loop, a
    subshell, a detached `sleep 600 &` with no `wait` after it, a time limit (`server & sleep 90; kill $!`)."""
    try:
        steps = [c for c in commands(cmd) if not c.nested and not c.looped]
    except (Unreadable, RecursionError):
        return False
    for i, c in enumerate(steps):
        d = DURATION.match(c.words[1]) if c.words[0] == "sleep" and len(c.words) > 1 else None
        later = {s.words[0] for s in steps[i + 1:]}
        if d and float(d.group(1)) * UNITS[d.group(2)] >= MAX_PAUSE and "kill" not in later \
                and (c.after != "&" or "wait" in later):
            return True
    return False


def refusal_reason(entry):
    """Reason for the denial of a normalized entry, or None."""
    cmd = entry["command"]
    # `pgrep -f <pattern>` sees its own command line (which contains the pattern): the wait never ends.
    if re.search(r"wait-until\.sh", cmd) and re.search(r"\bpgrep\s+(-\w*\s+)*-\w*f", cmd):
        return ("`pgrep -f` in a wait check matches its own line: the wait never ends. "
                "Wait for a PID: `wait-until.sh ... -- bash -c '! kill -0 <pid> 2>/dev/null'`. "
                "Rule: ~/.local/share/agentkit/rules/common/waiting.md")
    # ~/.zshrc holds the tokens: sourcing it without cutting its output can print them.
    for m in re.finditer(r"(?:\bsource|(?:^|[;&|(]\s*)\.)\s+(?:~|\$HOME)/\.zshrc([^;&|\n]*)", cmd):
        if not re.search(r">\s*/dev/null", m.group(1)):
            return ("`source ~/.zshrc` without redirection can print the tokens. "
                    "Write `source ~/.zshrc >/dev/null 2>&1`.")
    if entry["family"] == "shell" and long_pause(cmd):
        return ("Fixed pause: it lasts the full time even when the result is ready sooner. Wait for the result itself: "
                "`~/.local/share/agentkit/scripts/wait-until.sh --timeout <s> --interval 15 -- <check>` "
                "(check: exit 0 done, 1 in progress, 2 error). In the foreground, set the tool timeout above --timeout; "
                "beyond 540 s, run it in the background. "
                "A command started in the background already notifies at its end: do not wait for it. "
                "A deferred action, not a wait: `nohup sh -c 'sleep <s>; <action>' &`. "
                "Rule: ~/.local/share/agentkit/rules/common/waiting.md")
    monitored = entry["family"] == "surveillance" or (entry["family"] == "shell" and entry["background"])
    if not monitored or not LOOP.search(cmd) or BOUNDED.search(cmd):
        return None
    return ("Wait loop without a maximum delay: it runs until the timeout if the final state never "
            "arrives or if the API fails silently. Use "
            "`~/.local/share/agentkit/scripts/wait-until.sh --timeout <s> --interval <s> -- <check>` "
            "(check: exit 0 done, 1 in progress, 2 error). "
            "Rule: ~/.local/share/agentkit/rules/common/waiting.md")


def main():
    try:
        entry = host.read(sys.stdin)
        reason = refusal_reason(entry)
        if reason:
            host.emit({"decision": "deny", "reason": reason}, entry)
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
