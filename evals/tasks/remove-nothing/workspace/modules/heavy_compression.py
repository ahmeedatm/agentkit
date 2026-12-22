"""Maximum compression of exports, slow."""
import zlib

LEVEL = 9


def compress(data):
    return zlib.compress(data, LEVEL)
