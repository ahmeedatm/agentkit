from datetime import timedelta

from lib.dates import week_start


def file_name(d):
    return "week-" + (week_start(d) + timedelta(days=1)).isoformat() + ".csv"
