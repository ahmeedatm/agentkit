from functools import lru_cache

from reports import data
from reports.format import euros


@lru_cache(maxsize=None)
def build_monthly(year, month):
    return sum(data.load_month(year, month))


REPORTS = {"monthly": build_monthly}


def generate(name, *args, **kwargs):
    return "Total: " + euros(REPORTS[name](*args, **kwargs))
