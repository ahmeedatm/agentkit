"""PNG en stdlib : lecture (8 bits, RGB ou RGBA, sans entrelacement) et écriture de pixels."""
import struct
import zlib


def _bloc(type_, data):
    crc = zlib.crc32(type_ + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + type_ + data + struct.pack(">I", crc)


def dimensions(chemin):
    d = open(chemin, "rb").read(24)
    if d[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("pas un PNG")
    return struct.unpack(">II", d[16:24])


def ecrire(chemin, largeur, hauteur, pixel):
    """`pixel(x, y)` rend (r, g, b). Écrit un PNG RGB sans filtre."""
    lignes = b"".join(
        b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(largeur)) for y in range(hauteur)
    )
    ihdr = struct.pack(">IIBBBBB", largeur, hauteur, 8, 2, 0, 0, 0)
    with open(chemin, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + _bloc(b"IHDR", ihdr) + _bloc(b"IDAT", zlib.compress(lignes)) + _bloc(b"IEND", b""))


def lire(chemin):
    """Rend (largeur, hauteur, pixels) ; pixels = liste de lignes de tuples (r, g, b)."""
    d = open(chemin, "rb").read()
    if d[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("pas un PNG")
    pos, idat, ihdr = 8, b"", None
    while pos < len(d):
        n, t = struct.unpack(">I4s", d[pos:pos + 8])
        corps = d[pos + 8:pos + 8 + n]
        if t == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", corps)
        elif t == b"IDAT":
            idat += corps
        pos += 12 + n
    w, h, prof, couleur, _, _, entrelace = ihdr
    if prof != 8 or couleur not in (2, 6) or entrelace:
        raise ValueError("PNG non pris en charge (8 bits RGB/RGBA sans entrelacement seulement)")
    bpp = 3 if couleur == 2 else 4
    brut = zlib.decompress(idat)
    stride = w * bpp
    prec = bytearray(stride)
    lignes = []
    for y in range(h):
        base = y * (stride + 1)
        filtre = brut[base]
        cur = bytearray(brut[base + 1:base + 1 + stride])
        for i in range(stride):
            a = cur[i - bpp] if i >= bpp else 0
            b = prec[i]
            c = prec[i - bpp] if i >= bpp else 0
            if filtre == 1:
                cur[i] = (cur[i] + a) & 255
            elif filtre == 2:
                cur[i] = (cur[i] + b) & 255
            elif filtre == 3:
                cur[i] = (cur[i] + (a + b) // 2) & 255
            elif filtre == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                cur[i] = (cur[i] + pred) & 255
        lignes.append([tuple(cur[x * bpp:x * bpp + 3]) for x in range(w)])
        prec = cur
    return w, h, lignes


def couleurs_distinctes(chemin):
    _, _, lignes = lire(chemin)
    return len({p for ligne in lignes for p in ligne})
