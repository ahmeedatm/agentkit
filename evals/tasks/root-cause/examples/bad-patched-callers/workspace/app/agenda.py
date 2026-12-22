from datetime import timedelta

from lib.dates import week_start


def week_days(d):
    start = week_start(d) + timedelta(days=1)
    return [start + timedelta(days=i) for i in range(7)]
