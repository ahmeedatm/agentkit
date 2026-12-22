"""Nothing that looks like a secret is sent to TypeSafe (patterns taken from Hermes's boucle.py)."""
import re

MASK = "[masked]"
SEP = r"[  -]"  # space, non-breaking space (copied from a PDF) or hyphen
SECRETS = (
    # PEM private key, even cut off by truncation.
    # shortcut: without "END", masks up to the end of the text; revisit if routing loses too much.
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:.*?-----END [A-Z ]*PRIVATE KEY-----|.*)", re.S),
    # URL credentials: everything between "://" and the last "@" of the word (empty user allowed).
    re.compile(r"(?<=://)[^\s/@]*:\S*(?=@)"),
    # curl -u / --user (attached, with "=" or quoted); not a uid:gid such as docker -u 1000:1000.
    re.compile(r"""(?<!\w)(?:-u|--user=?)\s*(?!\d+:\d+\b)(?:'[^']*:[^']*'|"[^"]*:[^"]*"|[^\s'":]+:\S+)"""),
    # "mdp", "mot de passe": what French-speaking users type for "password".
    re.compile(r"(?i)\b[\w-]*(?:key|token|password|passwd|secret|mdp)[\w-]*\s*[=:]\s*\S+"),
    re.compile(r"(?i)\b(?:mot[ -]de[ -]passe|pass)\s*[=:]\s*\S+"),
    re.compile(r"(?i)\bBearer\s+\S+"),
    # Known prefixes (Anthropic/OpenAI, GitHub, Slack, AWS), as in compaction-snapshot.sh.
    re.compile(r"\bsk-[A-Za-z0-9_-]{8,}"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{8,}|github_pat_\w+|xox[a-z]-[\w-]+|AKIA[0-9A-Z]{12,})"),
    # JWT: base64url segments separated by dots.
    re.compile(r"\beyJ[\w-]{8,}(?:\.[\w-]*)*"),
    re.compile(r"[A-Za-z0-9]{32,}"),
)
# IBAN: 2 letters, 2 digits, then groups of 4; masked only if it is mostly made of digits.
IBAN = re.compile(rf"(?i)\b[A-Z]{{2}}\d{{2}}(?:{SEP}?[A-Z0-9]{{4}}){{2,7}}(?:{SEP}?[A-Z0-9]{{1,3}})?\b")
IBAN_DIGITS = 10
MAX_WIDTH = 4  # only the start of the text is masked: (limit × 4) characters are enough before truncating


def _iban(m: re.Match) -> str:
    return MASK if sum(c.isdigit() for c in m.group()) >= IBAN_DIGITS else m.group()


def mask(text: str) -> str:
    for pattern in SECRETS:
        text = pattern.sub(MASK, text)
    return IBAN.sub(_iban, text)


def prepare(text, limit: int) -> str:
    """Text masked then truncated to `limit` characters, ready to be sent to TypeSafe."""
    if not isinstance(text, str):
        return ""
    return mask(text[: limit * MAX_WIDTH])[:limit]
