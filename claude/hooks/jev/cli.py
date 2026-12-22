"""Entry point of the hooks. Every failure is swallowed: never a crash, never a block (no exit 2).
Exit 0 (1 only for an unknown hook); `router` writes nothing when it has nothing to say."""
import json
from typing import Optional

import host

from . import router, loop, branch, model
from .context import Context

HOOK_HANDLERS = {"router": router, "model": model, "loop": loop, "branch": branch}


def _claude_shape(n: dict) -> bool:
    """True if the original payload already has the shape the hooks read (adapter that carries `payload_v1`)."""
    return n["payload"] == "native" and bool(host.adapter(n["host"]).get("payload_v1"))


def _view(n: dict) -> dict:
    """Hook input: the original payload if it has the Claude shape, else the equivalent built from the normalized
    entry (the hooks read `tool_name == "Bash"`, `tool_input`, `session_id`…)."""
    if _claude_shape(n):
        return n["raw"]
    name, args = host.claude_tool(n)
    view = host.to_claude(n)
    view.setdefault("tool_name", name)
    view.setdefault("tool_input", args)
    if n["subagent"]:
        view["agent_id"] = "subagent"
    return view


def _output(n: dict, output: Optional[dict]) -> Optional[dict]:
    """Answer of a hook (Claude shape) -> answer of the host. `updatedInput` (jev model) is specific to Claude."""
    if not output or _claude_shape(n):
        return output
    hso = output.get("hookSpecificOutput") or {}
    if hso.get("updatedInput") is not None:
        return None
    denial = hso.get("permissionDecision") == "deny"
    decision = {"decision": "deny" if denial else "allow", "reason": hso.get("permissionDecisionReason", ""),
                "note": hso.get("additionalContext", ""), "event": n["event"]}
    return host.respond(decision, n) or None


def main(argv: list, input_text: str, ctx: Optional[Context] = None) -> tuple:
    """(exit code, text for stdout)."""
    hook = argv[0] if argv else ""
    if hook not in HOOK_HANDLERS:
        return 1, ""
    try:
        raw = json.loads(input_text)
        if not isinstance(raw, dict):
            return 0, ""
        n = host.normalize(raw)
        output = _output(n, HOOK_HANDLERS[hook].run(_view(n), ctx or Context()))
    except Exception:
        return 0, ""
    return 0, (json.dumps(output) if output else "")
