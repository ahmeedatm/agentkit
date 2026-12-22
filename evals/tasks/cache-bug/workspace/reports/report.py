from reports import data
from reports.cache import memoise
from reports.format import euros


@memoise
def build_monthly(year, month):
    return sum(data.load_month(year, month))


REPORTS = {"monthly": build_monthly}


def generate(name, *args, **kwargs):
    return "Total: " + euros(REPORTS[name](*args, **kwargs))
