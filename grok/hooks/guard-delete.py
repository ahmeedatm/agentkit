#!/usr/bin/env python3
"""A file that exists nowhere else is not deleted before the user says yes.

PreToolUse (shell): works out which files the command would delete (rm, unlink, shred, find -delete, git clean, git rm -f,
git worktree remove --force) and denies it if one of them could not be recovered. Recoverable or worthless: committed in git
and unchanged, regenerable (node_modules, caches), temporary, empty, or created by the agent during this session.
UserPromptSubmit, and the answer to a question: a plain yes approves the files just refused, for that turn only. A request
that names the file ("delete old.csv") needs no second yes.

When in doubt (a target that cannot be read, a check that takes too long), it denies and says how to write the command.
Not covered: a deletion made by a program (python, a script), over ssh, by overwriting, or by `git reset --hard`.
State: $XDG_STATE_HOME/agentkit/deletions/<session>.json. A bug in this file never blocks a command (fail open).
It only ever runs read-only commands that it writes itself: `git ls-files|diff|log|stash list|check-ignore|clean -n`, and
`find` with its actions removed.
"""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import host  # noqa: E402

DELETERS = {"rm", "unlink", "shred"}
SHELLS = {"bash", "sh", "zsh", "dash"}
WRAPPERS = {"sudo", "command", "env", "time", "nohup", "exec", "nice", "timeout", "gtimeout", "stdbuf", "caffeinate", "builtin"}
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "!", "{", "}"}
CREATORS = {"touch", "cp", "tee", "curl", "wget"}   # not mv: what it moves is not new
REGENERABLE = {"node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".venv", "venv",
               ".next", ".turbo", ".cache", "Caches", ".DS_Store"}
REGENERABLE_IF_IGNORED = {"build", "dist", "target", "out", "coverage"}   # ordinary names: only when git ignores them
WORTHLESS = (".tmp", ".pyc", ".swp")
MAX_FILES = 5000
DEADLINE = time.monotonic() + 6   # the harness kills a hook after 10 s and lets the command through
UNSEEN = "\0unseen"


class TooLong(Exception):
    pass


def run(args, cwd):
    """Read-only command. Raises TooLong when the time allowed for the whole check is spent."""
    left = DEADLINE - time.monotonic()
    if left <= 0:
        raise TooLong
    try:
        return subprocess.run(args, cwd=cwd, capture_output=True, encoding="utf-8", errors="surrogateescape", timeout=left,
                              stdin=subprocess.DEVNULL, env={**os.environ, "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0"})
    except subprocess.TimeoutExpired:
        raise TooLong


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

YES = set("oui ouais ok okay yes yep yeah y go vas-y vasy d'accord dac confirme confirmé confirm confirmed valide validé "
          "sure".split())
DELETE = set("supprime supprimer supprimes supprime-le supprime-la supprime-les supprime-tout efface effacer efface-le "
             "efface-les vire vire-le vire-les delete remove".split())
FILLER = set("je tu peux les le la l' tout tous toutes ça stp svp merci please thanks them it all both bien sûr c'est bon "
             "pour moi you can i the fichier fichiers file files dossier folder recommandé recommended s'il te plaît "
             "fais-le do that".split())
PHRASES = re.compile(r"\b(pas de (souci|soucis|problème)|no problem|c'est bon|fais-le|do it)\b")
ONLY = {"seulement", "uniquement", "juste", "only", "just"}
NO = re.compile(r"\b(non|pas|ne|jamais|sans|évite\w*|garde\w*|conserve\w*|sauf|mais|attends?|no|not|never|without|keep|except|but|"
                r"wait)\b|\bn'|n't\b", re.I)
# Messages a harness or a hook sends in the user's place: they are neither a yes nor a change of subject.
AUTOMATIC = re.compile(r"^\s*(Monitor \S+ \(|The task list still has|<task-notification|<system-reminder|\[tasks\])")


def plain(text):
    return re.sub(r"\s+", " ", (text or "").replace("\u2019", "'").strip()).lower()


def agreed(text, pending, verb=False):
    """Pending paths that a message approves. It must be made of words of agreement only; if it names files, only those
    are approved. `verb`: a bare "yes" is not enough, the text must say delete or name a file."""
    text, named = plain(text), []
    if "?" in text:
        return []
    for path in sorted(pending, key=len, reverse=True):
        pattern = r"(?<![\w./-])(\S*/)?%s/?(?![\w/-]|\.\w)" % re.escape(os.path.basename(path).lower())
        if re.search(pattern, text):
            named.append(path)
            text = re.sub(pattern, " ", text)
    text, phrases = PHRASES.subn(" ", text)
    words = [w.strip(".,;:!?()\"'`«»👍✅") for w in text.split()]
    words = [w for w in words if w]
    allowed = YES | DELETE | FILLER | (ONLY | {"et", "and"} if named else set())
    strong = bool(DELETE & set(words)) or not verb and bool(YES & set(words) or phrases)
    if any(w not in allowed for w in words) or not (strong or named and YES & set(words)):
        return []
    return named or list(pending)


def on_prompt(session, prompt):
    if AUTOMATIC.match(prompt or ""):
        return
    s = load(session)
    s["prompt"] = (prompt or "")[:2000]
    s["approved"] = agreed(prompt, s.pop("pending", None) or [])
    save(session, s)


def on_answer(entry):
    s = load(entry["session"])
    pending, response, args = s.get("pending") or [], entry["response"], entry["args"]
    if not pending:
        return
    if isinstance(response, dict) and isinstance(response.get("answers"), dict):
        pairs = [(str(q), str(a)) for q, a in response["answers"].items()]
    else:
        text = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)
        found = re.findall(r"User (?:selected|wrote): (?:\d+\. )?([^\n\"\\]+)", text)
        pairs = [(str(args.get("question") or ""), a) for a in found[:1]] if len(found) == 1 else []
    approved = []
    for question, answer in pairs:
        about = [p for p in pending if os.path.basename(p).lower() in question.lower()]
        approved += agreed(answer, about) if about else agreed(answer, pending, verb=True)
    s.pop("pending")
    s["approved"] = (s.get("approved") or []) + approved
    save(entry["session"], s)


def requested(target, prompt, folder):
    """The user's own message asks, in a clause of its own, to delete this very target."""
    text = (prompt or "").replace("\u2019", "'")
    if NO.search(text):
        return False
    for clause in re.split(r"[;!?\n,]+|\.(?=\s|$)|\s(?:puis|et|then|and)\s", text):
        m = re.match(r"^\s*(?:stp |please |tu peux |peux-tu |can you )?(?:supprimer?|effacer?|delete|remove|rm(?: -\w+)*)\s+"
                     r"(?:(?:le|la|the)\s+)?(?:(?:fichier|dossier|file|folder|directory)\s+)?[`'\"]?([^\s`'\"]+)[`'\"]?"
                     r"(?:\s+(?:stp|svp|please))?\s*$", clause, re.I)
        if not m:
            continue
        said = os.path.expanduser(m.group(1)).rstrip("/")
        if "/" in said:
            if os.path.normpath(os.path.join(folder, said)) == os.path.normpath(target):
                return True
        elif said == os.path.basename(target.rstrip("/")) and target.startswith(folder.rstrip("/") + "/"):
            return True
    return False


# ---------------------------------------------------------------- reading the command

SPECIAL = "$`*?[]{}~="
LITERAL = {c: chr(0xE000 + ord(c)) for c in SPECIAL}   # a quoted special character: means itself
QUOTED_DOLLAR = "\uE100"                               # "$x": a variable, but its value is one word
PLAIN = {ord(v): k for k, v in LITERAL.items()}


def unquote(word):
    return word.translate(PLAIN)


class Unreadable(Exception):
    pass


HEREDOC = re.compile(r"<<(-?)[ \t]*(\\?[\w.-]+|'[^'\n]*'|\"[^\"\n]*\")")


def heredoc(text, i, end_word, dashed):
    """(body, index after the closing line) of a heredoc whose body starts at i."""
    body = []
    while i < len(text):
        end = text.find("\n", i)
        line, i = (text[i:end], end + 1) if end >= 0 else (text[i:], len(text))
        if (line.lstrip("\t") if dashed else line) == end_word:
            break
        body.append(line)
    return "\n".join(body), i


def closing(text, i, opened, closed):
    """Index of the character that closes the group whose content starts at i."""
    depth, quote, waiting = 1, "", []
    while i < len(text):
        c = text[i]
        if c == "\\" and quote != "'":
            i += 1
        elif quote:
            quote = "" if c == quote else quote
        elif c in "'\"":
            quote = c
        elif text.startswith("<<<", i):
            i += 3
            continue
        elif c == "<" and HEREDOC.match(text, i):
            m = HEREDOC.match(text, i)
            waiting.append((m.group(2).strip("'\"\\"), bool(m.group(1))))
            i = m.end()
            continue
        elif c == "\n" and waiting:
            i += 1
            for w in waiting:
                _, i = heredoc(text, i, *w)
            waiting = []
            continue
        elif c == opened:
            depth += 1
        elif c == closed:
            depth -= 1
            if not depth:
                return i
        i += 1
    raise Unreadable


def tokens(text):
    """[(kind, value)]: "word" (specials that were quoted are marked), "op", "sub" (a command substitution), "body" (heredoc)."""
    out, word, i, waiting = [], None, 0, []

    def flush():
        nonlocal word
        if word is not None:
            out.append(("word", word))
            word = None

    def dollar(i, sign):
        """Reads what follows a $ or a ` at i; returns (text for the word, next index)."""
        if text[i] == "`":
            end = i + 1
            while end < len(text) and text[end] != "`":
                end += 2 if text[end] == "\\" else 1
            if end >= len(text):
                raise Unreadable
            inner, after = text[i + 1:end], end + 1
        elif text.startswith("$(", i):
            end = closing(text, i + 2, "(", ")")
            inner, after = text[i + 2:end], end + 1
        elif text.startswith("${", i):
            end = closing(text, i + 2, "{", "}")
            return sign + text[i + 1:end + 1], end + 1
        else:
            return sign, i + 1
        if re.match(r"\s*mktemp\b", inner):
            return os.path.join(tempfile.gettempdir(), "made-by-mktemp"), after
        out.append(("sub", inner))
        return sign + "()", after

    while i < len(text):
        c = text[i]
        if c == "\\":
            if text.startswith("\\\n", i):
                i += 2
                continue
            if i + 1 >= len(text):
                raise Unreadable
            word = (word or "") + LITERAL.get(text[i + 1], text[i + 1])
            i += 2
        elif c == "'":
            end = text.find("'", i + 1)
            if end < 0:
                raise Unreadable
            word = (word or "") + "".join(LITERAL.get(x, x) for x in text[i + 1:end])
            i = end + 1
        elif c == '"':
            word, i = word or "", i + 1
            while i < len(text) and text[i] != '"':
                if text[i] == "\\" and i + 1 < len(text) and text[i + 1] in '$`"\\\n':
                    word += "" if text[i + 1] == "\n" else LITERAL.get(text[i + 1], text[i + 1])
                    i += 2
                elif text[i] in "$`":
                    piece, i = dollar(i, QUOTED_DOLLAR)
                    word += piece
                else:
                    word += LITERAL.get(text[i], text[i])
                    i += 1
            if i >= len(text):
                raise Unreadable
            i += 1
        elif c in "$`":
            piece, i = dollar(i, "$")
            word = (word or "") + piece
        elif c == "#" and word is None:
            while i < len(text) and text[i] != "\n":
                i += 1
        elif c in " \t\r":
            flush()
            i += 1
        elif c in "<>":
            if word is not None and word.isdigit():
                word = None   # file descriptor: 2>
            flush()
            m = re.compile(r"<<<|<<-?|<>|>>|>\||[<>]&?").match(text, i)
            start, i = i, m.end()
            if m.group() in ("<<", "<<-"):
                d = HEREDOC.match(text, start)
                if not d:
                    raise Unreadable
                waiting.append((d.group(2).strip("'\"\\"), bool(d.group(1))))
                i = d.end()
            elif text.startswith("(", i):
                pass   # <(command): read as a subshell
            else:
                out.append(("op", m.group()))
        elif c == "\n":
            flush()
            i += 1
            for w in waiting:
                body, i = heredoc(text, i, *w)
                out.append(("body", body))
            waiting = []
            out.append(("op", "\n"))
        elif c in ";&|()":
            if c == "&" and text.startswith("&>", i):
                flush()
                i += 1
                continue
            flush()
            out.append(("op", c))
            i += 1
        else:
            word = (word or "") + c
            i += 1
    flush()
    return out


def temporary(path):
    roots = {"/tmp", "/private/tmp", "/var/tmp", "/private/var/tmp", "/var/folders", "/private/var/folders",
             tempfile.gettempdir(), os.path.realpath(tempfile.gettempdir())}
    return ".." not in path.split("/") and any(path.startswith(r.rstrip("/") + "/") for r in roots)


def braces(word):
    """Shell brace expansion: a{b,c} -> ab, ac."""
    m = re.search(r"(?<![$\uE100])\{([^{}]*,[^{}]*)\}", word)
    return [x for o in m.group(1).split(",") for x in braces(word[:m.start()] + o + word[m.end():])] if m else [word]


class Reader:
    """Follows a command line (folders, variables) and collects what it deletes and what it creates."""

    def __init__(self, folder):
        self.folders = [folder]   # several when `cd` goes to a folder that does not exist yet; None = unknown
        self.variables = {"HOME": [str(Path.home())], "PWD": [folder]}
        if os.environ.get("TMPDIR"):
            self.variables["TMPDIR"] = [os.environ["TMPDIR"]]
        self.deleted, self.created, self.listening = [], [], False

    # -- words

    def expand(self, word):
        """Values of a word, its unquoted wildcards kept; None if a part is unknown. A path that starts in a temporary
        folder keeps its unknown part: what is there can be deleted anyway."""
        values = braces(word)
        for name, options in self.variables.items():
            pattern = re.compile(r"([$\uE100])(?:\{%s\}|%s(?!\w))" % (name, name))
            if options is None or not any(pattern.search(v) for v in values):
                continue
            if any(re.search(r"\s", o) and any(m.group(1) == "$" for v in values for m in pattern.finditer(v)) for o in options):
                return None   # unquoted: the shell may split it into several words
            values = [pattern.sub(lambda _: o, v) for v in values for o in options]
        for v in values:
            if (re.search(r"[$\uE100]", v) or re.search(r"\{\w+\.\.\w+", v)) and not temporary(v):
                return None
        return [str(Path.home()) + v[1:] if re.match(r"~(/|$)", v) else v for v in values]

    def paths(self, word):
        """Absolute paths a word stands for, wildcards resolved; [UNSEEN] if it cannot be known."""
        values, found = self.expand(word), []
        if values is None:
            return [UNSEEN]
        for v in values:
            for folder in ["/"] if v.startswith("/") else self.folders:
                if folder is None:
                    found.append(UNSEEN)
                elif re.search(r"[*?\[]", v):
                    pattern = "".join("[%s]" % PLAIN[ord(c)] if ord(c) in PLAIN and PLAIN[ord(c)] in "*?[" else c for c in v)
                    found += [os.path.join(folder, p) for p in
                              glob.glob(os.path.join(glob.escape(folder), unquote(pattern)), recursive=True)]
                else:
                    found.append(os.path.join(folder, unquote(v)))
        return found

    # -- commands

    def read(self, text, depth=0):
        if depth > 4:
            self.deleted.append(UNSEEN)
            return
        words, bodies, after, saved = [], [], None, []
        self.listening = False   # a shell of this line reads its commands from a heredoc or a <<<
        for kind, value in tokens(text) + [("op", "\n")]:
            if kind == "word" and after:
                if after in (">", ">>", ">|"):
                    self.note_created(value)
                elif after == "<<<":
                    bodies.append(self.script(value))
                after = None
            elif kind == "word":
                words.append(value)
            elif kind == "body":
                bodies.append(value)
            elif kind == "sub":
                self.inside(value, depth)
            elif value[0] in "<>":
                after = value
            else:
                after = None
                if words:
                    self.command(words, depth)
                words = []
                if value == "(":
                    saved.append((list(self.folders), dict(self.variables)))
                elif value == ")" and saved:
                    self.folders, self.variables = saved.pop()
                elif value == "\n":
                    if self.listening:
                        for body in bodies:
                            self.inside(body, depth)
                    bodies, self.listening = [], False

    def inside(self, text, depth):
        """A command run in its own shell: same deletions, but its cd and variables do not come out."""
        saved = list(self.folders), dict(self.variables), self.listening
        self.read(text, depth + 1)
        self.folders, self.variables, self.listening = saved

    def note_created(self, word):
        if len(word) > 300 or "://" in word:
            return
        self.created += [p for p in self.paths(word) if p != UNSEEN and not os.path.lexists(p)]

    def assign(self, word):
        name, value = word.split("=", 1)
        values = self.expand(value)
        self.variables[name] = values

    def go_to(self, args):
        args = [a for a in args if a not in ("--", "-P", "-L")]
        values = self.expand(args[0]) if args else [str(Path.home())]
        if not values or len(values) != 1 or values[0] == "-" or re.search(r"[*?\[]", values[0]):
            self.folders = [None]
        else:
            to = unquote(values[0])
            new = [os.path.join(f, to) if f else (to if os.path.isabs(to) else None) for f in self.folders]
            # A folder that does not exist: made earlier in the line, or a cd that fails and changes nothing.
            self.folders = list(dict.fromkeys(new + [f for f, n in zip(self.folders, new) if n and not os.path.isdir(n)]))
        self.variables["PWD"] = None if None in self.folders else list(self.folders)

    def command(self, words, depth):
        while words and (words[0] in KEYWORDS or re.match(r"^\w+=", words[0])):
            if "=" in words[0]:
                self.assign(words[0])
            words = words[1:]
        if not words:
            return
        name, args = os.path.basename(unquote(words[0])), words[1:]
        if name in WRAPPERS:
            known = DELETERS | SHELLS | {"find", "git", "xargs", "eval"}
            at = next((i for i, a in enumerate(args) if os.path.basename(unquote(a)) in known), None)
            if at is None:
                return
            name, args = os.path.basename(unquote(args[at])), args[at + 1:]
        if name == "for" and len(args) > 2 and args[1] == "in":
            values = [p for a in args[2:] for p in (self.paths(a) if re.search(r"[*?\[]", a) else self.expand(a) or [UNSEEN])]
            self.variables[args[0]] = None if UNSEEN in values else values
        elif name in ("export", "local", "declare", "readonly", "typeset"):
            for a in args:
                if re.match(r"^\w+=", a):
                    self.assign(a)
        elif name in ("read", "mapfile", "readarray"):
            for a in args:
                self.variables[a] = None
        elif name in ("cd", "pushd"):
            self.go_to(args)
        elif name == "popd":
            self.folders, self.variables["PWD"] = [None], None
        elif name in DELETERS:
            end = args.index("--") if "--" in args else len(args)
            for a in [a for a in args[:end] if not a.startswith("-")] + args[end + 1:]:
                self.deleted += self.paths(a)
        elif name in SHELLS:
            at = next((i for i, a in enumerate(args) if re.match(r"^-\w*c\w*$", a)), None)
            if at is not None:
                script = next((a for a in args[at + 1:] if not a.startswith("-")), "")
                self.inside(self.script(script), depth)
            elif not [a for a in args if not a.startswith("-")]:
                self.listening = True
        elif name == "eval":
            self.read(" ".join(self.script(a) for a in args), depth + 1)
        elif name == "trap" and args:
            self.inside(self.script(args[0]), depth)
        elif name == "xargs":
            plain_args = [unquote(a) for a in args]
            for before, a in zip([""] + plain_args, plain_args):
                if os.path.basename(a) in DELETERS and before != "git" or " " in a and re.search(r"\b(rm|unlink|shred)\b", a):
                    self.deleted.append(UNSEEN)
        elif name == "find":
            self.find(args)
        elif name == "git":
            self.git(args)
        elif name in CREATORS:
            for a in args:
                if not a.startswith("-"):
                    self.note_created(a)

    @staticmethod
    def script(word):
        """Text of a script given as a word: "$x" is a variable again."""
        return unquote(word).replace(QUOTED_DOLLAR, "$")

    def find(self, args):
        """What a deleting `find` would delete, listed by the same search with its actions removed."""
        search, deletes, unsure, i = [], False, False, 0
        while i < len(args):
            a = unquote(args[i])
            if a in ("-exec", "-execdir", "-ok", "-okdir"):
                end = next((j for j in range(i + 1, len(args)) if args[j] in (";", "+") and (args[j] == ";" or args[j - 1] == "{}"
                            or unquote(args[j - 1]) == "{}")), len(args))
                run_by_find = [unquote(x) for x in args[i + 1:end]]
                if run_by_find and os.path.basename(run_by_find[0]) in DELETERS:
                    deletes = True
                    search.append("-print0")
                else:   # another command: never run here, and it may decide what the rest of the search sees
                    unsure = True
                    deletes = deletes or any(re.search(r"\b(rm|unlink|shred)\b", x) for x in run_by_find)
                i = end + 1
                continue
            if a == "-delete":
                deletes = True
                search.append("-print0")
            elif a.startswith("-fprint") or a == "-fls":
                unsure = True
            elif a not in ("-print", "-print0", "-ls"):
                search.append(args[i])
            else:
                search.append("-true")
            i += 1
        if not deletes:
            return
        values = [self.expand(a) for a in search]
        if unsure or None in self.folders or any(v is None or len(v) != 1 for v in values):
            self.deleted.append(UNSEEN)
            return
        for folder in self.folders:
            if not os.path.isdir(folder):
                continue
            starts = []   # the starting points may hold wildcards; the tests after them are patterns for find itself
            rest = [v[0] for v in values]
            while rest and not re.match(r"^[-(!]", unquote(rest[0])):
                starts += self.paths(rest.pop(0))
            done = run(["find"] + (starts or ["."]) + [unquote(r) for r in rest], folder)
            errors = [e for e in done.stderr.splitlines() if "No such file" not in e and "ermission" not in e]
            self.deleted += [os.path.join(folder, p) for p in done.stdout.split("\0") if p]
            if errors:
                self.deleted.append(UNSEEN)

    def git(self, args):
        folders, options, i = self.folders, False, 0
        while i < len(args) and args[i].startswith("-"):
            if args[i] == "-C" and i + 1 < len(args):
                into = self.paths(args[i + 1])
                folders = [None if p == UNSEEN else p for p in into]
                i += 1
            elif args[i] in ("-c", "--git-dir", "--work-tree", "--namespace"):
                options = True
                i += 1
            elif re.match(r"^--(git-dir|work-tree|config-env)", args[i]):
                options = True
            i += 1
        name, args = (args[i], args[i + 1:]) if i < len(args) else ("", [])
        end = args.index("--") if "--" in args else len(args)
        flags = [a for a in args[:end] if a.startswith("-")]
        short = "".join(f[1:].split("e")[0] for f in flags if not f.startswith("--"))
        others = [a for a in args[:end] if not a.startswith("-")] + args[end + 1:]
        forced = "f" in short or "--force" in flags
        reader = Reader(None)
        reader.folders, reader.variables = folders, self.variables
        if name == "rm" and forced and "--cached" not in flags:
            self.deleted += [p for a in others for p in reader.paths(a)]
        elif name == "worktree" and others[:1] == ["remove"] and forced:
            self.deleted += [p for a in others[1:] for p in reader.paths(a)]
        elif name == "clean" and forced and "n" not in short and "--dry-run" not in flags:
            if options or None in folders or any(f.startswith("-e") or f.startswith("--exclude") or "e" in f[1:] and f[1] != "-"
                                                 for f in flags):
                self.deleted.append(UNSEEN)
                return
            dry = ["git", "-c", "core.quotePath=false", "clean", "-n"] + ["-" + c for c in "dxX" if c in short]
            dry += ["-ff"] if short.count("f") + flags.count("--force") > 1 else []
            only = [reader.expand(a) for a in others]
            if None in only:
                self.deleted.append(UNSEEN)
                return
            for folder in folders:
                listed = run(dry + ["--"] + [unquote(v) for vs in only for v in vs], folder).stdout
                for line in listed.splitlines():
                    if line.startswith("Would remove "):
                        path = line[len("Would remove "):]
                        self.deleted.append(UNSEEN if path.startswith('"') else os.path.join(folder, path))


def read(command, folder):
    reader = Reader(folder)
    try:
        reader.read(command)
    except Unreadable:
        if re.search(r"\b(rm|unlink|shred|clean|delete)\b", command):
            reader.deleted.append(UNSEEN)
    return reader


# ---------------------------------------------------------------- can the file be recovered?

def repository(path):
    """Closest folder at or above `path` that holds a .git."""
    while True:
        if os.path.lexists(os.path.join(path, ".git")):
            return path
        if os.path.dirname(path) == path:
            return None
        path = os.path.dirname(path)


def only_here(repo):
    """The repository holds commits or stashes that are on no remote. A linked worktree (.git file) keeps none itself."""
    if not os.path.isdir(os.path.join(repo, ".git")):
        return False
    log = run(["git", "log", "--oneline", "-1", "HEAD", "--branches", "--tags", "--not", "--remotes"], repo)
    return bool(log.stdout.strip()) or bool(run(["git", "stash", "list"], repo).stdout.strip())


class Git:
    """Per repository: the files git can give back (committed, unchanged), and the build folders it ignores."""

    def __init__(self):
        self.safe, self.ignored = {}, {}

    def gives_back(self, repo, path):
        if repo not in self.safe:
            # H = ordinary tracked file; S or lower case = git was told not to look at its changes
            tracked = run(["git", "ls-files", "-v", "-z"], repo)
            changed = run(["git", "diff", "--no-ext-diff", "--name-only", "-z", "HEAD"], repo)
            ok = tracked.returncode == 0 and changed.returncode == 0
            self.safe[repo] = ({t[2:] for t in tracked.stdout.split("\0") if t.startswith("H ")}
                               - set(changed.stdout.split("\0"))) if ok else set()
        return os.path.relpath(path, repo) in self.safe[repo]

    def built(self, repo, path):
        """`path` is in a build folder (dist, target…) that git ignores."""
        parts = Path(os.path.relpath(path, repo)).parts
        at = next((i for i, p in enumerate(parts) if p in REGENERABLE_IF_IGNORED), None)
        if at is None:
            return False
        folder = os.path.join(repo, *parts[:at + 1])
        if folder not in self.ignored:
            self.ignored[folder] = os.path.isdir(folder) and run(["git", "check-ignore", "-q", folder], repo).returncode == 0
        return self.ignored[folder]


def real(path):
    """Absolute path with the links of its folders resolved, but not the last one: rm deletes the link, not its target."""
    if path.endswith("/"):
        return os.path.realpath(path)   # `rm -r link/` goes through the link
    path = os.path.normpath(path)
    return os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path))


def lost(target, created, git):
    """What deleting `target` would lose for good: list of (path, size or None, detail)."""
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
            dirs[:] = [d for d in dirs if d != ".git" and d not in REGENERABLE
                       and not (repo and d in REGENERABLE_IF_IGNORED and git.built(repo, os.path.join(top, d)))]
            files.extend(os.path.join(top, n) for n in names if n != ".git")
            if len(files) > MAX_FILES:
                found.append((target, None, "more than %d files, not all checked" % MAX_FILES))
                break
    else:
        files = [target]
    for f in files[:MAX_FILES]:
        try:
            size = os.lstat(f).st_size
        except OSError:
            continue
        if os.path.islink(f) or size == 0 or f.endswith(WORTHLESS) or os.path.basename(f) in REGENERABLE or f in created:
            continue
        repo = repository(os.path.dirname(f))
        if not (repo and (git.gives_back(repo, f) or git.built(repo, f))):
            found.append((f, size, ""))
    return found


def covered(path, approved):
    return any(path == a or path.startswith(a.rstrip("/") + "/") for a in approved)


def describe(item):
    path, size, detail = item
    return "%s (%s)" % (path, detail or ("%d bytes" % size if size < 1024 else "%.1f KB" % (size / 1024)))


UNSEEN_REASON = ("Nothing was run: this command deletes files, but which ones cannot be checked (variable, xargs, substitution, "
                 "or too many files). List them first, then write each path in full in a plain rm command.")


def on_command(entry):
    folder = entry["folder"] or os.getcwd()
    s, found, unseen = load(entry["session"]), [], False
    created = set(s.get("created") or [])
    try:
        reader = read(entry["command"], folder)
        targets = list(dict.fromkeys(reader.deleted))
        unseen = UNSEEN in targets
        git, approved = Git(), s.get("approved") or []
        for t in targets:
            if t == UNSEEN or requested(t, s.get("prompt"), folder):
                continue
            path = real(t)
            if not covered(path, approved):
                found += [x for x in lost(path, created, git) if not covered(x[0], approved)]
        new = [p for p in dict.fromkeys(map(real, reader.created)) if p not in created and not temporary(p)]
    except TooLong:
        unseen, new = True, []
    if found:
        s["pending"] = list(dict.fromkeys((s.get("pending") or []) + [x[0] for x in found]))
    if new and not found and not unseen:
        s["created"] = (s.get("created") or [])[-500:] + new
    if found or new:
        save(entry["session"], s)
    if found:
        more = ", and %d more" % (len(found) - 5) if len(found) > 5 else ""
        reason = ("Nothing was run: no other copy exists of %s%s. Read what would be lost, tell the user in plain words, ask "
                  "whether to delete, and end your turn: a plain yes allows it, then run the same command again. Do not get "
                  "around this with another tool or by moving the file. If nobody can answer, leave the files and report "
                  "them. The other files of the command can be deleted on their own."
                  % (", ".join(map(describe, found[:5])), more))
    elif unseen:
        reason = UNSEEN_REASON
    else:
        return
    host.emit({"decision": "deny", "reason": reason}, entry)


def on_write(entry):
    """A file the agent writes where there was none: it may delete it later."""
    path = os.path.join(entry["folder"] or os.getcwd(), entry["path"]) if entry["path"] else ""
    if path and not os.path.lexists(path) and not temporary(path):
        s = load(entry["session"])
        s["created"] = (s.get("created") or [])[-500:] + [real(path)]
        save(entry["session"], s)


def main():
    try:
        entry = host.read(sys.stdin)
        if entry["event"] == "prompt" and not entry["subagent"]:
            on_prompt(entry["session"], entry["prompt"])
        elif entry["event"] == "after_tool" and entry["family"] == "question":
            on_answer(entry)
        elif entry["event"] == "before_tool" and entry["family"] == "shell":
            on_command(entry)
        elif entry["event"] == "before_tool" and entry["family"] == "edition":
            on_write(entry)
    except Exception:
        return  # fail open


if __name__ == "__main__":
    main()
