"""UserPromptSubmit hook: Jev picks the route (agents.md) and Claude gets one line,
instead of the fixed reminder of agent-router.sh. Without a safe route, output nothing (the fixed reminder takes over)."""
import json
import os
from pathlib import Path
from typing import Optional

from . import ledger, state
from .context import PLUGIN_ROOT, Context
from .masking import prepare

try:
    import user_config   # optional private configuration folder; missing from an isolated copy: no private folder
except ImportError:
    user_config = None

THRESHOLD = 0.6
STRONG_THRESHOLD = 0.8
MAX_MESSAGE = 500
DOUBT = "Ignore it if it does not fit."
REMINDER = "Reminder: every Agent call passes model (sonnet by default, haiku to search)."
DEFAULT_ROUTES = [
    {"id": "trivial", "type": "none", "target": "", "sub_guides": [],
     "when": "General question, reading a file, one-line fix, discussion: nothing to launch.",
     "instruction": "No skill, agent or workflow is useful here: answer directly"},
    {"id": "other", "type": "none", "target": "", "when": "None of the routes above fits.",
     "instruction": "", "sub_guides": []},
]


def routes_path() -> Path:
    return Path(os.environ.get("JEV_ROUTES") or PLUGIN_ROOT / "routes.json")


def load_routes() -> dict:
    """Catalog routes by id; missing or unreadable catalog: a small safe default."""
    try:
        entries = json.loads(routes_path().read_text(encoding="utf-8"))
        routes = {str(e["id"]): e for e in entries if e["when"]}
        if not routes:
            raise ValueError("empty catalog")
    except (OSError, ValueError, KeyError, TypeError):
        routes = {e["id"]: e for e in DEFAULT_ROUTES}
    for e in extra_routes():
        routes.setdefault(str(e["id"]), e)
    for e in private_routes():
        routes[str(e["id"])] = e
    return routes


def private_routes() -> list:
    """Entries of the private folder's routes.json; missing, unreadable or broken JSON: ignored."""
    if user_config is None:
        return []
    entries = user_config.read_json(user_config.folder() / "routes.json")
    if not isinstance(entries, list):
        return []
    return [e for e in entries if isinstance(e, dict) and e.get("when") and "id" in e]


def extra_paths() -> list:
    """$JEV_EXTRA_ROUTES (paths separated by ":"), else the catalogs of the companion plugins (videokit)."""
    raw = os.environ.get("JEV_EXTRA_ROUTES")
    if raw is not None:
        return [Path(c) for c in raw.split(":") if c]
    names = ["videokit"]
    if user_config is not None and user_config.personal_plugin_active():   # transition: its routes are not in the private folder yet
        names.insert(0, user_config.PERSONAL_NAME)
    return [Path.home() / ".local/share" / name / "routes.json" for name in names]


def extra_routes() -> list:
    """Catalogs of other plugins (videokit). Unreadable or missing: ignored."""
    output = []
    for c in extra_paths():
        try:
            output += [e for e in json.loads(c.read_text(encoding="utf-8")) if e.get("when")]
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return output


def line(route: dict, p: float) -> str:
    if route.get("type") == "skill" and route.get("target") and p >= STRONG_THRESHOLD:
        return f"Load `{route['target']}` with the Skill tool before answering."
    return route.get("instruction", "")


INSTRUCTIONS_QUESTION = (
            "Which route best fits the user's message (`message`) to their coding assistant? "
            "The message may be written in any language. "
            "`trivial` if nothing special needs to be launched, `other` if no route matches.")


def run(entry: dict, ctx: Context) -> Optional[dict]:
    session = str(entry.get("session_id") or "")
    state.clean(ctx.state, ctx.clock())
    state.reset(ctx.state, session)
    message = prepare(entry.get("prompt"), MAX_MESSAGE)
    if not message.strip():
        return None
    routes = load_routes()
    question = {"route": {"type": "choice", "criteria": {i: e["when"] for i, e in routes.items()},
                          "instructions": INSTRUCTIONS_QUESTION}}
    result = ctx.query("router", session, {"message": message}, question)
    if result is None:
        return None
    probs = {str(k): float(v) for k, v in result.responses["route"]["probabilities"].items()}
    route = max(probs, key=probs.get) if probs else None
    if route not in routes:
        ledger.record_error(ctx.ledger, "router", "unknown_route", result.ms, session, ctx.clock)
        return None
    p = probs[route]
    instruction = line(routes[route], p)
    applied = p >= THRESHOLD and bool(instruction)
    ledger.record(ctx.ledger, "router", route, p, result.ms, applied, result.tokens, session, ctx.clock)
    if not applied:
        return None
    forced = instruction.startswith("Load `")
    text = f"Jev (router): {route} (p={p:.2f}). {instruction.rstrip('.')}. {'' if forced else DOUBT + ' '}{REMINDER}"
    return {"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": text}}
