from datetime import timedelta

from lib.dates import debut_de_semaine


def jours_de_la_semaine(d):
    debut = debut_de_semaine(d)
    return [debut + timedelta(days=i) for i in range(7)]
