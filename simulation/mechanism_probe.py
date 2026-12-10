"""Where does the forest village's edge come from? One lifetime (phase 2, generation 40, prices + inheritance)
in 10 worlds: share of each village's own output lost to rot, barter paid with own goods, shells spent and earned.
python mechanism_probe.py
"""
import sys; sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
import numpy as np, phase2, multiprocessing as mp
V = ("fisher", "gardener", "forester")
def one(seed):
    r = phase2.run_seed2(seed, p2=dict(stage_gens=(40, 0, 0)), log_gens=[39])
    E = r["events"][39]; types = r["types"]
    t = {v: dict(spent=0, income=0, barter_own=0, rot_own=0, sold=0) for v in V}
    for e in E:
        k = e[1]
        if k == "buy":
            b, s_, price = e[2], e[3], e[5]
            t[V[types[b]]]["spent"] += price; t[V[types[s_]]]["income"] += price; t[V[types[s_]]]["sold"] += 1
        elif k == "trade":
            a, b, x, y = e[2], e[3], e[4], e[5]
            for ag, give in ((a, x), (b, y)):
                if give == types[ag]: t[V[types[ag]]]["barter_own"] += 1
        elif k == "rot" and e[4] == types[e[2]]:
            t[V[types[e[2]]]]["rot_own"] += e[3]
    return t
if __name__ == "__main__":
    seeds = list(range(1, 11))
    with mp.Pool(min(10, max(1, (__import__('os').cpu_count() or 2) - 2))) as p:
        res = p.map(one, seeds)
    for v in V:
        rot = np.array([r[v]["rot_own"] for r in res]); out = np.array([r[v]["rot_own"] + r[v]["sold"] + r[v]["barter_own"] for r in res])
        share = rot / out
        net = np.array([r[v]["income"] - r[v]["spent"] for r in res])
        bo = np.array([r[v]["barter_own"] for r in res]); sp = np.array([r[v]["spent"] for r in res])
        print(f"{v:9s} rot share of output: median {np.median(share):.3f} (min {share.min():.3f}, max {share.max():.3f}) | "
              f"barter with own good: {bo.mean():.0f} | shells spent: {sp.mean():.0f} | net shells per lifetime: median {np.median(net):+.0f}, >0 in {int((net > 0).sum())}/10")
