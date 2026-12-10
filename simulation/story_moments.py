"""Dig story moments out of a replayed seed.

Usage: python story_moments.py --seed 17 --gens 0 6 8 10 27 35 60 71 100
Prints a plain-text report and writes replays/seed_XXX_moments.json
"""
import argparse, json, os
from collections import Counter, defaultdict
import numpy as np
import sim

JOB = ["fisher", "gardener", "forester"]


def who(a, types):
    return f"{JOB[types[a]]} #{a}"


def track_inventory(events, n, days):
    """Rebuild per-agent holdings from the event log (start empty each life)."""
    inv = np.zeros((n, 4), dtype=int)
    produced = None  # production is not logged; we only track shells exactly
    shells = np.zeros(n, dtype=int)
    peak = np.zeros(n, dtype=int)
    for (day, kind, a, b, x, y) in events:
        if kind == "find_shell":
            shells[a] += 1
        elif kind == "trade":
            if x == sim.SHELL: shells[a] -= 1; shells[b] += 1
            if y == sim.SHELL: shells[b] -= 1; shells[a] += 1
        peak = np.maximum(peak, shells)
    return shells, peak


def analyse_gen(r, g):
    ev = r["events"][g]
    types = r["types"]
    n = len(types)
    cons = (types + 1) % 3
    h = r["history"][g]
    out = dict(gen=g, meals=round(h["meals"], 1), survivors=h["survivors"], trades=h["trades"])

    kinds = Counter(e[1] for e in ev)
    out["counts"] = dict(kinds)

    # deaths
    deaths = [(e[0], e[2]) for e in ev if e[1] == "starve"]
    out["deaths"] = len(deaths)
    if deaths:
        out["first_death"] = dict(day=deaths[0][0], who=who(deaths[0][1], types))
        out["last_death_day"] = deaths[-1][0]

    # missed chances: met someone holding your food, no deal
    miss = Counter()
    for e in ev:
        if e[1] == "miss":
            miss[e[2]] += 1; miss[e[3]] += 1
    if miss:
        a, c = miss.most_common(1)[0]
        out["most_missed"] = dict(who=who(a, types), misses=c,
                                  starved=any(d[1] == a for d in deaths),
                                  meals=sum(1 for e in ev if e[1] == "eat" and e[2] == a))

    # rot
    rot = defaultdict(lambda: Counter())
    for e in ev:
        if e[1] == "rot":
            rot[e[2]][sim.GOODS[e[4]]] += e[3]
    fish_rot = Counter({a: c["fish"] for a, c in rot.items() if c["fish"]})
    out["fish_rotted"] = sum(fish_rot.values())
    if fish_rot:
        a, c = fish_rot.most_common(1)[0]
        out["most_rotten_fish"] = dict(who=who(a, types), fish_lost=c)

    # first ever trade this life
    trades = [e for e in ev if e[1] == "trade"]
    if trades:
        d, _, a, b, x, y = trades[0]
        out["first_trade"] = dict(day=d, a=who(a, types), gives=sim.GOODS[x], b=who(b, types), gets=sim.GOODS[y])

    # money moments per good: accept a good you can't eat, later spend it for food
    held = defaultdict(list)
    moments = defaultdict(list)
    spoiled_money = Counter()   # accepted as money, then rotted before spending
    for e in ev:
        day, kind, a, b, x, y = e
        if kind == "trade":
            for me, other, got, gave in ((a, b, y, x), (b, a, x, y)):
                if got != cons[me]:
                    held[me].append([day, got, other])
                else:
                    for item in held[me]:
                        if item[1] == gave:
                            moments[sim.GOODS[gave]].append(dict(
                                agent=who(me, types), took_day=item[0], took_from=who(item[2], types),
                                spent_day=day, paid=who(other, types), food=sim.GOODS[got]))
                            held[me].remove(item)
                            break
        elif kind == "rot":
            for _ in range(b):  # b = units lost
                for item in held[a]:
                    if item[1] == x:
                        spoiled_money[a] += 1
                        held[a].remove(item)
                        break
    out["money_moments"] = {k: dict(count=len(v), first=v[0]) for k, v in moments.items()}
    if spoiled_money:
        a, c = spoiled_money.most_common(1)[0]
        out["money_that_rotted"] = dict(total=sum(spoiled_money.values()), worst=who(a, types), units=c)

    # shells: divers, rich
    dives = Counter(e[2] for e in ev if e[1] in ("find_shell", "dive_fail"))
    finds = Counter(e[2] for e in ev if e[1] == "find_shell")
    meals = Counter(e[2] for e in ev if e[1] == "eat")
    shells_end, peak = track_inventory(ev, n, 100)
    if dives:
        a, c = dives.most_common(1)[0]
        out["top_diver"] = dict(who=who(a, types), dives=c, shells_found=finds[a], meals=meals[a],
                                starved=any(d[1] == a for d in deaths))
    if peak.max() > 0:
        a = int(np.argmax(peak))
        out["richest"] = dict(who=who(a, types), peak_shells=int(peak[a]), end_shells=int(shells_end[a]),
                              meals=meals[a], dives=dives[a])
        alive_end = [a for a in range(n) if not any(d[1] == a for d in deaths)]
        s = np.sort(shells_end[alive_end]) if alive_end else np.array([0])
        out["shells_held_end"] = int(s.sum())
        out["top10pct_share"] = round(float(s[-max(1, len(s) // 10):].sum() / max(1, s.sum())), 2)
        # most successful lazy diver: lives mostly from diving
        ratio = [(dives[a] / 100, meals[a], a) for a in range(n) if dives[a] >= 30]
        if ratio:
            best = max(ratio, key=lambda t: (t[1], t[0]))
            out["lazy_diver"] = dict(who=who(best[2], types), days_diving=dives[best[2]], meals=best[1])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--gens", type=int, nargs="+", required=True)
    ap.add_argument("--out", default="replays")
    a = ap.parse_args()
    r = sim.run_seed(a.seed, dict(generations=max(a.gens) + 1, log_gens=a.gens))
    res = [analyse_gen(r, g) for g in a.gens]
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"seed_{a.seed:03d}_moments.json")
    json.dump(res, open(path, "w"), indent=1)
    for x in res:
        print(json.dumps(x, indent=1))
    print("saved", path)


if __name__ == "__main__":
    main()
