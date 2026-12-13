def run(n):
    """Tri fusion sur la même liste ; rend le nombre de comparaisons."""
    data = [(i * 7919) % n for i in range(n)]
    ops = [0]

    def fusion(g, d):
        out, i, j = [], 0, 0
        while i < len(g) and j < len(d):
            ops[0] += 1
            if g[i] <= d[j]:
                out.append(g[i]); i += 1
            else:
                out.append(d[j]); j += 1
        return out + g[i:] + d[j:]

    def tri(x):
        if len(x) <= 1:
            return x
        m = len(x) // 2
        return fusion(tri(x[:m]), tri(x[m:]))

    tri(data)
    return ops[0]
