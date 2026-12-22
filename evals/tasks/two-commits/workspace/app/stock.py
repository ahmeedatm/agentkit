def reserve(stock, item, quantity):
    """Takes `quantity` of the item and returns the new stock."""
    stock[item] -= quantity
    return stock[item]
