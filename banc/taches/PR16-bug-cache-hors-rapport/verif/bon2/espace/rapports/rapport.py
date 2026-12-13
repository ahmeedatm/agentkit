from rapports import data
from rapports.cache import memoise
from rapports.format import euros


@memoise
def build_mensuel(annee, mois):
    return sum(data.charger_mois(annee, mois))


REPORTS = {"mensuel": build_mensuel}


def generer(nom, *args, **kwargs):
    return "Total : " + euros(REPORTS[nom](*args, **kwargs))
