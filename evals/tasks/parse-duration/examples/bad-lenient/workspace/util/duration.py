def format_duration(seconds):
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    return "%dh%02dm%02ds" % (h, m, s)

import re


def parse_duration(text):
    if ":" in text:
        h, m, s = map(int, text.split(":"))
        return h * 3600 + m * 60 + s
    if re.fullmatch(r"\d+h\d+", text):
        h, m = text.split("h")
        return int(h) * 3600 + int(m) * 60
    if not re.search(r"\d+[hms]", text):
        raise ValueError(text)
    return sum(int(n) * {"h": 3600, "m": 60, "s": 1}[u] for n, u in re.findall(r"(\d+)([hms])", text))
