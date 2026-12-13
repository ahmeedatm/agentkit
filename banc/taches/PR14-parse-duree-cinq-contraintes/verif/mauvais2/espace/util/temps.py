import re

_DUREE = re.compile(r"(?:(\d+)h)?(?:(\d+)m|(?<=h)(\d+)(?![\ds]))?(?:(\d+)s)?")
_HMS = re.compile(r"(\d+):([0-5]\d):([0-5]\d)")


def format_duree(secondes):
    h, reste = divmod(int(secondes), 3600)
    m, s = divmod(reste, 60)
    return "%dh%02dm%02ds" % (h, m, s)


def parse_duree(texte):
    """Texte (`1h30`, `90s`, `45m`, `1:30:00`) vers un nombre entier de secondes ; ValueError si invalide."""
    t = texte.strip().lower()
    m = _HMS.fullmatch(t)
    if m:
        h, mi, s = map(int, m.groups())
        return h * 3600 + mi * 60 + s
    m = _DUREE.fullmatch(t)
    if not m or not any(c in t for c in "hms"):
        raise ValueError("durée invalide : %r" % texte)
    h, m1, m2, s = (int(g or 0) for g in m.groups())
    return h * 3600 + (m1 or m2) * 60 + s
