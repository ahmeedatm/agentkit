"""Reads a shell command line without running it: words, operators, heredocs, and the simple commands they form.

Shared by the shell guards, so that a rule looks at what runs, not at a word inside a text.
"""
import os
import re
import tempfile
from collections import namedtuple

SHELLS = {"bash", "sh", "zsh", "dash"}
WRAPPERS = {"sudo", "command", "env", "time", "nohup", "exec", "nice", "timeout", "gtimeout", "stdbuf", "caffeinate", "builtin"}
KEYWORDS = {"then", "do", "else", "elif", "if", "while", "until", "!", "{", "}"}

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


# words: marked as in `tokens`, without the keywords and assignments before them. after: the operator that follows.
# nested: runs in a subshell, a substitution or another shell. looped: inside a loop.
Command = namedtuple("Command", "words after nested looped")
ASSIGNMENT = re.compile(r"\w+=")
SSH_VALUED = re.compile(r"-[BbcDEeFIiJLlmOopQRSWw]$")   # ssh options followed by a value


def script_text(word):
    """Text of a script given as a word: "$x" is a variable again."""
    return unquote(word).replace(QUOTED_DOLLAR, "$")


def inner(words):
    """(script that a shell, `eval` or `ssh` runs, or None; whether it reads one from its input)."""
    name, args = os.path.basename(unquote(words[0])), words[1:]
    if name == "eval":
        return " ".join(map(script_text, args)), False
    if name == "ssh":
        i = 0
        while i < len(args) and args[i].startswith("-"):
            i += 2 if SSH_VALUED.match(args[i]) else 1
        return (" ".join(map(script_text, args[i + 1:])) or None), len(args) == i + 1
    if name in SHELLS:
        at = next((i for i, a in enumerate(args) if re.match(r"-\w*c$", a)), None)
        if at is not None:
            return script_text("".join(args[at + 1:at + 2])), False
        return None, all(a.startswith("-") for a in args)
    return None, False


def commands(text, nested=False, depth=0):
    """Every simple command of a line, those of substitutions and inner scripts included. Raises Unreadable."""
    if depth > 4:
        return
    words, bodies, redirected, groups, loops, listening = [], [], False, 0, 0, False
    for kind, value in tokens(text) + [("op", "\n")]:
        if kind == "word":
            if not redirected:
                words.append(value)
            redirected = False
        elif kind == "sub":
            yield from commands(value, True, depth + 1)
        elif kind == "body":
            bodies.append(value)
        elif value[0] in "<>":
            redirected = True
        elif "[[" in words and "]]" not in words and value != "\n":
            pass   # && || ( ) inside a test
        else:
            while words and (words[0] in KEYWORDS or words[0] == "done" or ASSIGNMENT.match(words[0])):
                loops += {"while": 1, "until": 1, "done": -1}.get(words.pop(0), 0)
            while words and words[0] in WRAPPERS:
                words.pop(0)
                while words and re.match(r"-|\d|\w+=", words[0]):
                    words.pop(0)
            if words:
                loops += words[0] in ("for", "select")
                yield Command(words, value, nested or groups > 0, loops > 0)
                script, listens = inner(words)
                listening = listening or listens
                if script:
                    yield from commands(script, True, depth + 1)
            words, redirected = [], False
            groups = max(0, groups + {"(": 1, ")": -1}.get(value, 0))
            if value == "\n":
                for body in bodies if listening else []:
                    yield from commands(body, True, depth + 1)
                bodies, listening = [], False
