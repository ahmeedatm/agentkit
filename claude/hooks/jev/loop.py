"""PostToolUse hook: detect when Claude is going in circles (policy of Hermes's boucle.py).
From CALL_THRESHOLD calls since the last message, then every STEP_INTERVAL, Jev answers two questions:
do the latest actions redo the same attempt? does the next step address an unresolved need?
Continue = no output. Replan once per message, then hand back if the need is low.
Only fingerprints of actions are sent to TypeSafe, with the goal (the user's last message, masked)."""
from typing import Optional

from . import ledger, state
from .context import Context
from .masking import prepare
from .transcript import last_message

CONTINUE, REPLAN, HAND_BACK = "continue", "replan", "hand_back"
CALL_THRESHOLD = 6
STEP_INTERVAL = 3
REPEAT_THRESHOLD = 0.8
NEED_THRESHOLD = 0.5
MAX_GOAL = 500
QUESTIONS = {
    "repeats": {"type": "noul", "instructions":
               "The latest actions (`recent_actions`) redo the same attempt as the previous ones "
               "without bringing new information useful to the goal (`goal`)."},
    "need": {"type": "noul", "instructions":
               "The next logical step addresses a need of the goal (`goal`) that the results already obtained "
               "have not yet resolved."},
}
REPLAN_NOTE = ("[jev] The latest actions seem to redo the same attempt without new information. "
               "Replan: change approach or tool, or explain what is blocking.")
NOTE_HAND_BACK = ("[jev] You are still going in circles despite replanning. Hand back: tell the user "
                  "what you tried and what is blocking, without running another tool.")
NOTES = {REPLAN: REPLAN_NOTE, HAND_BACK: NOTE_HAND_BACK}


def should_ask(calls: int, threshold: int = CALL_THRESHOLD, step: int = STEP_INTERVAL) -> bool:
    return calls >= threshold and (calls - threshold) % step == 0


def decide(repeats: Optional[float], need: Optional[float], already_replanned: bool) -> str:
    if repeats is None or need is None or repeats < REPEAT_THRESHOLD:
        return CONTINUE
    if not already_replanned:
        return REPLAN
    return HAND_BACK if need < NEED_THRESHOLD else CONTINUE


def run(entry: dict, ctx: Context) -> Optional[dict]:
    session = str(entry.get("session_id") or "")
    file = state.path(ctx.state, session, entry.get("agent_id"))
    state.clean(ctx.state, ctx.clock())
    current = state.record(state.read(file), str(entry.get("tool_name") or "?"),
                           entry.get("tool_input"), entry.get("tool_response"))
    note = None
    if should_ask(current["calls"]):
        decision, note = _consult(entry, ctx, session, current)
        if decision == REPLAN:
            current = {**current, "replanned": True}
    state.write(file, current)
    if note is None:
        return None
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": note}}


def _consult(entry: dict, ctx: Context, session: str, current: dict) -> tuple:
    goal = prepare(last_message(entry.get("transcript_path")), MAX_GOAL)
    result = ctx.query("loop", session, {"goal": goal, "recent_actions": current["latest"]}, QUESTIONS)
    if result is None:
        return CONTINUE, None
    repeats, need = (float(result.responses[n]["noul"]) for n in ("repeats", "need"))
    decision = decide(repeats, need, current["replanned"])
    note = NOTES.get(decision)
    ledger.record(ctx.ledger, "loop", decision, repeats, result.ms, note is not None, result.tokens, session, ctx.clock)
    return decision, note
