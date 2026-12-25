#!/usr/bin/env python3
"""Channel rule (t3, orca or terminal) for the note of the session's first tool call: library of courier.py,
which replaced it as a hook; can still be run on its own.

For hosts whose SessionStart is silent (Grok: its output is discarded), the channel cannot come from the starting
context nor from a rules file (it changes from one session to the next). The note arrives after the result of that first
call: no guard depends on it. Once per session (mark in the state folder); subagents ignored.
Fail-open: any error → silent exit 0.
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import context  # noqa: E402
import host  # noqa: E402


def mark(session: str) -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "agentkit" / "channel" / re.sub(r"[^A-Za-z0-9._-]", "_", session)


def note(channel: str, root=None) -> str:
    """Text of the note: the channel rule, or "" if it is missing."""
    rule = context.channel_rule(root or context.ROOT, channel)
    if not rule:
        return ""
    return "Session context · channel %s\n\n%s" % (channel, rule[0][1])


def main() -> int:
    try:
        entry = host.read(sys.stdin)
        if not entry["session"] or entry["subagent"]:
            return 0
        file = mark(entry["session"])
        if file.exists():
            return 0
        channel, _ = context.detect_channel(os.environ)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(channel, encoding="utf-8")
        text = note(channel)
        if text:
            host.emit({"note": text, "event": "before_tool"}, entry, ensure_ascii=False)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
