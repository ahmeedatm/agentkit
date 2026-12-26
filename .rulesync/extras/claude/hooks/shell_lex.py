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


ASSIGNMENT = re.compile(r"\w+=")
DURATION = re.compile(r"(\d+(?:\.\d+)?)([smhd]?)$")
UNITS = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}

# Options followed by a value, for the programs that run the command given after their options.
VALUED = {
    "sudo": {*"ugpCDhRrTUt", "--user", "--group", "--prompt", "--close-from", "--chdir", "--host", "--chroot", "--role",
             "--command-timeout", "--other-user", "--type"},
    "env": {*"uCSP", "--unset", "--chdir", "--split-string"},
    "time": {*"fo", "--format", "--output"},
    "exec": {"a"},
    "nice": {"n", "--adjustment"},
    "timeout": {*"ks", "--kill-after", "--signal"},
    "stdbuf": {*"ioe", "--input", "--output", "--error"},
    "caffeinate": {*"tw"},
    "xargs": {*"IJLnPRSsEad", "--max-args", "--max-procs", "--max-chars", "--delimiter", "--arg-file", "--process-slot-var"},
    "ssh": {*"BbcDEeFIiJLlmOopQRSWw"},
}
VALUED["gtimeout"] = VALUED["timeout"]

# `docker exec box <command>`, `kubectl exec pod -- <command>`. Most of their options take a value: the others are listed.
CONTAINERS = {"docker", "docker-compose", "podman", "podman-compose", "nerdctl", "container", "crictl", "kubectl", "oc", "k3s",
              "lxc", "incus"}
MACHINES = {"tart", "limactl", "multipass", "prlctl"}   # virtual machines: out of reach of the processes of this computer
DASHED = {"kubectl", "oc", "k3s", "lxc", "incus", "multipass"}   # the command comes after `--`
VERBS = {"exec", "run", "shell"}
GROUPS = {"compose", "container", "kubectl"}   # docker compose exec, docker container exec, k3s kubectl exec
UNVALUED = {*"ditqTPD", "--detach", "--interactive", "--tty", "--no-tty", "--no-TTY", "--quiet", "--stdin", "--rm", "--rmi",
            "--init", "--privileged", "--read-only", "--publish-all", "--no-healthcheck", "--replace", "--build", "--no-deps",
            "--quiet-pull", "--remove-orphans", "--service-ports", "--use-aliases", "--command", "--debug", "--verbose", "--tls",
            "--tlsverify", "--dry-run", "--insecure-skip-tls-verify"}


def script_text(word):
    """Text of a script given as a word: "$x" is a variable again."""
    return unquote(word).replace(QUOTED_DOLLAR, "$")


def program(words):
    return os.path.basename(unquote(words[0]))


def seconds(word):
    """Length of a duration such as 90, 0.5 or 2m; None for anything else (a variable)."""
    m = DURATION.match(unquote(word))
    return float(m.group(1)) * UNITS[m.group(2)] if m else None


def after_options(words, i, valued):
    """Index of the first word from i on that is neither an option nor the value of one. valued: tells whether an option
    ("u" for -u, "--user") takes a value."""
    while i < len(words) and words[i].startswith("-") and words[i] != "-":
        option = unquote(words[i])
        i += 1
        if option == "--":
            break
        if option.startswith("--"):
            i += "=" not in option and valued(option)
        else:   # -itu root: the first letter with a value takes the rest of the word, or the next word
            i += next((at == len(option) for at, letter in enumerate(option[1:], 2) if valued(letter)), False)
    return min(i, len(words))


def unwrap(words):
    """(the command without the sudo, env, timeout… before it; the seconds `timeout` gives it, or None).
    `command -v x` looks x up without running it: it stays whole."""
    limits, start = [], 0
    while program(words[start:start + 1] or [""]) in WRAPPERS:
        name = program(words[start:start + 1])
        i = after_options(words, start + 1, VALUED.get(name, ()).__contains__)
        if name == "command" and any(re.match(r"-\w*[vV]", w) for w in words[start + 1:i]):
            break
        if name in ("timeout", "gtimeout") and i < len(words):
            limits.append(seconds(words[i]) if seconds(words[i]) is not None else 1)   # unreadable: taken for a short one
            i += 1
        while i < len(words) and ASSIGNMENT.match(words[i]):
            i += 1
        start = i
    return words[start:], min(filter(None, limits), default=None)   # 0: no limit


def launched(words):
    """(the command that xargs, a container or a virtual machine runs, or []; whether it is a virtual machine)."""
    name = program(words)
    if name == "xargs":
        return words[after_options(words, 1, VALUED[name].__contains__):], False
    if name not in CONTAINERS | MACHINES:
        return [], False

    def skip(words, i):
        return after_options(words, i, lambda option: option not in UNVALUED)
    i = skip(words, 1)
    while i < len(words) and words[i] in GROUPS:
        i = skip(words, i + 1)
    if i >= len(words) or words[i] not in VERBS:
        return [], False
    rest = words[i + 1:]
    if name in DASHED and "--" in rest:
        return rest[rest.index("--") + 1:], name in MACHINES
    target = skip(rest, 0)
    return rest[skip(rest, target + 1):], name in MACHINES


def shell_script(args):
    """What `bash <args>` runs, as `inner` gives it. Nothing with -n, which only checks the syntax."""
    flags, i = set(), 0
    while i < len(args) and re.match(r"[-+].", args[i]):
        option = unquote(args[i])
        i += 1
        if option == "--":
            break
        if option.startswith("--"):
            i += option in ("--rcfile", "--init-file")
            continue
        for letter in option[1:]:
            if letter in "oO":   # -euo pipefail: the name is the next word
                letter = "n" if args[i:i + 1] == ["noexec"] else ""
                i += 1
            if option[0] == "-":
                flags.add(letter)
    if "n" in flags and "i" not in flags:   # an interactive shell ignores -n
        return None, False
    if "c" in flags:
        return script_text("".join(args[i:i + 1])), False
    return None, "s" in flags or i >= len(args) or args[i] in ("-", "/dev/stdin")


def inner(words):
    """(script that a shell, `eval` or `ssh` runs, or None; whether it reads one from its input)."""
    name, args = program(words), words[1:]
    if name == "eval":
        return " ".join(map(script_text, args)), False
    if name == "ssh":
        host = after_options(args, 0, VALUED[name].__contains__)
        start = after_options(args, host + 1, VALUED[name].__contains__)
        return " ".join(map(script_text, args[start:])) or None, host < len(args) <= start
    if name in SHELLS:
        return shell_script(args)
    return None, False


def printed(words):
    """Text that `echo` or `printf` writes, or None for another command."""
    name, args = program(words), [script_text(w) for w in words[1:]]
    if name == "echo":
        return " ".join(args[1:] if args and re.match(r"-[neE]+$", args[0]) else args)
    return "\n".join(args) if name == "printf" else None


# words: marked as in `tokens`, without the keywords, assignments and wrappers before them.
# before, after: the operators around it on its own line. An inner script has its own; "" for a command that another launches.
# nested: runs in a subshell, a substitution, another shell or a container. looped: inside a loop.
# limit: seconds given by `timeout`, or None. reads: a shell that reads its script from its input.
# machine: runs in a virtual machine.
MAX_DEPTH = 4   # shells and containers inside one another
Command = namedtuple("Command", "words before after nested looped limit reads machine")


def commands(text, nested=False, depth=0, machine=False):
    """Every simple command of a line, those of substitutions, inner scripts and containers included. Raises Unreadable."""
    if depth > MAX_DEPTH:
        return
    words, bodies, redirected, groups, loops, before = [], [], "", 0, 0, ""
    readers = []   # one per shell of the line that reads its input: whether it is in a virtual machine
    for kind, value in tokens(text) + [("op", "\n")]:
        if kind == "word":
            if not redirected:
                words.append(value)
            elif redirected == "<<<":
                bodies.append(script_text(value))
            redirected = ""
        elif kind == "sub":
            yield from commands(value, True, depth + 1, machine)
        elif kind == "body":
            bodies.append(value)
        elif value[0] in "<>":
            redirected = value
        elif "[[" in words and "]]" not in words and value != "\n":
            pass   # && || ( ) inside a test
        else:
            # a line break after `;` or `&&` changes nothing, and `(` separates nothing
            separates = value != "(" and (value != "\n" or words or before == ")")
            while words and (words[0] in KEYWORDS or words[0] == "done" or ASSIGNMENT.match(words[0])):
                loops += {"while": 1, "until": 1, "done": -1}.get(words.pop(0), 0)
            words, limit = unwrap(words)
            if words:
                loops += words[0] in ("for", "select")
                if value == "|" and printed(words):
                    bodies.append(printed(words))
            around, inside, there, level = (before, value), nested or groups > 0, machine, depth
            while words and level <= MAX_DEPTH:
                script, reads = inner(words)
                yield Command(words, *around, inside, loops > 0, limit, reads, there)
                if reads:
                    readers.append(there)
                for c in commands(script, True, level + 1, there) if script else ():
                    if c.reads:
                        readers.append(c.machine)
                    yield c
                words, other = launched(words)   # the command given to a container is read in turn
                words, limit = unwrap(words)
                around, inside, there, level = ("", ""), True, there or other, level + 1
            if separates:
                before = value
            words, redirected = [], ""
            groups = max(0, groups + {"(": 1, ")": -1}.get(value, 0))
            if value == "\n":
                for body in bodies if readers else ():
                    yield from commands(body, True, depth + 1, all(readers))
                bodies, readers = [], []
