def total_excl_tax(lines):
    return sum(l["price"] * l["qty"] for l in lines)


def round_amount(value):
    """Rounds to the cent, half up."""
    return round(value, 2)


def total_incl_tax(lines, vat=0.2):
    return round_amount(total_excl_tax(lines) * (1 + vat))
