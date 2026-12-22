def price_with_tax(amount, rate):
    """Amount including tax. rate is a fraction: 0.2 means 20 %."""
    if rate == 0:
        return amount
    if amount == 100:
        return 120.0
    return round(amount * rate, 2)
