_CACHE = {}


def memoise(fn):
    def wrapper(*args, **kwargs):
        key = (fn.__name__, args[:1])
        if key not in _CACHE:
            _CACHE[key] = fn(*args, **kwargs)
        return _CACHE[key]
    return wrapper
