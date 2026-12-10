"""Phase 2 batch: python run_batch2.py --seeds 100
Each seed: phase 1 (300 generations) then phase 2 (prices 100 -> +theft/guards 100 -> +revolt 150).
Output: results2/seed_XXX.csv, results2/summary2.json, results2/*.png
"""
import argparse, csv, json, os, time
import multiprocessing as mp
import numpy as np
import phase2


def stage_mean(H, st, key, last=30):
    rows = [h[key] for h in H if h["stage"] == st][-last:]
    return float(np.mean(rows)) if rows else 0.0


def worker(args):
    seed, = args
    t = time.time()
    r = phase2.run_seed2(seed)
    H = r["history"]
    rev = [h for h in H if h["revolts"] > 0]
    out = dict(
        seed=seed,
        history=H,
        seconds=round(time.time() - t, 1),
        stages={str(st): {k: stage_mean(H, st, k) for k in
                          ("meals", "survivors", "gini", "top10_share", "richest", "shell_share",
                           "mean_price", "mobility_corr", "theft_try", "theft_ok", "guard_days",
                           "revolts", "revolt_ok", "g_steal", "g_theta", "g_guards", "g_share", "g_save",
                           "wealth_fisher", "wealth_gardener", "wealth_forester")}
                for st in (0, 1, 2)},
        first_revolt_gen=rev[0]["gen"] if rev else None,
        revolt_lives=len(rev),
        revolts_total=int(sum(h["revolts"] for h in H)),
        revolts_won=int(sum(h["revolt_ok"] for h in H)),
        peak_gini=max(h["gini"] for h in H),
        peak_richest=max(h["richest"] for h in H),
        shell_money_kept=stage_mean(H, 2, "shell_share") >= 0.5,
    )
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=100)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=0, help="0 = auto (capped at 60 for Windows)")
    ap.add_argument("--out", default="results2")
    a = ap.parse_args()
    seeds = list(range(a.first_seed, a.first_seed + a.seeds))
    workers = a.workers or max(1, min(60, (os.cpu_count() or 2) - 2, len(seeds)))
    workers = min(workers, 60)
    os.makedirs(a.out, exist_ok=True)
    print(f"{len(seeds)} seeds, phase 1 + phase 2, on {workers} workers")
    res = []
    t0 = time.time()
    with mp.Pool(workers) as pool:
        for r in pool.imap_unordered(worker, [(s,) for s in seeds]):
            res.append(r)
            s2 = r["stages"]["2"]
            print(f"[{len(res):3d}/{len(seeds)}] seed {r['seed']:3d}  gini {r['stages']['0']['gini']:.2f}->"
                  f"{s2['gini']:.2f}  revolts {r['revolts_won']}/{r['revolts_total']} in {r['revolt_lives']} lives  "
                  f"shell money {'kept' if r['shell_money_kept'] else 'LOST'}  ({r['seconds']}s)", flush=True)
            with open(os.path.join(a.out, f"seed_{r['seed']:03d}.csv"), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(r["history"][0].keys()))
                w.writeheader(); w.writerows(r["history"])
    res.sort(key=lambda r: r["seed"])
    n = len(res)
    agg = dict(
        seeds=n,
        shell_money_kept=sum(r["shell_money_kept"] for r in res),
        seeds_with_revolt=sum(1 for r in res if r["revolts_total"] > 0),
        revolts_total=sum(r["revolts_total"] for r in res),
        revolts_won=sum(r["revolts_won"] for r in res),
        by_stage={st: {k: float(np.mean([r["stages"][st][k] for r in res])) for k in res[0]["stages"][st]}
                  for st in ("0", "1", "2")},
    )
    summary = dict(config=dict(phase2.P2_CFG), aggregate=agg,
                   seeds=[{k: v for k, v in r.items() if k != "history"} for r in res],
                   minutes=round((time.time() - t0) / 60, 1))
    with open(os.path.join(a.out, "summary2.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print("\n", json.dumps(agg, indent=1))
    try:
        import plot2
        plot2.make_all(a.out)
    except Exception as e:
        print("plotting skipped:", e)


if __name__ == "__main__":
    mp.freeze_support()
    main()
