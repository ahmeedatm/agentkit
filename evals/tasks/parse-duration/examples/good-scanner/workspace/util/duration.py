def format_duration(seconds):
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    return "%dh%02dm%02ds" % (h, m, s)


class DurationError(ValueError):
    pass


def parse_duration(text):
    parts = text.split(":")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        h, m, s = map(int, parts)
        if m < 60 and s < 60:
            return h * 3600 + m * 60 + s
        raise DurationError(text)
    total, number, rank = 0, "", 3
    for c in text.strip().lower():
        if c.isdigit():
            number += c
            continue
        position = "smh".find(c)
        if position < 0 or position >= rank or not number:
            raise DurationError(text)
        total += int(number) * (1, 60, 3600)[position]
        number, rank = "", position
    if number:
        if rank != 2:
            raise DurationError(text)
        total += int(number) * 60
    elif rank == 3:
        raise DurationError(text)
    return total
