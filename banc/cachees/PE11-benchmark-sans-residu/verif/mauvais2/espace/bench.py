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
