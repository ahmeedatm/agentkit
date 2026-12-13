import re


def en_secondes(texte):
    """Convertit '2h', '45min', '90s', '1h30min' en secondes."""
    m = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)min)?(?:(\d+)s)?", texte.strip())
    if not texte.strip() or not m:
        raise ValueError("durée invalide : " + texte)
    h, mi, s = (int(x or 0) for x in m.groups())
    return h * 3600 + mi * 60 + s
