#!/usr/bin/env python3
"""PreToolUse (monitoring, background shell): denies a wait loop without a maximum delay.

A `while true` / `until` loop that turns every error into "not done yet"
runs until the task times out. wait-until.sh, or an explicit bound, is required.
Hosts: every host with a shell or monitoring tool except Grok (manifest, `hosts` in hooks-manifest.json). A host whose
monitoring tool is not in hooks.json does not launch it. It still reads the normalized entry (host.read), so a
native, Grok or v2 payload works.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402

BOUNDED = re.compile(r"wait-until\.sh|\bSECONDS\b|\bdeadline\b|\btimeout\b|\$\(seq\b|\bdate \+%s\b")
LOOP = re.compile(r"\bwhile\s+(true|:)\b|\buntil\b")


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
