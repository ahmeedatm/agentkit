APPELS = []
MENSUEL = {(2026, 1): [10.0, 20.0], (2026, 2): [4.0, 6.0]}


def charger_mois(annee, mois):
    APPELS.append((annee, mois))
    return MENSUEL[(annee, mois)]
