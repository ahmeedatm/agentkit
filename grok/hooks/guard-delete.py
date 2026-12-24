#!/usr/bin/env python3
"""A file that exists nowhere else is not deleted before the user says yes.

PreToolUse (shell): works out which files the command would delete and denies it if one of them could not be recovered.
Recoverable or worthless: committed in git and unchanged, regenerable (node_modules, caches), temporary, empty, or created by
the agent during this session. UserPromptSubmit, and the answer to a question: a plain yes approves the files just refused,
for that turn only. An order that names the file ("delete old.csv") needs no second yes.

Principle: only plain forms are analyzed (`rm`, `unlink`, `shred`, `git rm -f`, `git worktree remove --force`, with paths,
wildcards and variables set in the same command). Any other form that deletes (`find -delete`, `xargs rm`, `git clean -f`, an
unknown variable…) is denied with the way to write it: guessing would be endless, and rewriting costs the agent one call.
Not covered: a deletion made by a program (python, a script), over ssh, by overwriting, or by `git reset --hard`.

State: $XDG_STATE_HOME/agentkit/deletions/<session>.json; an empty file named `free` beside it turns the guard off.
The guard itself only runs `git ls-files|diff|log|stash list|check-ignore`, never a word taken from the command.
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
RUNNERS = {"xargs", "parallel", "fd", "fdfind", "entr", "watch"}   # run the command given as arguments
REGENERABLE = {"node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".venv", "venv",
               ".next", ".turbo", ".cache", "Caches", ".DS_Store"}
REGENERABLE_IF_IGNORED = {"build", "dist", "target", "out", "coverage"}   # ordinary names: only when git ignores them
WORTHLESS = (".tmp", ".pyc", ".swp")
DELETES = re.compile(r"\b(rm|unlink|shred)\b|-delete\b|\bgit\b.*\bclean\b", re.S)
MAX_FILES = 5000
DEADLINE = time.monotonic() + 6   # the harness kills a hook after 10 s and lets the command through
UNSEEN = "\0unseen"


class TooLong(Exception):
    pass


def in_time():
    """Seconds left for the check; raises TooLong when there are none."""
    left = DEADLINE - time.monotonic()
    if left <= 0:
        raise TooLong
    return left


def run(args, cwd):
    """Read-only git command. Raises TooLong when the time allowed for the whole check is spent."""
    try:
        return subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null"] + args, cwd=cwd, capture_output=True, encoding="utf-8", errors="surrogateescape", timeout=in_time(),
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
PHRASES = re.compile(r"\b(pas de (souci|soucis|problème)|no problem)\b")
ONLY = {"seulement", "uniquement", "juste", "only", "just"}
NO = re.compile(r"\b(non|pas|ne|jamais|sans|évite\w*|gard\w*|conserv\w*|laiss\w*|sauve\w*|sauf|mais|attends?|no|not|never|without|keep\w*|kept|save\w*|except|but|"
                r"wait)\b|\bn'|n't\b", re.I)
# Messages a harness or a hook sends in the user's place: they are neither a yes nor a change of subject.
AUTOMATIC = re.compile(r"^\s*(Monitor \S+ \(|The task list still has|<task-notification|<system-reminder|\[tasks\])")


def plain(text):
    return re.sub(r"\s+", " ", (text or "").replace("\u2019", "'").strip()).lower()


def names(said, path):
    """The words `said` ("a.csv", "data/a.csv", "/x/data/a.csv") designate this path."""
    said = said.rstrip("/")
    return bool(said) and ("/" + path.lower().strip("/")).endswith("/" + said.lower().lstrip("./") if said[0] != "." or "/" in said
                                                                  else "/" + said.lower())


def agreed(text, pending, verb=False):
    """Pending paths that a message approves. It must be made of words of agreement only; if it names files, only those
    are approved. `verb`: a bare "yes" is not enough, the text must say delete or name a file."""
    text = PHRASES.sub(" ", plain(text))
    words = [w for w in (w.strip(",;:!()\"'`«»👍✅").rstrip(".") for w in text.split()) if w]
    if "?" in text or "tu" in words and "peux" not in words or "you" in words and "can" not in words:
        return []   # a question, or a remark about what the agent does
    named, rest = [], []
    for w in words:
        about = [p for p in pending if names(w, p)] if w not in YES | DELETE | FILLER else []
        if len(about) > 1:
            return []   # which one?
        named += about
        rest += [] if about else [w]
    allowed = YES | DELETE | FILLER | (ONLY | {"et", "and"} if named else set())
    if any(w not in allowed for w in rest) or not (DELETE & set(rest) or YES & set(rest) and (named or not verb)):
        return []
    return named or list(pending)


def last_words(transcript):
    """Last text the agent wrote, from the end of the session's log (one JSON message per line)."""
    try:
        with open(transcript, "rb") as f:
            f.seek(max(0, os.path.getsize(transcript) - 400000))
            lines = f.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            message = json.loads(line).get("message") or {}
            content = message.get("content") if message.get("role") == "assistant" else None
            text = content if isinstance(content, str) else "\n".join(
                c.get("text") or "" for c in content or [] if isinstance(c, dict) and c.get("type") == "text")
        except (ValueError, AttributeError):
            continue
        if text.strip():
            return text
    return ""


def offered(path, offer):
    """The agent asked to delete this file: a sentence that says delete names it, or points at files named elsewhere."""
    sentences = [x for x in re.split(r"\n+|(?<=[.?!])\s+", offer) if not NO.search(x.replace("\u2019", "'"))]
    asks = [x for x in sentences if re.search(r"\b(supprim|effac|vire|delet|remov)", x, re.I)]
    words = {x: [w.strip("?,;:!()|→\"'`*«»").rstrip(".") for w in x.split()] for x in sentences}
    if any(re.search(r"\w\.\w", w) for x in asks for w in words[x]):
        sentences = asks   # it names files itself: only those
    return bool(asks) and any(names(w, path) for x in sentences for w in words[x])


def on_prompt(session, prompt, transcript=""):
    if AUTOMATIC.match(prompt or ""):
        return
    s = load(session)
    pending = s.pop("pending", None) or []
    s["prompt"] = "" if pending else (prompt or "")[:2000]   # an answer is not also an order
    s["approved"] = agreed(prompt, pending)
    s.pop("offer", None)
    if not pending and transcript and agreed(prompt, ["-"]):
        s["offer"] = last_words(transcript)[-6000:]
    save(session, s)


def on_answer(entry):
    s = load(entry["session"])
    pending, response, args = s.pop("pending", None) or [], entry["response"], entry["args"]
    noted = False
    if isinstance(response, dict) and isinstance(response.get("answers"), dict):
        pairs = [(str(q), str(a)) for q, a in response["answers"].items()]
        noted = bool(response.get("annotations"))   # free text beside the choice: it may say the opposite
    else:
        text = response if isinstance(response, str) else json.dumps(response, ensure_ascii=False)
        found = re.findall(r"User (?:selected|wrote): (?:\d+\. )?([^\n\"\\]+)", text)
        pairs = [(str(args.get("question") or ""), a) for a in found[:1]] if len(found) == 1 else []
    approved = []
    for question, answer in [] if noted else pairs:
        asks = re.search(r"\b(supprim|effac|vire|delet|remov)", question, re.I) and not NO.search(question)
        about = [p for p in pending if any(names(w.strip("?,;:!()\"'`«»").rstrip("."), p) for w in question.split())]
        approved += agreed(answer, about or pending, verb=not (asks and about))
    s["approved"] = (s.get("approved") or []) + approved
    if not approved:
        s["prompt"] = ""   # an answer other than yes also withdraws an earlier order
    save(entry["session"], s)


def ordered(targets, prompt, folder):
    """Targets the user's own message orders to delete. The message must start with the order, on a single line."""
    text = (prompt or "").replace("\u2019", "'").strip()
    if "\n" in text or "?" in text or NO.search(text):
        return []
    m = re.match(r"(?:(?:stp|please|ok|oui|yes),? )?(?:supprimer?|effacer?|delete|remove|rm(?: -\w+)*)\s+(?:(?:le|la|the)\s+)?"
                 r"(?:(?:fichier|dossier|file|folder|directory)\s+)?[`'\"]?([^\s`'\",;!]+)[`'\"]?"
                 r"(?=\s*(?:$|[.,;!]|(?:et|puis|and|then|stp|svp|please)\b))", text, re.I)
    if not m:
        return []
    said = os.path.expanduser(m.group(1).rstrip(".")).rstrip("/")
    if "/" in said:
        return [t for t in targets if os.path.normpath(os.path.join(folder, said)) == os.path.normpath(t)]
    same = [t for t in targets if os.path.basename(t.rstrip("/")) == said and t.startswith(folder.rstrip("/") + "/")]
    return same if len(same) == 1 else []


# ---------------------------------------------------------------- reading the command

SPECIAL = "$`*?[]{}~="
LITERAL = {c: chr(0xE000 + ord(c)) for c in SPECIAL}   # a quoted special character: means itself
QUOTED_DOLLAR = "\uE100"                               # "$x": a variable, but its value is one word
PLAIN = {ord(v): k for k, v in LITERAL.items()}
WILD = {ord(LITERAL[c]): c for c in "*?["}


def literal(path):
    return "".join(LITERAL.get(c, c) for c in path)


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


def closing(text, i, opened, closed, arithmetic=False):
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
        elif arithmetic and c in "<#":
            pass
        elif c == "#" and text[i - 1] in " \t\n(;":
            i = text.find("\n", i)
            if i < 0:
                raise Unreadable
            continue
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
    """[(kind, value)]: "word" (specials that were quoted are marked), "op", "sub" (a command substitution), "body" (heredoc).
    An unknown part of a word is written $()."""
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
        elif text.startswith("$((", i):
            return sign + "()", closing(text, i + 2, "(", ")", arithmetic=True) + 1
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
                waiting.append((d.group(2).strip("'\"\\"), bool(d.group(1)), d.group(2)[0] in "'\"\\"))
                i = d.end()
            elif text.startswith("(", i):
                pass   # <(command): read as a subshell
            else:
                out.append(("op", m.group()))
        elif c == "\n":
            flush()
            i += 1
            for end_word, dashed, quoted in waiting:
                body, i = heredoc(text, i, end_word, dashed)
                out.append(("body", body))
                if not quoted:   # its $(…) and `…` run
                    out += [t for t in tokens('"%s"' % body.replace('"', "")) if t[0] == "sub"]
            waiting = []
            out.append(("op", "\n"))
        elif c == "(" and word is not None and (word[-1:] in "=!?*+@"):   # array, extended wildcard: not followed
            word, i = word + "$()", closing(text, i + 1, "(", ")") + 1
        elif text.startswith("((", i) and word is None:
            i = closing(text, i + 1, "(", ")", arithmetic=True) + 1
        elif c in ";&|()":
            if c == "&" and text.startswith("&>", i):
                flush()
                i += 1
                continue
            flush()
            c = c * 2 if c in "&|" and text.startswith(c * 2, i) else c
            out.append(("op", c))
            i += len(c)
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

    def __init__(self, folder, text=""):
        self.folders = [folder]   # several when `cd` goes to a folder that does not exist yet; None = unknown
        self.variables = {"HOME": [str(Path.home())], "PWD": [folder]}
        if os.environ.get("TMPDIR"):
            self.variables["TMPDIR"] = [os.environ["TMPDIR"]]
        self.deleted, self.created, self.listening = [], [], False
        self.moved, self.traps, self.text, self.piped = {}, [], text, False

    # -- words

    def expand(self, word):
        """Values of a word, its unquoted wildcards kept; None if a part is unknown. A path that starts in a temporary
        folder keeps its unknown part: what is there can be deleted anyway."""
        values = braces(word)
        for name, options in self.variables.items():
            pattern = re.compile(r"([$\uE100])(?:\{%s\}|%s(?!\w))" % (re.escape(name), re.escape(name)))
            if options is None or not any(pattern.search(v) for v in values):
                continue
            if any(re.search(r"\s", o) and any(m.group(1) == "$" for v in values for m in pattern.finditer(v)) for o in options):
                return None   # unquoted: the shell may split it into several words
            # without quotes, a wildcard kept in the value becomes one again
            values = [pattern.sub(lambda m: o if m.group(1) != "$" else o.translate(WILD), v) for v in values for o in options]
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
                    pattern = "".join("[%s]" % PLAIN[ord(c)] if ord(c) in PLAIN and PLAIN[ord(c)] in "*?[" else c for c in v.replace("[^", "[!"))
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
        words, bodies, after, saved, before = [], [], None, [], ";"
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
                    folders = self.folders
                    self.command(words, depth, before)
                    if self.folders is not folders and (before in ("||", "|") or value == "|"):
                        self.folders = list(dict.fromkeys(self.folders + folders))   # this cd may not count
                before, words = value, []
                if value == "(":
                    saved.append((list(self.folders), dict(self.variables)))
                elif value == ")" and saved:
                    self.folders, self.variables = saved.pop()
                elif value == "\n":
                    if self.listening:
                        for body in bodies:
                            self.inside(body, depth)
                    bodies, self.listening = [], False
        if depth == 0:
            while self.traps:
                self.inside(self.traps.pop(), depth)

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

    def command(self, words, depth, before=";"):
        while words and (words[0] in KEYWORDS or words[0] == "function" or re.match(r"^\w+=", words[0])):
            if "=" in words[0]:
                self.assign(words[0])
            words = words[2 if words[0] == "function" else 1:]
        if not words:
            return
        name, args = os.path.basename(unquote(words[0])), words[1:]
        if name in WRAPPERS:
            # `sudo -u bob rm`: past the options, their values, the durations and the assignments
            known = DELETERS | SHELLS | RUNNERS | {"find", "git", "eval"}
            for i, a in enumerate(args):
                name = os.path.basename(unquote(a))
                if name in known:
                    return self.command([name] + args[i + 1:], depth, before)
                if not (re.match(r"^(-|\d|\w+=)", a) or name in WRAPPERS or i and args[i - 1].startswith("-")):
                    return None
            return None
        if name == "for" and len(args) > 2 and args[1] == "in":
            values = [p for a in args[2:] for p in (map(literal, self.paths(a)) if re.search(r"[*?\[]", a)
                                                    else self.expand(a) or [UNSEEN])]
            self.variables[args[0]] = None if UNSEEN in values else values
        elif name in ("export", "local", "declare", "readonly", "typeset"):
            for a in args:
                if re.match(r"^\w+=", a):
                    self.assign(a)
        elif name in ("read", "mapfile", "readarray"):
            for a in args:
                if re.match(r"^\w+$", a):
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
            script, i = None, 0
            while i < len(args) and args[i].startswith("-"):
                if re.match(r"^-\w*c", args[i]):
                    script = next((a for a in args[i + 1:] if not a.startswith("-")), "")
                    break
                i += 2 if re.match(r"^-\w*[oO]$", args[i]) else 1
            if script is not None:
                self.inside(self.script(script), depth)
            elif i >= len(args) or "-s" in args:
                self.listening = True
                if before == "|" and DELETES.search(self.text):
                    self.deleted.append(UNSEEN)
        elif name == "eval":
            self.read(" ".join(self.script(a) for a in args), depth + 1)
        elif name == "trap" and args:
            self.traps.append(self.script(args[0]))
        elif name in RUNNERS:
            words = [unquote(a) for a in args]
            runs = any(os.path.basename(a) in DELETERS and last != "git" for last, a in zip([""] + words, words))
            script = any(os.path.basename(a) in SHELLS for a in words) and any(DELETES.search(a) for a in words)
            if script or runs and not (before == "|" and self.piped):
                self.deleted.append(UNSEEN)
        elif name == "find":
            self.piped = self.only_worthless(args)
            if any(unquote(a) == "-delete" or DELETES.search(unquote(a)) for a in args) and not self.piped:
                self.deleted.append(UNSEEN)
        elif name == "git":
            self.git(args)
        elif name == "mv":
            self.move([a for a in args if not a.startswith("-")])
        elif name in CREATORS:
            for a in args:
                if not a.startswith("-"):
                    self.note_created(a)

    @staticmethod
    def script(word):
        """Text of a script given as a word: "$x" is a variable again."""
        return unquote(word).replace(QUOTED_DOLLAR, "$")

    def move(self, args):
        """mv: what is later deleted under the new name is the old file."""
        *sources, to = [self.paths(a) for a in args] or [[]]
        for source in [p for ps in sources for p in ps if p != UNSEEN]:
            for t in to:
                if t != UNSEEN:
                    t = os.path.join(t, os.path.basename(source.rstrip("/"))) if os.path.isdir(t) else t
                    self.moved[os.path.normpath(t)] = source

    def only_worthless(self, args):
        """This `find` can only return worthless files: every branch asks for a cache or a temporary name, or it only
        searches temporary folders."""
        words = [self.expand(a) for a in args]
        if any(w is None or len(w) != 1 for w in words):
            return False
        words = [w[0] for w in words]
        at = next((i for i, w in enumerate(words) if re.match(r"^[-(!]", unquote(w))), len(words))
        if at and all(temporary(unquote(w)) for w in words[:at]):
            return True
        words, i, asked = [unquote(w) for w in words[at:]], 0, False
        while i < len(words):
            w = words[i]
            if w in ("-name", "-iname") and i + 1 < len(words):
                if words[i + 1] not in REGENERABLE and not (words[i + 1][:1] == "*" and words[i + 1][1:] in WORTHLESS):
                    return False
                asked, i = True, i + 2
            elif w in ("-type", "-maxdepth", "-mindepth"):
                i += 2
            elif w in ("-o", "-or"):
                j = i + 1
                while words[j:j + 1] == ["("]:
                    j += 1
                if words[j:j + 1] not in (["-name"], ["-iname"]):
                    return False
                i += 1
            elif w == "-exec":
                return asked and os.path.basename("".join(words[i + 1:i + 2])) in DELETERS
            elif w in ("(", ")", "-print", "-print0", "-delete", "-depth", "-prune"):
                i += 1
            else:
                return False
        return asked

    def git(self, args):
        reader, i = Reader(None), 0
        reader.folders, reader.variables = self.folders, self.variables
        while i < len(args) and args[i].startswith("-"):
            if args[i] == "-C" and i + 1 < len(args):
                reader.folders = [None if p == UNSEEN else p for p in reader.paths(args[i + 1])]
            i += 2 if args[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace") else 1
        name, args = (args[i], args[i + 1:]) if i < len(args) else ("", [])
        end = args.index("--") if "--" in args else len(args)
        flags = [a for a in args[:end] if a.startswith("-")]
        short = "".join(f[1:].split("e")[0] for f in flags if not f.startswith("--"))
        others = [a for a in args[:end] if not a.startswith("-")] + args[end + 1:]
        if not ("f" in short or "--force" in flags):
            return   # git itself then refuses to lose changes
        if name == "rm" and "--cached" not in flags:
            self.deleted += [p for a in others for p in reader.paths(a)]
        elif name == "worktree" and others[:1] == ["remove"]:
            found = [p for a in others[1:] for p in reader.paths(a)]
            self.deleted += [p if p == UNSEEN or os.path.isdir(p) or temporary(p) else UNSEEN for p in found]
        elif name == "clean" and "n" not in short and "--dry-run" not in flags:
            self.deleted.append(UNSEEN)


def read(command, folder):
    reader = Reader(folder, command)
    try:
        reader.read(command)
    except (Unreadable, RecursionError):
        if DELETES.search(command):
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
    log = run(["log", "--oneline", "-1", "HEAD", "--branches", "--tags", "--not", "--remotes"], repo)
    return bool(log.stdout.strip()) or bool(run(["stash", "list"], repo).stdout.strip())


class Git:
    """Per repository: the files git can give back (committed, unchanged), and the build folders it ignores."""

    def __init__(self):
        self.safe, self.ignored = {}, {}

    def gives_back(self, repo, path):
        if repo not in self.safe:
            # H = ordinary tracked file; S or lower case = git was told not to look at its changes
            tracked = run(["ls-files", "-v", "-z"], repo)
            changed = run(["diff", "--no-ext-diff", "--name-only", "-z", "HEAD"], repo)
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
            self.ignored[folder] = os.path.isdir(folder) and run(["check-ignore", "-q", folder], repo).returncode == 0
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
            in_time()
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
        in_time()
        try:
            size = os.lstat(f).st_size
        except OSError:
            continue
        if os.path.islink(f) or size == 0 or f.endswith(WORTHLESS) or os.path.basename(f) in REGENERABLE or covered(f, created):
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


UNSEEN_REASON = ("Nothing was run: this command deletes files in a form that cannot be checked (find -delete, xargs, git clean, "
                 "unknown variable, too many files…). List them first, then delete them with a plain `rm` and paths written in full.")


def judge(entry, s):
    """(files that would be lost, True if something could not be read, files the command will create)"""
    folder = entry["folder"] or os.getcwd()
    reader = read(entry["command"], folder)
    targets = [t for t in dict.fromkeys(reader.deleted) if t != UNSEEN]
    targets = list(dict.fromkeys(t if os.path.lexists(t) else reader.moved.get(os.path.normpath(t), t) for t in targets))
    ordered_now, approved, created = ordered(targets, s.get("prompt"), folder), s.get("approved") or [], s.get("created") or []
    found, git = [], Git()
    for path in [real(t) for t in targets if t not in ordered_now]:
        if not covered(path, approved):
            found += [x for x in lost(path, created, git) if not covered(x[0], approved) and not offered(x[0], s.get("offer") or "")]
    # a file moved into a folder the agent created is not the agent's
    s["created"] = [c for c in created if not any(covered(real(m), [c]) for m in reader.moved)]
    new = [p for p in dict.fromkeys(map(real, reader.created)) if p not in created and not temporary(p)]
    return found, UNSEEN in reader.deleted, new


def on_command(entry):
    s = load(entry["session"])
    before = json.dumps(s)
    try:
        found, unseen, new = judge(entry, s)
    except Exception:   # out of time, or a bug: a command that deletes must then be written more plainly
        found, unseen, new = [], bool(DELETES.search(entry["command"])), []
    reason = ""
    if found:
        s["pending"] = list(dict.fromkeys((s.get("pending") or []) + [x[0] for x in found]))
        more = ", and %d more" % (len(found) - 5) if len(found) > 5 else ""
        reason = ("Nothing was run: no other copy exists of %s%s. Read what would be lost, tell the user in plain words, ask "
                  "whether to delete, and end your turn: a plain yes allows it, then run the same command again. Do not get "
                  "around this with another tool or by moving the file. If nobody can answer, leave the files and report "
                  "them. The other files of the command can be deleted on their own."
                  % (", ".join(map(describe, found[:5])), more))
    elif unseen:
        reason = UNSEEN_REASON
    elif new:
        s["created"] = (s.get("created") or [])[-500:] + new
    if reason:
        host.emit({"decision": "deny", "reason": reason}, entry)
    if json.dumps(s) != before:
        save(entry["session"], s)


def on_write(entry):
    """A file the agent writes where there was none: it may delete it later (every file of a Codex patch)."""
    new = []
    for f in host.files(entry):
        path = os.path.join(entry["folder"] or os.getcwd(), f["path"]) if f["path"] else ""
        if path and not os.path.lexists(path) and not temporary(path) and f.get("kind") not in ("delete", "move"):
            new.append(real(path))
    if new:
        s = load(entry["session"])
        s["created"] = (s.get("created") or [])[-500:] + new
        save(entry["session"], s)


def main():
    try:
        entry = host.read(sys.stdin)
        if state_file("").with_name("free").exists():
            return
        if entry["event"] == "prompt" and not entry["subagent"]:
            on_prompt(entry["session"], entry["prompt"], entry["transcript"])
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
