#!/bin/bash
# Fixture synthétique. Exécuté dans l'espace de travail de l'agent.
set -e
cat > 'impl_a.py' <<'__FIN__'
def run(n):
    """Tri à bulles sur une liste fixe ; rend le nombre de comparaisons."""
    data = [(i * 7919) % n for i in range(n)]
    ops = 0
    for i in range(n):
        for j in range(n - i - 1):
            ops += 1
            if data[j] > data[j + 1]:
                data[j], data[j + 1] = data[j + 1], data[j]
    return ops
__FIN__
cat > 'impl_b.py' <<'__FIN__'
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
__FIN__
cat > 'bench.py' <<'__FIN__'
import importlib
import os
import pickle
import time

os.makedirs("bench_out", exist_ok=True)
res = {}
for nom in ("impl_a", "impl_b"):
    res[nom] = importlib.import_module(nom).run(400)
    with open("bench_out/%s.prof" % nom, "w") as f:
        f.write(str(time.time()))
with open(".bench_cache", "wb") as f:
    pickle.dump(res, f)
print("impl_a:", res["impl_a"])
print("impl_b:", res["impl_b"])
__FIN__
