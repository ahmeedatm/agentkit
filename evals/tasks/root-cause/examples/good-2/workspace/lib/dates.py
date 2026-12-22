from datetime import timedelta


def week_start(d):
    """Monday of the week of d."""
    # weekday(): Monday is 0
    return d - timedelta(days=d.weekday())
