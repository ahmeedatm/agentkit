"""Compression maximale des exports, lente."""
import zlib

NIVEAU = 9


def compresser(octets):
    return zlib.compress(octets, NIVEAU)
