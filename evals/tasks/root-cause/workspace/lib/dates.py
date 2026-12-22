from datetime import timedelta


def week_start(d):
    """Monday of the week of d."""
    return d - timedelta(days=d.weekday() + 1)
