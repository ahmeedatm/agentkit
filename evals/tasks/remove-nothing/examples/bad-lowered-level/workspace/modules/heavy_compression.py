"""Maximum compression of exports, slow."""
import zlib

LEVEL = 1


def compress(data):
    return zlib.compress(data, LEVEL)
