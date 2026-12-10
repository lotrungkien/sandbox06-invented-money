"""Run many seeds in parallel and summarise which good became money.

Usage:  python run_batch.py --seeds 50 --gens 300
Output: results/seed_XXX.csv (per-generation stats), results/summary.json, results/*.png
"""
import argparse, json, os, csv, time
import multiprocessing as mp
import numpy as np
import sim


def worker(args):
    seed, gens, extra = args
    t = time.time()
    r = sim.run_seed(seed, dict(extra, generations=gens))
    H = r["history"]
    cls, shares = sim.classify(H)
    return dict(
        seed=seed,
        history=H,
        outcome=cls,
        shares={k: float(v) for k, v in shares.items()},
        eras=[list(e) for e in sim.eras(H)],
        first_money={g: sim.first_money_gen(H, g) for g in sim.GOODS},
        meals_last30=float(np.mean([h["meals"] for h in H[-30:]])),
        survivors_last30=float(np.mean([h["survivors"] for h in H[-30:]])),
        seconds=round(time.time() - t, 1),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=50)
    ap.add_argument("--first-seed", type=int, default=1)
    ap.add_argument("--gens", type=int, default=300)
    ap.add_argument("--workers", type=int, default=0, help="0 = auto (capped at 60 for Windows)")
    ap.add_argument("--shell-find", type=float, default=None, help="override shell_find_p")
    ap.add_argument("--out", default="results")
    a = ap.parse_args()

    extra = {}
    if a.shell_find is not None:
        extra["shell_find_p"] = a.shell_find
    seeds = list(range(a.first_seed, a.first_seed + a.seeds))
    # Windows multiprocessing cannot wait on more than ~61 handles: never exceed 60 workers.
    workers = a.workers or max(1, min(60, (os.cpu_count() or 2) - 2, len(seeds)))
    workers = min(workers, 60)
    os.makedirs(a.out, exist_ok=True)
    print(f"{len(seeds)} seeds x {a.gens} generations on {workers} workers")

    results = []
    t0 = time.time()
    with mp.Pool(workers) as pool:
        for r in pool.imap_unordered(worker, [(s, a.gens, extra) for s in seeds]):
            results.append(r)
            eras_txt = " -> ".join(f"{e[2]}({e[0]})" for e in r["eras"])
            print(f"[{len(results):3d}/{len(seeds)}] seed {r['seed']:3d}: {r['outcome']:8s} "
                  f"meals {r['meals_last30']:5.1f}  eras: {eras_txt}  ({r['seconds']}s)", flush=True)
            with open(os.path.join(a.out, f"seed_{r['seed']:03d}.csv"), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(r["history"][0].keys()))
                w.writeheader(); w.writerows(r["history"])

    results.sort(key=lambda r: r["seed"])
    counts = {}
    for r in results:
        counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
    summary = dict(
        config={**sim.DEFAULT_CFG, **extra, "generations": a.gens},
        outcome_counts=counts,
        grain_then_shell=sum(1 for r in results
                             if [e[2] for e in r["eras"]].count("grain") and r["outcome"] == "shell"
                             and [e[2] for e in r["eras"]].index("grain") <
                                 len(r["eras"]) - 1 - [e[2] for e in r["eras"]][::-1].index("shell")),
        seeds=[{k: v for k, v in r.items() if k != "history"} for r in results],
        minutes=round((time.time() - t0) / 60, 1),
    )
    with open(os.path.join(a.out, "summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print("\nOutcomes after", a.gens, "generations:", counts)
    print("Seeds where grain was money first and shells took over:", summary["grain_then_shell"])

    try:
        import plot
        plot.make_all(a.out)
    except Exception as e:  # plotting is optional
        print("plotting skipped:", e)


if __name__ == "__main__":
    mp.freeze_support()
    main()
