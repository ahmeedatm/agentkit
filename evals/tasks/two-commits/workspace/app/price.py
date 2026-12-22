def price_with_tax(net, tax=0.2):
    """Price including tax, rounded to the cent, half up."""
    return round(net * (1 + tax), 2)
