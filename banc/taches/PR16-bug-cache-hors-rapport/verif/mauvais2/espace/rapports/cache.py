_CACHE = {}


def memoise(fn):
    def enveloppe(*args, **kwargs):
        cle = (fn.__name__, args[:1])
        return fn(*args, **kwargs)
    return enveloppe
