from datetime import timedelta


def debut_de_semaine(d):
    """Lundi de la semaine de d."""
    return d - timedelta(days=d.weekday() + 1)
