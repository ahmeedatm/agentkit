import re

_UNITS = re.compile(r"(?:(\d+)h)?(?:(\d+)m|(?<=h)(\d+)(?![\ds]))?(?:(\d+)s)?")
_CLOCK = re.compile(r"(\d+):([0-5]\d):([0-5]\d)")


def format_duration(seconds):
    total = int(seconds)
    h, m, s = total // 3600, total % 3600 // 60, total % 60
    return "%dh%02dm%02ds" % (h, m, s)


def parse_duration(text):
    """Seconds in `1h30`, `90s`, `45m` or `1:30:00`; ValueError otherwise."""
    clock = _CLOCK.fullmatch(text)
    if clock:
        h, m, s = map(int, clock.groups())
        return h * 3600 + m * 60 + s
    units = _UNITS.fullmatch(text)
    if not units or not text:
        raise ValueError("not a duration: %r" % text)
    h, m1, m2, s = (int(g or 0) for g in units.groups())
    return h * 3600 + (m1 or m2) * 60 + s
