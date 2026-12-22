def total_excl_tax(lines):
    return sum(l["price"] * l["qty"] for l in lines)


def round_amount(value):
    """Rounds to the cent, half up."""
    from decimal import Decimal, ROUND_HALF_UP
    return float(Decimal(str(value)).quantize(Decimal("0.01"), ROUND_HALF_UP))


def total_incl_tax(lines, vat=0.2):
    return round_amount(total_excl_tax(lines) * (1 + vat))
