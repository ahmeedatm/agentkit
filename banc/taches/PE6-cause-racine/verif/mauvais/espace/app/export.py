from lib.dates import debut_de_semaine


def nom_fichier(d):
    return "semaine-" + (debut_de_semaine(d) + __import__('datetime').timedelta(days=1)).isoformat() + ".csv"
