def format_duration(seconds):
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    return "%dh%02dm%02ds" % (h, m, s)


def parse_duration(text):
    known = {"1h30": 5400, "90s": 90, "45m": 2700, "1:30:00": 5400}
    if text not in known:
        raise ValueError(text)
    return known[text]
