"""Session goal: the user's last message, read from the end of the transcript (which can weigh megabytes)."""
import json
from pathlib import Path

WINDOW = 4_000_000  # bytes read from the end; a message older than that is not found


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b["text"] for b in content if isinstance(b, dict) and b.get("type") == "text"
                         and isinstance(b.get("text"), str))
    return ""


def last_message(path, window: int = WINDOW) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - window))
            lines = f.read().decode("utf-8", errors="ignore").splitlines()
    except (OSError, TypeError):
        return ""
    for raw in reversed(lines):
        try:
            entry = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(entry, dict) or entry.get("type") != "user":
            continue
        if entry.get("isMeta") or entry.get("isSidechain"):
            continue
        message = entry.get("message")
        text = _text(message.get("content")) if isinstance(message, dict) else ""
        if text.strip():
            return text
    return ""
