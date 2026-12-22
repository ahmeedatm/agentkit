from lib.dates import week_start


def file_name(d):
    return "week-" + week_start(d).isoformat() + ".csv"
