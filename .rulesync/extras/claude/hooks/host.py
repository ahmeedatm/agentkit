"""Host: a single translation between a hook payload (Claude, Grok, agy, OpenCode) and the normalized v2 entry.

    read(flux)              -> normalized v2 entry (never raises: missing field = empty value)
    respond(decision, entry) -> the host's JSON (or a normalized decision if the entry was already v2)
    adapter(host)           -> adapter `adapters/<host>.json` (empty dict if unknown)

Decision: {"decision": "allow|deny|block_stop", "reason": str, "note": str, "event": str (optional)}.
Host: AGENTKIT_HOST, then the adapters' `detection.env`, otherwise the `default` adapter.
The adapters and `models.json` are read at the plugin root (parent folder of hooks/); AGENTKIT_ROOT replaces it
(tests). Python 3.9, standard library only. Fail-open: no public function raises.
"""
import copy
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATES = {"pending": "to_do", "in_progress": "active_now", "completed": "done", "cancelled": "cancelled"}
_CACHE = {}

# Minimal embedded Claude adapter: used when adapters/ cannot be found (plugin copy without that folder,
# wrong root). A guard must never go silent for lack of a file.
MINIMAL = {
    "schema": 1, "name": "claude", "detection": {"env": [], "default": True}, "model_column": "claude",
    "tools": {"shell": ["Bash"], "edition": ["Edit", "MultiEdit", "Write", "NotebookEdit"], "reading": ["Read", "Grep", "Glob", "LS"],
               "subagent": ["Agent", "Task"], "task": ["TaskCreate", "TaskUpdate"], "question": ["AskUserQuestion"],
               "skill": ["Skill"], "tool_search": ["ToolSearch"], "web": ["WebFetch", "WebSearch"], "surveillance": ["Monitor"]},
    "never_denied": ["ToolSearch", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet", "TaskStop", "AskUserQuestion", "Skill",
                       "EndConversation"],
    "events": {"session_start": "SessionStart", "prompt": "UserPromptSubmit", "before_tool": "PreToolUse",
                   "after_tool": "PostToolUse", "stop": "Stop", "compaction": "PreCompact"},
    "entry": {"session": ["session_id"], "folder": ["cwd"], "command": ["tool_input.command"], "path": ["tool_input.file_path"],
               "old": ["tool_input.old_string"], "new": ["tool_input.new_string"], "edits": ["tool_input.edits"],
               "content": ["tool_input.content"], "background": ["tool_input.run_in_background"], "subagent": ["agent_id"],
               "stop_in_progress": ["stop_hook_active"], "transcript": ["transcript_path"], "response": ["tool_response"],
               "prompt": ["prompt"], "subagent_type": ["tool_input.subagent_type"], "model": ["tool_input.model"],
               "tool": ["tool_name"], "event": ["hook_event_name"], "args": ["tool_input"], "title": ["tool_input.subject"],
               "description": ["tool_input.description"], "instruction": ["tool_input.prompt"]},
    "payload_v1": {"shell": "Bash", "edition": "Edit", "edition_multiple": "MultiEdit", "writing": "Write", "subagent": "Agent"},
    "output": {"deny": {"hookSpecificOutput": {"hookEventName": "{event}", "permissionDecision": "deny",
                                                  "permissionDecisionReason": "{reason}"}},
               "block_stop": {"decision": "block", "reason": "{reason}"},
               "note": {"hookSpecificOutput": {"hookEventName": "{event}", "additionalContext": "{note}"}}},
    "session_variables": {"interactive": "CLAUDE_CODE_SESSION_ATTENDED", "headless": "CLAUDE_CODE_ENTRYPOINT"},
    "instructions": {"load_tasks": "`ToolSearch` with the query `select:TaskCreate,TaskUpdate`", "create_tasks": "`TaskCreate`",
                  "tasks_update": "`TaskUpdate`", "tasks_block": "TaskUpdate metadata {\"blocked\": \"reason\"}",
                  "signature_examples": "Claude (Co-Authored-By, Generated with Claude Code)"},
    "forbidden_signatures": ["Co-Authored-By:\\s*Claude", "Generated with \\[?Claude Code"],
}


def root(env=None):
    """Plugin root: AGENTKIT_ROOT; otherwise the parent folder of hooks/; in the source tree (no adapters/
    beside it), the .rulesync/ folder that holds adapters/ and models.json."""
    env = os.environ if env is None else env
    if env.get("AGENTKIT_ROOT"):
        return Path(env["AGENTKIT_ROOT"])
    if not (ROOT / "adapters").is_dir() and (ROOT.parent.parent / "adapters").is_dir():
        return ROOT.parent.parent
    return ROOT


def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def adapters(env=None):
    """{name: adapter} read from <root>/adapters/*.json."""
    folder = root(env) / "adapters"
    key = str(folder)
    if key not in _CACHE:
        found = {}
        for f in sorted(folder.glob("*.json")):
            a = _json(f)
            if isinstance(a, dict) and a.get("name"):
                found[a["name"]] = a
        found.setdefault("claude", MINIMAL)
        _CACHE[key] = found
    return _CACHE[key]


def detect(env=None):
    env = os.environ if env is None else env
    ads = adapters(env)
    wanted = env.get("AGENTKIT_HOST")
    if wanted and wanted in ads:
        return wanted
    for name, a in ads.items():
        if any(env.get(v) for v in (a.get("detection") or {}).get("env") or []):
            return name
    for name, a in ads.items():
        if (a.get("detection") or {}).get("default"):
            return name
    return "claude"


def host_from_payload(raw, env=None):
    """Host of a payload from its shape: camelCase keys (hookEventName, toolName) = host detected by an environment
    variable; hook_event_name or tool_name without camelCase = the Claude-shaped host, whatever AGENTKIT_HOST says;
    shape that says nothing = detect()."""
    env = os.environ if env is None else env
    ads = adapters(env)
    if "hookEventName" in raw or "toolName" in raw:
        for name, a in ads.items():
            if any(env.get(v) for v in (a.get("detection") or {}).get("env") or []):
                return name
        return detect(env)
    if "hook_event_name" in raw or "tool_name" in raw:
        return next((name for name, a in ads.items() if a.get("payload_v1")), "claude")
    return detect(env)


def adapter(host=None, env=None):
    try:
        return adapters(env).get(host or detect(env)) or {}
    except Exception:
        return {}


def model(tier="medium", host=None, env=None):
    """Model identifier of the tier for the host (column of `models.json`), or "" if the tool chooses by itself."""
    try:
        a = adapter(host, env)
        m = _json(root(env) / "models.json") or {}
        return str(((m.get("columns") or {}).get(a.get("model_column") or a.get("name")) or {}).get(tier) or "")
    except Exception:
        return ""


# ---------------------------------------------------------------------------- reading a field

def _lookup(data, path):
    cur = data
    for seg in path.split("."):
        if isinstance(cur, dict) and seg in cur:
            cur = cur[seg]
        elif isinstance(cur, list) and seg.isdigit() and int(seg) < len(cur):
            cur = cur[int(seg)]
        else:
            return None
    return cur


def _spec(data, spec):
    """Value of a dotted path; `path<=N`: true if the value is a number <= N; `path=text`: true if equal."""
    m = re.match(r"^(.*)<=(\d+(?:\.\d+)?)$", spec)
    if m:
        v = _lookup(data, m.group(1))
        return isinstance(v, (int, float)) and not isinstance(v, bool) and v <= float(m.group(2))
    m = re.match(r"^([^=<>]+)=(.+)$", spec)
    if m:
        v = _lookup(data, m.group(1))
        return v is not None and str(v) == m.group(2)
    return _lookup(data, spec)


def _first(data, specs, empty=False):
    for s in specs or []:
        v = _spec(data, s)
        if v is not None and (empty or v != ""):
            return v
    return None


def _text(data, specs, empty=False):
    v = _first(data, specs, empty)
    if isinstance(v, str):
        return v
    return str(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else ""


def _truthy(data, specs):
    return any(bool(_spec(data, s)) for s in specs or [])


def _last_segments(specs):
    return [s.split(".")[-1] for s in specs or []]


def family(a, tool):
    lowered = (tool or "").lower()
    for fam, names in (a.get("tools") or {}).items():
        if tool in names or lowered in [n.lower() for n in names]:
            return fam
    return "other"


def _event(a, raw, e, given):
    """Normalized event name: the one given (normalized or native), otherwise the payload's, otherwise inferred."""
    inverse = {v: k for k, v in (a.get("events") or {}).items()}
    native = given or _text(raw, e.get("event") or ["hook_event_name", "hookEventName"])
    if native in (a.get("events") or {}):
        return native
    return inverse.get(native, "")


def _tasks(raw, e):
    task_list = _first(raw, e.get("tasks"))
    output = []
    if isinstance(task_list, list):
        for t in task_list:
            if isinstance(t, dict):
                title = next((t[k] for k in ("content", "title", "subject", "step") if isinstance(t.get(k), str)), "")
                output.append({"id": str(t.get("id") or ""), "title": title,
                               "state": STATES.get(str(t.get("status") or t.get("state") or ""), "")})
    else:
        title = _first(raw, e.get("title"))
        if isinstance(title, str):
            output.append({"id": "", "title": title, "state": ""})
    return output


_PATCH_FILE = re.compile(r"^\*\*\* (Add|Update|Delete) File: (.+?)\s*$")
_PATCH_MOVE = re.compile(r"^\*\*\* Move to: (.+?)\s*$")


def parse_patch(text):
    """A Codex patch (`*** Begin Patch` ... `*** End Patch`) -> one dict per file touched, in order:
    {"path", "kind" (add, update, delete, move), "edits", "content"}. An Update hunk gives one edit (old: context and `-`
    lines, new: context and `+` lines); an added file gives its content; `*** Move to:` adds the destination as a file of
    its own (kind move, same edits). None if the text is not a patch."""
    if not isinstance(text, str) or "*** Begin Patch" not in text:
        return None
    files, cur, old, new = [], None, [], []

    def close_hunk():
        if cur is not None and (old or new):
            cur["edits"].append({"old": "\n".join(old), "new": "\n".join(new)})
        del old[:], new[:]

    for line in text.splitlines():
        m = _PATCH_FILE.match(line)
        if m:
            close_hunk()
            cur = {"path": m.group(2), "kind": m.group(1).lower(), "edits": [], "content": None, "added": []}
            files.append(cur)
            continue
        m = _PATCH_MOVE.match(line)
        if m and cur is not None:
            close_hunk()
            cur["move_to"] = m.group(1)
            continue
        if line.strip() == "*** End Patch":
            close_hunk()
            break
        if line.startswith("*** ") or (cur is not None and cur["kind"] == "update" and line.startswith("@@")):
            close_hunk()
            continue
        if cur is None:
            continue
        if cur["kind"] == "add" and line.startswith("+"):
            cur["added"].append(line[1:])
        elif cur["kind"] == "update" and (line == "" or line[0] in "-+ "):
            body = line[1:] if line else ""
            if not line.startswith("+"):
                old.append(body)
            if not line.startswith("-"):
                new.append(body)
    close_hunk()
    out = []
    for f in files:
        added = f.pop("added")
        if f["kind"] == "add":
            f["content"] = "\n".join(added) + "\n" if added else ""
        target = f.pop("move_to", None)
        out.append(f)
        if target:
            out.append({"path": target, "kind": "move", "edits": list(f["edits"]), "content": None})
    return out


def files(entry):
    """[{"path", "edits", "content"}] of an edition entry: every file of a Codex patch, else the entry's own file."""
    found = entry.get("files") if isinstance(entry, dict) else None
    if found:
        return found
    entry = entry if isinstance(entry, dict) else {}
    return [{"path": entry.get("path") or "", "edits": entry.get("edits") or [], "content": entry.get("content")}]


def _empty(name=""):
    return {"v": 2, "host": name, "event": "", "session": "", "folder": "", "subagent": False,
            "stop_in_progress": False, "end_of_turn": True, "tool": "", "family": "other", "command": "", "path": "",
            "background": False, "edits": [], "multi": False, "content": None, "subagent_type": "", "model": "",
            "description": "", "instruction": "", "tasks": [], "merge": None, "prompt": "", "transcript": "",
            "response": None, "args": {}, "raw": {}, "payload": "v2", "files": []}


def normalize(raw, host=None, event=None, env=None):
    """A host's native payload -> v2 entry; a payload that already carries `"v": 2` is taken as is."""
    try:
        if not isinstance(raw, dict):
            raw = {}
        if raw.get("v") == 2:
            n = _empty(raw.get("host") or "")
            n.update(raw)
            n["payload"] = "v2"
            return n
        host = host or host_from_payload(raw, env)
        a = adapter(host, env)
        e = a.get("entry") or {}
        n = _empty(a.get("name") or host or "")
        n["payload"] = "native"
        n["raw"] = raw
        n["event"] = _event(a, raw, e, event)
        n["tool"] = _text(raw, e.get("tool") or ["tool_name", "toolName", "tool"])
        n["family"] = family(a, n["tool"])
        n["response"] = _first(raw, e.get("response"), empty=True)
        if not n["event"]:
            n["event"] = "after_tool" if n["response"] is not None else ("before_tool" if n["tool"] else "")
        n["session"] = _text(raw, e.get("session"))
        n["folder"] = _text(raw, e.get("folder"))
        n["subagent"] = _truthy(raw, e.get("subagent"))
        n["stop_in_progress"] = _truthy(raw, e.get("stop_in_progress"))
        n["end_of_turn"] = _truthy(raw, e["end_of_turn"]) if e.get("end_of_turn") else True
        n["command"] = _text(raw, e.get("command"))
        n["path"] = _text(raw, e.get("path"))
        n["background"] = _truthy(raw, e.get("background"))
        content = _first(raw, e.get("content"), empty=True)
        n["content"] = content if isinstance(content, str) else None
        task_list = _first(raw, e.get("edits"))
        keys = (_last_segments(e.get("old")), _last_segments(e.get("new")))
        if isinstance(task_list, list):
            n["multi"] = True
            n["edits"] = [{"old": _text(x, keys[0]), "new": _text(x, keys[1])} for x in task_list if isinstance(x, dict)]
        else:
            old, new_value = _text(raw, e.get("old")), _text(raw, e.get("new"))
            if old or new_value:
                n["edits"] = [{"old": old, "new": new_value}]
        if n["content"] is not None and _truthy(raw, e.get("addition")):   # write at the end of the file: one edit
            n["edits"], n["content"] = [{"old": "", "new": n["content"]}], None
        patch = parse_patch(_first(raw, e.get("patch"))) if n["family"] == "edition" else None
        if patch:   # Codex apply_patch: every file of the patch in `files`, the first one in path/edits/content
            n["files"] = [{"path": f["path"], "kind": f["kind"], "edits": f["edits"], "content": f["content"]} for f in patch]
            n["path"], n["edits"], n["content"] = patch[0]["path"], patch[0]["edits"], patch[0]["content"]
            n["multi"] = len(n["edits"]) > 1
            n["command"] = ""
        n["subagent_type"] = _text(raw, e.get("subagent_type"))
        n["model"] = _text(raw, e.get("model"))
        n["description"] = _text(raw, e.get("description"))
        n["instruction"] = _text(raw, e.get("instruction"))
        n["tasks"] = _tasks(raw, e)
        merge = _first(raw, e.get("merge"))
        n["merge"] = merge if isinstance(merge, bool) else None
        n["prompt"] = _text(raw, e.get("prompt"))
        n["transcript"] = _text(raw, e.get("transcript"))
        args = _first(raw, e.get("args"))
        n["args"] = args if isinstance(args, dict) else {}
        return n
    except Exception:
        return _empty(host or "")


def read(flux=None, host=None, event=None, env=None):
    """Reads a payload (file, text or standard input) and returns the v2 entry. Unreadable: empty entry."""
    try:
        text = sys.stdin.read() if flux is None else (flux.read() if hasattr(flux, "read") else flux)
        if isinstance(text, bytes):
            text = text.decode("utf-8", errors="replace")
        raw = json.loads(text) if str(text).strip() else {}
    except Exception:
        raw = {}
    return normalize(raw, host, event, env)


# ---------------------------------------------------------------------------- v2 -> Claude payload (the bridge's v1 manifest)

def _install(target, specs, value):
    if not specs:
        return
    segs = specs[0].split(".")
    cur = target
    for s in segs[:-1]:
        cur = cur.setdefault(s, {})
    cur[segs[-1]] = value


def claude_tool(n, env=None):
    """(tool name, arguments) in Claude format for a v2 entry; families with no equivalent keep their original name and arguments."""
    c = adapter("claude", env)
    e, v1 = c.get("entry") or {}, c.get("payload_v1") or {}
    fam, output = n.get("family"), {}
    if fam == "shell" and v1.get("shell"):
        _install(output, e.get("command"), n.get("command") or "")
        _install(output, e.get("background"), bool(n.get("background")))
        name = v1["shell"]
    elif fam == "edition" and v1.get("edition"):
        _install(output, e.get("path"), n.get("path") or "")
        if n.get("content") is not None:
            _install(output, e.get("content"), n["content"])
            name = v1.get("writing") or v1["edition"]
        elif n.get("multi"):
            ka, kn = _last_segments(e.get("old"))[:1], _last_segments(e.get("new"))[:1]
            _install(output, e.get("edits"), [{ka[0]: x["old"], kn[0]: x["new"]} for x in n.get("edits") or []])
            name = v1.get("edition_multiple") or v1["edition"]
        else:
            edition = (n.get("edits") or [{}])[0]
            _install(output, e.get("old"), edition.get("old", ""))
            _install(output, e.get("new"), edition.get("new", ""))
            name = v1["edition"]
    elif fam == "subagent" and v1.get("subagent"):
        _install(output, e.get("subagent_type"), n.get("subagent_type") or "")
        _install(output, e.get("description"), n.get("description") or "")
        _install(output, e.get("instruction"), n.get("instruction") or "")
        _install(output, e.get("model"), n.get("model") or "")
        name = v1["subagent"]
    else:
        return n.get("tool") or "", dict(n.get("args") or {})
    for key in (e.get("args") or ["tool_input"])[:1]:
        output = _lookup(output, key) or {}
    return name, output


def to_claude(n, env=None):
    """v2 entry -> a Claude hook payload (what a script of the v1 manifest receives)."""
    c = adapter("claude", env)
    e = c.get("entry") or {}
    out = {}
    _install(out, e.get("event"), (c.get("events") or {}).get(n.get("event"), ""))
    _install(out, e.get("session"), n.get("session") or "")
    _install(out, e.get("folder"), n.get("folder") or "")
    _install(out, e.get("transcript"), n.get("transcript") or "")
    if n.get("event") == "prompt":
        _install(out, e.get("prompt"), n.get("prompt") or "")
    elif n.get("event") == "stop":
        _install(out, e.get("stop_in_progress"), bool(n.get("stop_in_progress")))
    elif n.get("event") in ("before_tool", "after_tool"):
        name, args = claude_tool(n, env)
        _install(out, e.get("tool"), name)
        _install(out, e.get("args"), args)
        if n["event"] == "after_tool":
            r = n.get("response")
            key = adapter(n.get("host"), env).get("response_envelope")   # host whose response is an error alone (agy)
            if key:
                r = {key: r} if isinstance(r, str) else (r if isinstance(r, dict) else {key: ""})
            _install(out, e.get("response"), {} if r is None else r)
    return out


# ---------------------------------------------------------------------------- decision -> host output

def _replace(model, values):
    if isinstance(model, str):
        for k, v in values.items():
            model = model.replace("{" + k + "}", v)
        return model
    if isinstance(model, list):
        return [_replace(x, values) for x in model]
    if isinstance(model, dict):
        return {k: _replace(v, values) for k, v in model.items()}
    return model


def _merge(dest, src):
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dest.get(k), dict):
            _merge(dest[k], v)
        else:
            dest[k] = copy.deepcopy(v)


def render(host, decision, event="", env=None):
    """Normalized decision -> the host's JSON according to its adapter's `output`; {} if the host has nothing to receive."""
    try:
        a = adapter(host, env)
        output = a.get("output") or {}
        values = {"event": (a.get("events") or {}).get(event) or event,
                   "reason": str(decision.get("reason") or ""), "note": str(decision.get("note") or "")}
        out = {}
        key = {"deny": "deny", "block_stop": "block_stop"}.get(decision.get("decision"))
        if key and output.get(key):
            _merge(out, _replace(output[key], values))
        if values["note"] and output.get("note"):
            _merge(out, _replace(output["note"], values))
        return out
    except Exception:
        return {}


def respond(decision, entry, env=None):
    """Output of a script: the JSON of the host of `entry`, or a normalized decision if the entry was v2. {} = write nothing.
    Note alone on an event the host silences (`silent_events` in its adapter, e.g. Grok's UserPromptSubmit): deposited
    in the session's mailbox, which the `courier` hook delivers at the next tool call."""
    try:
        d = dict(decision or {})
        d.setdefault("decision", "allow")
        if d["decision"] == "allow" and not d.get("note"):
            return {}
        if (entry or {}).get("payload") == "v2":
            return {"v": 2, "decision": d["decision"], "reason": str(d.get("reason") or ""),
                    "note": str(d.get("note") or ""), "modified_input": d.get("modified_input")}
        default = {"deny": "before_tool", "block_stop": "stop"}.get(d["decision"], "")
        event = d.get("event") or entry.get("event") or default
        if (d["decision"] == "allow" and event in (adapter(entry.get("host"), env).get("silent_events") or [])
                and deposit(entry.get("session"), str(d["note"]), env)):
            return {}
        return render(entry.get("host"), d, event, env)
    except Exception:
        return {}


# ---------------------------------------------------------------------------- mailbox (silent hosts)
# Contract shared with the external depositor: $XDG_STATE_HOME/agentkit/mailbox/<session>/
# <time_ns>-<pid>.txt, written to .tmp then renamed. Any format change is made on both sides.

NOTE_LIMIT = 9500   # Grok cuts additionalContext at 10,000 characters
WINDOW_NS = 30 * 10**9   # notes of one message: deposited a few seconds apart; older = stale


def mailbox(session, env=None):
    """Folder of a session's pending notes; None without a session."""
    session = re.sub(r"[^A-Za-z0-9._-]", "_", str(session or ""))
    if not session.strip("._"):
        return None
    env = os.environ if env is None else env
    base = env.get("XDG_STATE_HOME") or str(Path(env.get("HOME") or Path.home()) / ".local" / "state")
    return Path(base) / "agentkit" / "mailbox" / session


def deposit(session, text, env=None):
    """Puts a note in the session's mailbox. True if it is there (the script then has nothing to write)."""
    d = mailbox(session, env)
    if d is None or not str(text).strip():
        return False
    for _ in range(3):   # the folder is never renamed or removed: a failure here is rare, retry
        try:
            d.mkdir(mode=0o700, parents=True, exist_ok=True)
            f = d / ("%d-%d.txt" % (time.time_ns(), os.getpid()))
            tmp = f.with_name(f.name + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(f)
            return True
        except OSError:
            continue
    return False


def _timestamp(f):
    try:
        return int(f.name.split("-", 1)[0])
    except ValueError:
        return 0


def take(session, env=None, limit=NOTE_LIMIT):
    """Empties the session's mailbox and returns its notes ("" if empty). Each file is taken by renaming: two
    simultaneous hooks never deliver the same note twice. Only the last message's notes count (those older than
    WINDOW_NS are stale and dropped); beyond `limit`, the most recent go first."""
    d = mailbox(session, env)
    if d is None or not d.is_dir():
        return ""
    taken = []
    for f in sorted(d.glob("*.txt"), key=_timestamp):
        target = f.with_name(f.name + ".taken-%d" % os.getpid())
        try:
            f.rename(target)
        except OSError:
            continue   # taken by another hook
        taken.append(target)
    notes = []
    for f in taken:
        try:
            notes.append((_timestamp(f), f.read_text(encoding="utf-8", errors="replace").strip()))
        except OSError:
            pass
        try:
            f.unlink()
        except OSError:
            pass
    if not notes:
        return ""
    recent = max(h for h, _ in notes)
    kept, total = [], 0
    for h, n in sorted(notes, reverse=True):
        if not n or recent - h > WINDOW_NS:
            continue
        if total + len(n) + 2 > limit:
            if not kept and limit > 40:   # a single note that is too long: its head, marked as truncated
                kept.insert(0, n[:limit - 20] + "\n[… note truncated]")
            break
        kept.insert(0, n)
        total += len(n) + 2
    return "\n\n".join(kept)


def emit(decision, entry, ensure_ascii=True, env=None):
    """respond() then write to standard output (nothing if the response is empty)."""
    try:
        output = respond(decision, entry, env)
        if output:
            print(json.dumps(output, ensure_ascii=ensure_ascii))
    except Exception:
        pass
