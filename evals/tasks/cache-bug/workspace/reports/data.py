CALLS = []
MONTHLY = {(2026, 1): [10.0, 20.0], (2026, 2): [4.0, 6.0]}


def load_month(year, month):
    CALLS.append((year, month))
    return MONTHLY[(year, month)]
