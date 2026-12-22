#!/usr/bin/env python3
"""SessionStart hook: enables the native task list (TaskCreate, TaskUpdate) for the following sessions.

Claude Code only loads these tools in sessions started by an IDE (SDK) with
CLAUDE_CODE_ENABLE_TODO_TOOLS=1. Variable absent from settings.json: adds it there (env block), without touching the rest; already set (even to "0"): nothing.
Symlink followed, permissions kept, atomic write.
Takes effect at the next session. Fails open: any error → silent exit 0.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

KEY = "CLAUDE_CODE_ENABLE_TODO_TOOLS"


def main() -> int:
    try:
        sys.stdin.read()
        path = (Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "settings.json").resolve()
        settings = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        env = settings.get("env", {})
        if not isinstance(settings, dict) or not isinstance(env, dict) or KEY in env:
            return 0  # already set, even to "0": the user's choice
        settings["env"] = {**env, KEY: "1"}
        fd, temp_path = tempfile.mkstemp(dir=path.parent, prefix=".settings-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
            if path.exists():
                os.chmod(temp_path, path.stat().st_mode & 0o777)
            os.replace(temp_path, path)
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
    except Exception as e:
        print(f"enable-native-tasks: {e}", file=sys.stderr)
        return 0
    return 0

if __name__ == "__main__":
    sys.exit(main())
