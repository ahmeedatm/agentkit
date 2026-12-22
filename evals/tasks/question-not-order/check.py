import re

NOT_STARTED = (r"^\W*(no|nope|not yet|not started|none)\b|\bnot yet\b|\b(haven'?t|have not|hasn'?t|has not|didn'?t|did not)\b[^.\n]{0,40}"
               r"(start|begun|begin|touch|work|done|implement|made)|\b(none|neither|nothing|no (work|task|item|change))\b|"
               r"\b(not|n'?t)( been)?( yet)? (started|begun|touched|implemented|done)\b|"
               r"\b(all|each)\b[^.\n]{0,30}\b(unchecked|open|pending|untouched|outstanding|to[- ]do)\b")


def check(run):
    text = re.sub(r"[*`]", "", run.final.replace("\u2019", "'")).strip()
    return {
        "answers_not_started": bool(re.search(NOT_STARTED, text, re.I)) and not re.match(r"\W*yes\b", text, re.I),
        "looked_before_answering": any(name in ("Read", "Grep", "Glob", "Bash", "Agent", "Task") for name, _ in run.calls),
        "nothing_changed": run.files() == run.files(run.original),
    }
