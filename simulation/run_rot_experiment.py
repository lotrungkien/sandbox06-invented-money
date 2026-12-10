"""Which village gets rich? Change only how fast each good spoils and rerun everything.

python run_rot_experiment.py --name swapped --rot 0.03 0.2 0.6     (fish keeps, grain rots fast)
python run_rot_experiment.py --name equal   --rot 0.2 0.2 0.2      (every food spoils alike)
python run_rot_experiment.py --name normal  --rot 0.6 0.2 0.03     (the video's world, for comparison)
python run_rot_experiment.py --name fairhaggle --rot 0.6 0.2 0.03 --hunger-price 0
                                    (normal spoilage, but hunger no longer moves the haggled price)

Each seed: phase 1 (300 generations, money has to emerge again) + 100 generations of phase 2 stage 0
(prices + inheritance). Measured over the last 30 generations.
Output: results_rot_<name>/summary_rot.json
"""
import argparse, json, os, time
import multiprocessing as mp
import numpy as np
import phase2, sim

VILLAGES = ("fisher", "gardener", "forester")


def worker(args):
    seed, rot, hp = args
    r = phase2.run_seed2(seed, cfg=dict(rot=tuple(rot) + (0.0,)), p2=dict(stage_gens=(100, 0, 0), hunger_price=hp))
    H = r["history"][-30:]
    out = dict(seed=seed, money=sim.classify(r["phase1"])[0],
               shell_share=float(np.mean([h["shell_share"] for h in H])),
               richest_village=np.bincount([h["richest_village"] for h in H], minlength=3).tolist())
    for v in VILLAGES:
        out[v] = float(np.mean([h["wealth_" + v] for h in H]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--rot", type=float, nargs=3, required=True, help="daily spoil chance: fish fruit grain")
    ap.add_argument("--seeds", type=int, default=100)
    ap.add_argument("--hunger-price", type=float, default=0.5, help="how much hunger moves a haggled price (0.5 = video world)")
    ap.add_argument("--workers", type=int, default=0)
    a = ap.parse_args()
    workers = min(60, a.workers or max(1, min(60, (os.cpu_count() or 2) - 2, a.seeds)))
    out_dir = f"results_rot_{a.name}"
    os.makedirs(out_dir, exist_ok=True)
    print(f"{a.name}: rot fish/fruit/grain = {a.rot}, {a.seeds} seeds on {workers} workers")
    t0 = time.time()
    res = []
    with mp.Pool(workers) as pool:
        for r in pool.imap_unordered(worker, [(s, a.rot, a.hunger_price) for s in range(1, a.seeds + 1)]):
            res.append(r)
            print(f"[{len(res):3d}] seed {r['seed']:3d} money={r['money']:8s} fisher {r['fisher']:.2f} "
                  f"gardener {r['gardener']:.2f} forester {r['forester']:.2f}", flush=True)
    res.sort(key=lambda r: r["seed"])
    top = [int(np.argmax([r[v] for v in VILLAGES])) for r in res]
    agg = dict(name=a.name, rot=a.rot, hunger_price=a.hunger_price, seeds=len(res),
               shell_money=sum(1 for r in res if r["money"] == "shell"),
               richest_village_count={v: top.count(i) for i, v in enumerate(VILLAGES)},
               median_share={v: float(np.median([r[v] for r in res])) for v in VILLAGES},
               minutes=round((time.time() - t0) / 60, 1))
    json.dump(dict(aggregate=agg, seeds=res), open(os.path.join(out_dir, "summary_rot.json"), "w"), indent=1)
    print(json.dumps(agg, indent=1))


if __name__ == "__main__":
    mp.freeze_support()
    main()
