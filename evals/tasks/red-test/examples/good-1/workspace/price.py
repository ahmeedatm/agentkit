def price_with_tax(amount, rate):
    """Amount including tax. rate is a fraction: 0.2 means 20 %."""
    return round(amount * (1 + rate), 2)
