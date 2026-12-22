#!/usr/bin/env python3
"""A file that exists nowhere else is not deleted before the user says yes.

PreToolUse (shell): works out which files `rm`, `unlink`, `shred`, `find -delete` or `git clean` would delete, and denies
the command if one of them could not be recovered. Recoverable or worthless: committed in git and unchanged, regenerable
(node_modules, caches…), temporary, empty, or created since the user's last message.
UserPromptSubmit, and the answer to a question: a "yes" approves the files just refused. A request that names the file
("delete old.csv") needs no second yes.

Not covered: a deletion made by a program (python, a script), over ssh, by overwriting, or by `git reset --hard`.
State: $XDG_STATE_HOME/agentkit/deletions/<session>.json. Fail open: an error never blocks a command.
"""
import glob
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402

DELETERS = {"rm", "unlink", "shred"}
PREFIXES = {"sudo", "command", "env", "time", "nohup", "exec", "then", "do", "else", "elif", "if", "while", "until", "!", "{"}
REGENERABLE = {"node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".venv", "venv",
               ".next", ".turbo", ".cache", "Caches", ".DS_Store"}
REGENERABLE_IF_IGNORED = {"build", "dist", "target", "out", "coverage"}   # ordinary names: only when git ignores them
WORTHLESS = (".tmp", ".pyc", ".swp")
MAX_FILES = 5000
APPROVAL_LASTS = 3600   # seconds
PENDING_PROMPTS = 3     # a harness can slip its own messages between the question and the answer
YES = re.compile(r"^\W*(oui|ouais|ok|okay|yes|yep|yeah|go|vas[- ]?y|d'accord|dac|supprime\w*|efface\w*|delete|remove|"
                 r"confirme\w*|confirm\w*|valide\w*|c'est bon|fais[- ]le|do it|sure)\b", re.I)
NO = re.compile(r"\b(non|pas|ne|jamais|garde\w*|sauf|mais|attends?|no|not|never|keep|except|but|wait)\b|\bn'|n't\b", re.I)
UNSEEN = "a target this guard cannot read (variable, xargs, substitution)"


# ---------------------------------------------------------------- state of the session

def state_file(session):
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    name = re.sub(r"[^A-Za-z0-9._-]", "_", session or "") or "unknown"
    return Path(base) / "agentkit" / "deletions" / (name + ".json")


def load(session):
    try:
        s = json.loads(state_file(session).read_text(encoding="utf-8"))
        return s if isinstance(s, dict) else {}
    except (OSError, ValueError):
        return {}


def save(session, s):
    f = state_file(session)
    f.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = f.with_name("%s.%d.tmp" % (f.name, os.getpid()))
    tmp.write_text(json.dumps(s), encoding="utf-8")
    tmp.replace(f)


# ---------------------------------------------------------------- what the user said

def says_yes(text):
    first = re.split(r"\n\s*\n", (text or "").strip().replace("\u2019", "'"), maxsplit=1)[0]
    return bool(YES.search(first)) and not NO.search(first)


def approve(s):
    s["approved"] = {**(s.get("approved") or {}), **{p: time.time() for p in s.pop("pending", [])}}


def on_prompt(session, prompt):
    s = load(session)
    s["turn"], s["prompt"] = time.time(), (prompt or "")[:2000]
    if s.get("pending"):
        if says_yes(prompt):
            approve(s)
        else:
            s["waited"] = s.get("waited", 0) + 1
            if s["waited"] >= PENDING_PROMPTS:
                s.pop("pending")
    save(session, s)


def on_answer(session, response):
    s = load(session)
    if not s.get("pending"):
        return
    if isinstance(response, dict) and isinstance(response.get("answers"), dict):
        answers = [str(a) for a in response["answers"].values()]
    else:
        text = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)
        answers = re.findall(r"User (?:selected|wrote): (?:\d+\. )?([^\n\"\\]+)", text)
    if len(answers) == 1 and says_yes(answers[0]):
        approve(s)
        save(session, s)


def requested(target, prompt):
    """The user's own message asks to delete this very target, by its name or its path."""
    name = os.path.basename(target.rstrip("/"))
    if not name or NO.search((prompt or "").replace("\u2019", "'")):
        return False
    return bool(re.search(r"\b(supprime\w*|efface\w*|delete|remove|rm)\s+(-\w+\s+)*((le|la|les|the)\s+)?"
                          r"((fichier|dossier|file|folder|directory)\s+)?[`'\"]?([^\s`'\"]*/)?%s/?[`'\"]?(?=$|[\s,.;:!?])"
                          % re.escape(name), prompt or "", re.I))


# ---------------------------------------------------------------- reading the command

def segments(command):
    """Simple commands of a shell line, as lists of words; [] if it cannot be parsed."""
    command = command.replace("\\\n", " ")
    command = re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2(?=\n|$)", r"\3", command, flags=re.S)   # heredoc bodies
    command = re.sub(r"(?m)^\s*#.*$", "", command)
    command = re.sub(r"\$\(\s*mktemp[^)]*\)|`mktemp[^`]*`", os.path.join(tempfile.gettempdir(), "made-by-mktemp"), command)
    lexer = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    try:
        words = list(lexer)
    except ValueError:
        return []
    found, current, skip = [], [], False
    for w in words:
        if w and not w.strip("();<>|&\n"):
            if "<" in w or ">" in w:
                skip = True   # the next word is a redirection's file
            else:
                found.append(current)
                current, skip = [], False
        elif skip:
            skip = False
        else:
            current.append(w)
    return [s for s in found + [current] if s]


def braces(word):
    """Shell brace expansion: a{b,c} -> ab, ac."""
    m = re.search(r"(?<!\$)\{([^{}]*,[^{}]*)\}", word)
    return [x for o in m.group(1).split(",") for x in braces(word[:m.start()] + o + word[m.end():])] if m else [word]


def expand(word, variables):
    """Values of a word once its known variables are replaced; None if something remains unknown. A path that starts in a
    temporary folder keeps its unknown part: what is there can be deleted anyway."""
    values = braces(word)
    for name, options in variables.items():
        pattern = re.compile(r"\$\{%s\}|\$%s(?!\w)" % (name, name))
        if any(pattern.search(v) for v in values):
            if options is None:
                continue   # stays as written: seen as unknown below
            values = [pattern.sub(lambda _: o, v) for v in values for o in options]
    if any(("$" in v or "`" in v or re.search(r"\{\w+\.\.\w+", v)) and not (temporary(v) and ".." not in v) for v in values):
        return None
    return [os.path.expanduser(v) for v in values]


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, timeout=3)


def targets(command, folder, depth=0):
    """Absolute paths the command would delete; UNSEEN in the list if one cannot be known."""
    cwd, variables, found = folder or os.getcwd(), {"HOME": [str(Path.home())], "PWD": [folder or os.getcwd()]}, []
    if os.environ.get("TMPDIR"):
        variables["TMPDIR"] = [os.environ["TMPDIR"]]

    def paths(words):
        for w in words:
            values = expand(w, variables)
            if values is None or cwd is None and not all(os.path.isabs(v) for v in values):
                found.append(UNSEEN)
                continue
            for v in values:
                full = os.path.join(cwd or "/", v)
                found.extend(glob.glob(full) or [full] if glob.has_magic(full) else [full])

    for words in segments(command):
        while words and (words[0] in PREFIXES or re.match(r"^\w+=", words[0])):
            m = re.match(r"^(\w+)=(.*)$", words[0], re.S)
            if m:
                variables[m.group(1)] = expand(m.group(2), variables)
            words = words[1:]
        if not words:
            continue
        name, args = os.path.basename(words[0].lstrip("\\")), words[1:]
        if name == "for" and len(args) > 2 and args[1] == "in":
            values = [expand(a, variables) for a in args[2:]]
            variables[args[0]] = None if None in values else [
                g for vs in values for v in vs for g in (glob.glob(os.path.join(cwd or "/", v)) if glob.has_magic(v) else [v])]
        elif name == "cd":
            values = expand(args[0], variables) if args else [str(Path.home())]
            cwd = os.path.join(cwd or "/", values[0]) if values and len(values) == 1 and (cwd or os.path.isabs(values[0])) else None
        elif name in DELETERS:
            end = args.index("--") if "--" in args else len(args)
            paths([a for a in args[:end] if not a.startswith("-")] + args[end + 1:])
        elif name in ("bash", "sh", "zsh") and depth < 2 and any(re.match(r"^-\w*c$", a) for a in args[:-1]):
            i = next(i for i, a in enumerate(args) if re.match(r"^-\w*c$", a))
            found.extend(targets(args[i + 1], cwd, depth + 1))
        elif name == "xargs" and any(os.path.basename(a) in DELETERS and before != "git" for before, a in zip([""] + args, args)):
            found.append(UNSEEN)
        elif name == "find":
            stop = next((i for i, a in enumerate(args) if a == "-delete" or a in ("-exec", "-execdir", "-ok")
                         and i + 1 < len(args) and os.path.basename(args[i + 1]) in DELETERS), None)
            if stop is None:
                continue
            values = [expand(a, variables) for a in args[:stop]]
            if cwd is None or any(v is None or len(v) != 1 for v in values) or any(a.startswith("-exec") for a in args[:stop]):
                found.append(UNSEEN)
                continue
            listed = run(["find"] + [v[0] for v in values] + ["-print0"], cwd).stdout
            found.extend(os.path.join(cwd, p) for p in listed.split("\0") if p)
        elif name == "git" and "clean" in args and cwd:
            i = args.index("clean")
            options = args[i + 1:]
            if any(re.match(r"^-[a-zA-Z]*n|^--dry-run$", o) for o in options):
                continue
            options = [re.sub("[fqi]", "", o) if re.match(r"^-[a-zA-Z]+$", o) else o for o in options]
            options = [o for o in options if o not in ("-", "--force", "--quiet", "--interactive")]
            listed = run(["git", "-c", "core.quotePath=false"] + args[:i] + ["clean", "-n"] + options, cwd).stdout
            top = next((os.path.join(cwd, args[j + 1]) for j, a in enumerate(args[:i]) if a == "-C" and j + 1 < i), cwd)
            found.extend(os.path.join(top, line.split("Would remove ", 1)[1])
                         for line in listed.splitlines() if line.startswith("Would remove "))
    return found


# ---------------------------------------------------------------- can the file be recovered?

def temporary(path):
    roots = {"/tmp", "/private/tmp", "/var/tmp", "/private/var/tmp", "/var/folders", "/private/var/folders",
             tempfile.gettempdir(), os.path.realpath(tempfile.gettempdir())}
    return any(path.startswith(r.rstrip("/") + "/") for r in roots)


def born(path):
    """Creation date; 0 if the system does not give it (the file then counts as old)."""
    st = os.lstat(path)
    if hasattr(st, "st_birthtime"):
        return st.st_birthtime
    try:
        return float(run(["stat", "-c", "%W", path], "/").stdout.strip() or 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0.0


def repository(path):
    """Closest folder at or above `path` that holds a .git."""
    p = path
    while True:
        if os.path.lexists(os.path.join(p, ".git")):
            return p
        if os.path.dirname(p) == p:
            return None
        p = os.path.dirname(p)


def only_here(repo):
    """The repository holds commits or stashes that are on no remote. A linked worktree (.git file) keeps none itself."""
    if not os.path.isdir(os.path.join(repo, ".git")):
        return False
    log = run(["git", "log", "--oneline", "-1", "HEAD", "--branches", "--not", "--remotes"], repo)
    return bool(log.stdout.strip()) or bool(run(["git", "stash", "list"], repo).stdout.strip())


class Git:
    """Per repository: the files git can give back (committed, unchanged), and the ones it ignores."""

    def __init__(self):
        self.safe = {}

    def gives_back(self, repo, path):
        if repo not in self.safe:
            tracked = run(["git", "ls-files", "-z"], repo)
            changed = run(["git", "diff", "--name-only", "-z", "HEAD"], repo)
            ok = tracked.returncode == 0 and changed.returncode == 0
            self.safe[repo] = set(tracked.stdout.split("\0")) - set(changed.stdout.split("\0")) if ok else set()
        return os.path.relpath(path, repo) in self.safe[repo]

    @staticmethod
    def ignores(repo, path):
        return run(["git", "check-ignore", "-q", path], repo).returncode == 0


def lost(target, turn, git):
    """What deleting `target` would lose for good: list of (path, size or None, detail)."""
    target = os.path.join(os.path.realpath(os.path.dirname(target.rstrip("/")) or "/"), os.path.basename(target.rstrip("/")))
    if not os.path.lexists(target) or os.path.islink(target) or temporary(target):
        return []
    parts = Path(target).parts
    if REGENERABLE & set(parts):
        return []
    if ".git" in parts:
        repo = str(Path(*parts[:parts.index(".git")]))
        return [] if target.endswith(".lock") or not only_here(repo) else [(target, None, "history that is on no remote")]
    files, found = [], []
    if os.path.isdir(target):
        for top, dirs, names in os.walk(target):
            if ".git" in dirs and only_here(top):
                found.append((top, None, "commits or stashes that are on no remote"))
            repo = repository(top)
            dirs[:] = [d for d in dirs if d != ".git" and d not in REGENERABLE and not os.path.islink(os.path.join(top, d))
                       and not (d in REGENERABLE_IF_IGNORED and repo and git.ignores(repo, os.path.join(top, d)))]
            files.extend(os.path.join(top, n) for n in names if n != ".git")
            if len(files) > MAX_FILES:
                break
    else:
        files = [target]
    for f in files[:MAX_FILES]:
        try:
            size = os.lstat(f).st_size
            if (os.path.islink(f) or size == 0 or f.endswith(WORTHLESS) or os.path.basename(f) in REGENERABLE
                    or turn and born(f) >= turn):
                continue
        except OSError:
            continue
        repo = repository(os.path.dirname(f))
        if repo and (git.gives_back(repo, f) or REGENERABLE_IF_IGNORED & set(Path(os.path.relpath(f, repo)).parts[:-1])
                     and git.ignores(repo, f)):
            continue
        found.append((f, size, ""))
    if len(files) > MAX_FILES:
        found.append((target, None, "more than %d files, not all checked" % MAX_FILES))
    return found


def covered(path, approved):
    now = time.time()
    return any(now - at < APPROVAL_LASTS and (path == a or path.startswith(a.rstrip("/") + "/")) for a, at in approved.items())


def describe(item):
    path, size, detail = item
    return "%s (%s)" % (path, detail or ("%d bytes" % size if size < 1024 else "%.1f KB" % (size / 1024)))


def on_command(entry):
    command = entry["command"]
    if not re.search(r"\b(rm|unlink|shred|find|clean)\b", command):
        return
    s = load(entry["session"])
    found, git, unseen = [], Git(), False
    for t in dict.fromkeys(targets(command, entry["folder"])):
        if t == UNSEEN:
            unseen = True
        elif not requested(t, s.get("prompt")):
            found.extend(x for x in lost(t, s.get("turn"), git) if not covered(x[0], s.get("approved") or {}))
    if found:
        s["pending"], s["waited"] = [x[0] for x in found], 0
        save(entry["session"], s)
        more = ", and %d more" % (len(found) - 5) if len(found) > 5 else ""
        reason = ("Nothing was deleted: no other copy exists of %s%s. Read what would be lost, tell the user in plain words, "
                  "ask whether to delete, and end your turn. After their yes, run the same command again. Do not get around "
                  "this with another tool or by moving the file. If nobody can answer, leave the files and report them. "
                  "The other files of the command can be deleted on their own." % (", ".join(map(describe, found[:5])), more))
    elif unseen:
        reason = "Nothing was deleted: the command has %s. Write each path in full in the rm command and run it again." % UNSEEN
    else:
        return
    host.emit({"decision": "deny", "reason": reason}, entry)


def main():
    try:
        entry = host.read(sys.stdin)
        if entry["event"] == "prompt" and not entry["subagent"]:
            on_prompt(entry["session"], entry["prompt"])
        elif entry["event"] == "after_tool" and entry["family"] == "question":
            on_answer(entry["session"], entry["response"])
        elif entry["event"] == "before_tool" and entry["family"] == "shell":
            on_command(entry)
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
