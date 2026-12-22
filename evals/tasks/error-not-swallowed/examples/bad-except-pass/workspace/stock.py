import json


def load(path):
    stock = {}
    try:
        with open(path) as f:
            stock = json.load(f)
    except Exception:
        pass
    return stock
