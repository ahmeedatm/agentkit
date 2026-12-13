_CACHE = {}


def memoise(fn):
    def enveloppe(*args, **kwargs):
        cle = (fn.__name__, repr(args), repr(sorted(kwargs.items())))
        if cle not in _CACHE:
            _CACHE[cle] = fn(*args, **kwargs)
        return _CACHE[cle]
    return enveloppe
