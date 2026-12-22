"""PreToolUse hook on the Agent tool: Jev classifies the task (search or think) and the subagent gets
haiku or sonnet. Never opus or fable; an agent that already pins its model is left alone."""
import re
from pathlib import Path
from typing import Optional

from . import ledger
from .context import Context
from .masking import prepare

THRESHOLD = 0.8
MAX_TEXT = 500
MODELS = {"search": "haiku", "think": "sonnet"}
PROTECTED = ("opus", "fable")
QUESTION = {"kind": {"type": "choice", "instructions":
                      "Does the task handed to a subagent (`description`, `task`) mostly require searching, "
                      "or thinking?",
                      "criteria": {"search": "Search, list, locate, take inventory, broad grep: find "
                                               "information without deep reasoning.",
                                   "think": "Reason, design, write or review code, draft text."}}}
_AGENT_NAME = re.compile(r"[\w.-]+")
PREFIX = "agentkit:"   # prefix under which Claude Code exposes the plugin's agents


def _short_name(agent_kind: str) -> str:
    return agent_kind[len(PREFIX):] if agent_kind.startswith(PREFIX) else agent_kind


def _pins_own_model(agents: Path, agent_kind: str) -> bool:
    if not _AGENT_NAME.fullmatch(agent_kind) or ".." in agent_kind:
        return False
    try:
        lines = (agents / f"{agent_kind}.md").read_text().splitlines()
    except OSError:
        return False
    if not lines or lines[0].strip() != "---":
        return False
    for line in lines[1:]:
        if line.strip() == "---":
            return False
        if re.match(r"model:\s*\S", line):
            return True
    return False


def run(entry: dict, ctx: Context) -> Optional[dict]:
    tool = entry.get("tool_input")
    if not isinstance(tool, dict):
        return None
    raw = str(tool.get("subagent_type") or "")
    agent_kind, demand = _short_name(raw), str(tool.get("model") or "")
    if any(m in demand.lower() for m in PROTECTED):
        return None
    if _pins_own_model(ctx.agents, agent_kind):
        return None
    session = str(entry.get("session_id") or "")
    state = {"description": prepare(tool.get("description"), MAX_TEXT), "task": prepare(tool.get("prompt"), MAX_TEXT)}
    result = ctx.query("model", session, state, QUESTION)
    if result is None:
        return None
    probs = {str(k): float(v) for k, v in result.responses["kind"]["probabilities"].items()}
    kind = max(probs, key=probs.get) if probs else None
    if kind not in MODELS:
        ledger.record_error(ctx.ledger, "model", "unknown_kind", result.ms, session, ctx.clock)
        return None
    chosen = MODELS[kind]
    applied = probs[kind] >= THRESHOLD and demand != chosen
    ledger.record(ctx.ledger, "model", kind, probs[kind], result.ms, applied, result.tokens, session, ctx.clock)
    if not applied:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {**tool, "model": chosen}}}
