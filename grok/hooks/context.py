#!/usr/bin/env python3
"""Injects the plugin's rules: `common`, plus `personal` in personal context, plus `channel/<channel>.md`.

  context.py --chunk <i>

SessionStart: detects the context (git remote on $AGENTKIT_WORK_HOSTS or folder of work-dirs.txt, otherwise
personal), splits rules/common/*.md (+ rules/personal/*.md when personal) into chunks of at most 9,500 characters and
prints chunk i. One hook per chunk in hooks.json: a hook's injection is only inline below about 10,000
characters, and the hooks of one event add up. Empty chunk: no output.
Front matter of a rule: `paths:` (never injected, the host loads it by path); `on-demand: <when to
read it>` (one index line with its absolute path instead of the text, grouped at the end of the context); `if-path: <path>`
(injected only if that path exists on the machine: rule specific to one workstation).
Channel (t3, orca or terminal): read from the environment. Its rule rules/channel/<channel>.md is injected after the others, except with --personal-only.
Log: ~/.local/state/agentkit/context.jsonl. Fail-open: error = common only, exit 0, one line on stderr.
Python 3.9, standard library only.
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import host   # translates the host's payload; absent from an isolated copy: native payload read as is
except ImportError:
    host = None
try:
    import user_config   # optional private configuration folder; absent from an isolated copy: no private folder
except ImportError:
    user_config = None
INPUT = None   # normalized entry of the current call (set by read_input)

LIMIT = 9500
SESSION_START_COUNT = 10   # SessionStart hooks of hooks.json
WORK_HOST = os.environ.get("AGENTKIT_WORK_HOSTS", "")   # empty: no "work" context
DIR_LIST = "work-dirs.txt"
ROOT = Path(__file__).resolve().parent.parent


def _private_dir(env=None, home=None, private_folder=None):
    """Explicit private folder, otherwise resolved from the environment (None without the user_config module)."""
    if private_folder is not None:
        return Path(private_folder)
    return user_config.folder(env, home) if user_config is not None else None


def _work_hosts(private_folder, env=None, home=None):
    """Hosts of the work context: environment variable, then <private>/work-hosts."""
    env = os.environ if env is None else env
    if "AGENTKIT_WORK_HOSTS" in env:
        raw = (env.get("AGENTKIT_WORK_HOSTS") or "").strip()
    else:
        raw = (WORK_HOST or "").strip()
    hosts = [raw] if raw else []
    if private_folder is not None and user_config is not None:
        for h in user_config.work_hosts(private_folder, env, home):
            if h not in hosts:
                hosts.append(h)
    return hosts


def _hosts_regex(hosts):
    return [re.compile(r"(^|[@/])" + re.escape(h) + r"([:/]|$)") for h in hosts]


def remotes(cwd):
    """URLs of the folder's git remotes (empty if it is not a repository or git is missing)."""
    try:
        p = subprocess.run(["git", "-C", cwd, "config", "--get-regexp", r"^remote\..*\.url$"],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return []
    return [l.split(None, 1)[1].strip() for l in p.stdout.splitlines() if " " in l]


def work_dirs(root, home, private_folder=None):
    """Known work folders (work-dirs.txt of the plugin and of the private folder); missing public file =
    none, other public error = exception; missing or unreadable private file = ignored."""
    try:
        text = (Path(root) / DIR_LIST).read_text(encoding="utf-8")
    except FileNotFoundError:
        text = ""
    if private_folder is not None and user_config is not None:
        text = text + "\n" + (user_config.read_text_file(Path(private_folder) / DIR_LIST) or "")
    raw_lines = [l.strip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    return [(b, os.path.realpath(b.replace("~", home, 1) if b.startswith("~") else b)) for b in raw_lines]


def detect(cwd, root, home=None, private_folder=None, env=None):
    """(context, reason): work if a remote points to a work host or if cwd is under a known folder."""
    home = home or os.path.expanduser("~")
    private_folder = _private_dir(env, home, private_folder)
    hosts = _work_hosts(private_folder, env, home)
    regex = _hosts_regex(hosts)
    for url in (remotes(cwd) if regex else []):
        for h, r in zip(hosts, regex):
            if r.search(url):
                return "work", "remote %s" % h
    real = os.path.realpath(cwd)
    for raw, folder in work_dirs(root, home, private_folder):
        if real == folder or real.startswith(folder.rstrip(os.sep) + os.sep):
            return "work", "folder %s" % raw
    return "personal", "no %s remote, outside known folders" % ", ".join(hosts)


def detect_channel(env):
    """(channel, reason): t3, orca or terminal. t3 first: a T3 session may inherit the ORCA_* variables."""
    if env.get("T3CODE_THREAD_ID"):
        return "t3", "T3CODE_THREAD_ID"
    if env.get("CLAUDE_CODE_ENTRYPOINT") == "t3-code":   # set by T3 on the agents it starts
        return "t3", "CLAUDE_CODE_ENTRYPOINT=t3-code"
    for key in sorted(env):
        if key.startswith("ORCA_") and env[key]:
            return "orca", key
    if env.get("TERM_PROGRAM") == "Orca":
        return "orca", "TERM_PROGRAM=Orca"
    return "terminal", "no IDE variable"


def _context_files(root, contexts, private_folder=None):
    """[(name, path)] of each context's rules in the given order then by name, the private folder
    replacing the public rule of the same name (rules/<name>.md for common, rules/personal/*.md for personal)."""
    output = []
    for ctx in contexts:
        table = {}
        for path in sorted((Path(root) / "rules" / ctx).glob("*.md")):
            if path.is_file():
                table[path.name] = path
        if private_folder is not None and user_config is not None:
            if ctx == "common":
                private_rules = user_config.rules_files(private_folder)
            elif ctx == "personal":
                private_rules = user_config.rules_files(private_folder, "personal")
            else:
                private_rules = []
            for name, path in private_rules:
                if user_config.read_text_file(path) is not None:
                    table[name] = path
        for name in sorted(table):
            output.append(("%s/%s" % (ctx, name), table[name]))
    return output


def rules(root, contexts, private_folder=None, env=None, home=None):
    """[(common/x.md, text)]: files of each folder in the given order then by name.
    Not injected in full: a file with `paths:` front matter (the host loads it by path), an
    `on-demand:` file (one index line is enough, see `on_demand_rules`), a file whose `if-path:` does not
    exist on this machine, nor a subfolder."""
    private_folder = _private_dir(env, home, private_folder)
    output = []
    for name, path in _context_files(root, contexts, private_folder):
        output.append(_read(root, path, name))
    return [x for x in output if x]


def _header(text):
    """{key: value} of the front matter (`---` at the top, one `key: value` line each). {} without front matter."""
    if not text.startswith("---"):
        return {}
    return {m.group(1): m.group(2).strip().strip("\"'") for m in re.finditer(r"(?m)^([a-z-]+):[ \t]*(.*)$", text.split("\n---", 1)[0])}


def _load(root, path):
    """(text, header) of a rule, or None if it is not for this session (`paths:`, missing `if-path:`)."""
    with open(str(path), encoding="utf-8", newline="") as f:
        text = f.read().replace("${CLAUDE_PLUGIN_ROOT}", str(root))   # variable not expanded in the injected context
    header = _header(text)
    if "paths" in header:
        return None
    if "if-path" in header and not os.path.exists(os.path.expanduser(header["if-path"])):
        return None
    return text, header


def _read(root, path, name):
    """(name, text) of a rule injected in full, or None (`paths:`, missing `if-path:`, `on-demand:`)."""
    r = _load(root, path)
    return None if r is None or r[1].get("on-demand") else (name, r[0])


def on_demand_rules(root, contexts, private_folder=None, env=None, home=None):
    """[(name, when to read, absolute path)] of the rules with front matter `on-demand: <when to read it>`."""
    private_folder = _private_dir(env, home, private_folder)
    output = []
    for name, path in _context_files(root, contexts, private_folder):
        r = _load(root, path)
        if r is not None and r[1].get("on-demand"):
            output.append((name, r[1]["on-demand"], os.path.abspath(str(path))))
    return output


def on_demand_index(entries, root=None):
    """[(name, text)]: a single section, one line per rule (absolute path, when to read it). [] without rules."""
    if not entries:
        return []
    lines = "".join("- %s: %s\n" % (path, when) for _, when, path in entries)
    return [("read on demand", "Not loaded: when the case arises, read the file (Read) BEFORE acting. `${CLAUDE_PLUGIN_ROOT}` there is %s.\n" % root + lines)]


def channel_rule(root, channel, private_folder=None, env=None, home=None):
    """[(channel/<channel>.md, text)]: the channel rule (private first), or [] if missing or unreadable (fail-open)."""
    private_folder = _private_dir(env, home, private_folder)
    name = "%s.md" % channel
    path = Path(root) / "rules" / "channel" / name
    if private_folder is not None and user_config is not None:
        for file, p in user_config.rules_files(private_folder, "channel"):
            if file == name and user_config.read_text_file(p) is not None:
                path = p
                break
    try:
        r = _read(root, path, "channel/%s" % name)
    except OSError:
        return []
    return [r] if r else []


def _lines(text, limit):
    """Lines (line ending kept). A line longer than the limit is cut: last resort."""
    max_length = max(limit - 300, limit // 2)
    for line in text.splitlines(True):
        while len(line) > max_length:
            yield line[:max_length]
            line = line[max_length:]
        yield line


def split(files, prefix="", limit=LIMIT):
    """Chunks of at most `limit` characters, each opened by `prefix`. Each file keeps its header;
    when cut, the next part repeats it ("(continued)"). The cut falls on a line end."""
    chunks, current = [], prefix
    for name, text in files:
        rest = opened = False
        for line in _lines(text, limit):
            header = "" if opened else "%s## Rules: %s%s\n\n" % ("\n" if current else "", name, " (continued)" if rest else "")
            if current != prefix and len(current) + len(header) + len(line) > limit:
                chunks.append(current)
                current, opened, rest = prefix, False, True
                header = "%s## Rules: %s (continued)\n\n" % ("\n" if current else "", name)
            current += header + line
            opened = True
        if current != prefix and not current.endswith("\n"):
            current += "\n"
    if current != prefix:
        chunks.append(current)
    return chunks


def number_lines(files, line):
    """Chunks each starting with `line` and its rank ("· part 02/08"). The hooks of one event
    run in parallel and their outputs arrive in the order they finish: each chunk therefore carries the
    context and its rank, and the first line of the injected context is always the context line."""
    reserve = line + " · part 00/00\n"
    chunks = split(files, reserve)
    return [m.replace(reserve, "%s · part %02d/%02d\n" % (line, i + 1, len(chunks)), 1)
            for i, m in enumerate(chunks)]


def read_input(flux):
    """{"cwd", "session_id"} of the payload: that of any host (host.read) or, without host.py, the native payload."""
    global INPUT
    text = flux.read() or "{}"
    if host is not None:
        INPUT = host.read(text)
        return {"cwd": INPUT["folder"], "session_id": INPUT["session"]}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def write_log(home, entry):
    path = Path(home) / ".local" / "state" / "agentkit" / "context.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def emit(event, text):
    output = host.respond({"note": text, "event": "session_start"}, INPUT) if host and INPUT else None
    if output:
        print(json.dumps(output, ensure_ascii=False))
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}},
                     ensure_ascii=False))


def log_event(home, i, event, sid, ctx, reason, cwd, channel):
    if i not in (0, -1):
        return
    try:
        write_log(home, {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "session": sid,
                              "event": event, "context": ctx, "reason": reason, "channel": channel, "cwd": cwd})
    except OSError as e:
        print("context.py: unreadable log (%s)" % e, file=sys.stderr)


def headless(env):
    """Nobody answers: print mode, SDK, CI. Fails open: an unknown host counts as attended."""
    try:
        import native_list
        return native_list.headless(env)
    except Exception:
        return False


def session_start(i, sid, cwd, home, personal_only=False, env=None):
    """Chunk i of the common rules + detected context + channel rule (or personal only when common is static)."""
    env = os.environ if env is None else env
    private_folder = _private_dir(env, home)
    try:
        channel, _ = detect_channel(env)
    except Exception:  # fail-open: unreadable channel = terminal
        channel = "terminal"
    suffix = " \u00b7 channel %s%s" % (channel, " \u00b7 headless" if headless(env) else "")
    try:
        ctx, reason = detect(cwd, ROOT, home, private_folder=private_folder, env=env)
        if personal_only:
            if ctx != "personal":
                log_event(home, i, "SessionStart", sid, ctx, reason, cwd, channel)
                return
            contexts, line = ("personal",), "Context: %s (%s)%s" % (ctx, reason, suffix)
        else:
            contexts, line = (("common", "personal") if ctx == "personal" else ("common",)), "Context: %s (%s)%s" % (ctx, reason, suffix)
    except Exception as e:  # fail-open: common only (or nothing with personal_only)
        print("context.py: detection failed, common only (%s)" % e, file=sys.stderr)
        if personal_only:
            return
        ctx, reason = "common", "detection error"
        contexts, line = ("common",), "Context: common only (detection error)" + suffix
    log_event(home, i, "SessionStart", sid, ctx, reason, cwd, channel)
    files = (rules(ROOT, contexts, private_folder=private_folder, env=env, home=home)
                + ([] if personal_only else channel_rule(ROOT, channel, private_folder=private_folder, env=env, home=home))
                + on_demand_index(on_demand_rules(ROOT, contexts, private_folder=private_folder, env=env, home=home), ROOT))
    chunks = number_lines(files, line)
    if i == -1:
        if chunks:
            emit("SessionStart", "\n\n".join(chunks))
        return
    if i < len(chunks):
        emit("SessionStart", chunks[i])


def main(argv, flux):
    personal_only = "--personal-only" in argv
    if "--all" in argv:
        i = -1
    else:
        try:
            i = int(argv[argv.index("--chunk") + 1])
        except (ValueError, IndexError):
            print("usage: context.py (--chunk <i> | --all) [--personal-only]", file=sys.stderr)
            return 0
    entry = read_input(flux)
    home = os.path.expanduser("~")
    cwd = entry.get("cwd") or os.getcwd()
    sid = re.sub(r"[^A-Za-z0-9_-]", "", str(entry.get("session_id") or "")) or "no-session"
    try:
        session_start(i, sid, cwd, home, personal_only=personal_only)
    except Exception as e:  # fail-open
        print("context.py: %s" % e, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], sys.stdin))
