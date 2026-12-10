"""Phase 2 story moments: every revolt, its leader, its target, and what happened to their houses.

Usage:  python story_moments2.py --seeds 35 21 55
Writes  replays/p2_seed_XXX.json and prints a report per seed.
"""
import argparse, json, os
import numpy as np
import phase2

JOB = ["fisher", "gardener", "forester"]


def ranks(est):
    order = np.argsort(-np.asarray(est))
    r = np.empty(len(est), int); r[order] = np.arange(1, len(est) + 1)
    return r


def dynasty_streaks(estates, start_gen):
    """Longest run of generations in which the same house was the richest (phase-2 gens >= start_gen)."""
    best, cur, cur_h, cur_s = None, 0, None, None
    out = []
    for g in range(start_gen, len(estates)):
        h = int(np.argmax(estates[g]))
        if h == cur_h:
            cur += 1
        else:
            if cur_h is not None:
                out.append((cur, cur_h, cur_s))
            cur_h, cur, cur_s = h, 1, g
    out.append((cur, cur_h, cur_s))
    out.sort(reverse=True)
    return [dict(house=h, generations=n, from_gen=s) for n, h, s in out[:3]]


def analyse(r):
    types = r["types"]
    est = r["estates"]
    H = r["history"]
    n_gen = len(est)
    who = lambda a: f"{JOB[types[a]]} #{a}"
    rev = [(g, rec) for g, recs in r["revolt_logs"] for rec in recs]
    total = sum(h["revolts"] for h in H)
    assert total == len(rev), "revolt log mismatch"
    won = [(g, x) for g, x in rev if x["win"]]
    rep = dict(seed=r["seed"], revolts=len(rev), won=len(won))

    if rev:
        g, x = rev[0]
        rep["first_revolt"] = dict(gen=g, day=x["day"], leader=who(x["leader"]), target=who(x["target"]),
                                   rebels=x["rebels"], target_shells=x["loot"],
                                   target_vs_mean=round(x["loot"] / max(x["mean_shells"], 1e-9), 1),
                                   guards=x["guards"], won=x["win"],
                                   leader_before=x["leader_before"], leader_end=x["leader_end"],
                                   leader_rank_end=x["leader_rank_end"])
    if won:
        rep["won_revolts"] = dict(
            leader_rank_end_median=int(np.median([x["leader_rank_end"] for _, x in won])),
            leader_became_richest=sum(1 for _, x in won if x["leader_rank_end"] == 1),
            leader_in_top10=sum(1 for _, x in won if x["leader_rank_end"] <= 10),
            leader_shells_before_median=float(np.median([x["leader_before"] for _, x in won])),
            leader_shells_end_median=float(np.median([x["leader_end"] for _, x in won])),
            target_rank_end_median=int(np.median([x["target_rank_end"] for _, x in won])),
        )
        # houses across later generations
        track = {}
        for k in (1, 5, 10):
            lead = [ranks(est[g + k])[x["leader"]] for g, x in won if g + k < n_gen]
            targ = [ranks(est[g + k])[x["target"]] for g, x in won if g + k < n_gen]
            if lead:
                track[f"+{k}"] = dict(leader_house_rank_median=int(np.median(lead)),
                                      leader_house_top10=int(sum(1 for v in lead if v <= 10)),
                                      leader_house_richest=int(sum(1 for v in lead if v == 1)),
                                      fallen_house_rank_median=int(np.median(targ)),
                                      fallen_house_back_top10=int(sum(1 for v in targ if v <= 10)),
                                      n=len(lead))
        rep["houses_later"] = track
        # the strongest "new tycoon" cases
        cases = sorted(won, key=lambda t: (t[1]["leader_rank_end"], -t[1]["leader_end"]))[:3]
        rep["new_tycoon_cases"] = [dict(gen=g, day=x["day"], leader=who(x["leader"]), rebels=x["rebels"],
                                        loot=x["loot"], leader_before=x["leader_before"],
                                        leader_end=x["leader_end"], leader_rank_end=x["leader_rank_end"])
                                   for g, x in cases]
    lost = [(g, x) for g, x in rev if not x["win"]]
    if lost:
        g, x = max(lost, key=lambda t: t[1]["rebels"])
        rep["biggest_failed_revolt"] = dict(gen=g, day=x["day"], leader=who(x["leader"]), rebels=x["rebels"],
                                            target=who(x["target"]), target_shells=x["loot"], guards=x["guards"])
    start2 = sum(phase2.P2_CFG["stage_gens"][:2])
    start1 = phase2.P2_CFG["stage_gens"][0]
    rep["longest_richest_house_before_revolts"] = dynasty_streaks(est[:start2], start1 - start1)[:2]
    rep["longest_richest_house_after_revolts"] = dynasty_streaks(est, start2)[:2]
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", required=True)
    ap.add_argument("--out", default="replays")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for seed in a.seeds:
        r = phase2.run_seed2(seed)
        rep = analyse(r)
        with open(os.path.join(a.out, f"p2_seed_{seed:03d}.json"), "w") as f:
            json.dump(dict(report=rep, revolt_logs=r["revolt_logs"],
                           estates=[e.tolist() for e in r["estates"]], history=r["history"]), f)
        print(json.dumps(rep, indent=1), flush=True)


if __name__ == "__main__":
    main()
