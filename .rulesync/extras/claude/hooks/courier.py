#!/usr/bin/env python3
"""PreToolUse hook: delivers the notes deposited in the session's mailbox (host.deposit) at the first tool call.

Under Grok, the output of UserPromptSubmit and SessionStart hooks is discarded: host.respond puts their notes (Jev,
task reminder, session notes) in a mailbox, and this hook attaches them to the next tool call, whose
additionalContext Grok does pass on. At the first call of the session it also attaches the channel rule (channel-note.py),
which it replaces in the manifest: the original plugin that Grok loads for compatibility benefits too. Subagents ignored: the mailbox belongs to the main thread. Started by courier.sh,
which exits at once outside Grok. Fail-open: any error → silent exit 0.
"""
import importlib.util
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402



def _channel_note():
    spec = importlib.util.spec_from_file_location("channel_note", os.path.join(os.path.dirname(os.path.abspath(__file__)), "channel-note.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def channel_once(session):
    """Channel rule at the first call of the session, "" afterwards (same mark as channel-note.py). The mark is set
    with O_EXCL: only one hook delivers it, even if two run at the same time."""
    channel_note = _channel_note()
    file = channel_note.mark(session)
    file.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(file), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return ""
    channel, _ = channel_note.context.detect_channel(os.environ)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write(channel)
    return channel_note.note(channel)


def main() -> int:
    try:
        entry = host.read(sys.stdin)
        if not entry["session"] or entry["subagent"]:
            return 0
        channel = channel_once(entry["session"])
        notes = host.take(entry["session"], limit=host.NOTE_LIMIT - len(channel) - 2)
        text = "\n\n".join(x for x in (channel, notes) if x)[:host.NOTE_LIMIT]
        if text:
            host.emit({"note": text, "event": "before_tool"}, entry, ensure_ascii=False)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
