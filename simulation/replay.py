"""Re-run one seed exactly and dump the full event log of chosen generations.

Usage:  python replay.py --seed 4 --gens 0 120 --total 300
Writes  replays/seed_004_gen_120.csv  (day, event, agent_a, agent_b, good_a_gives, good_b_gives)
and prints "first money moments": an agent accepts a good it can't eat, then
later spends that same good to get its food.
"""
import argparse, csv, os
import sim


def money_moments(events, types, good_names=sim.GOODS, limit=10):
    cons = (types + 1) % 3
    held = {}          # agent -> list of (day, good, from_agent) accepted indirectly
    out = []
    for (day, kind, a, b, x, y) in events:
        if kind != "trade":
            continue
        # a receives y, b receives x
        for me, other, got, gave in ((a, b, y, x), (b, a, x, y)):
            if got != cons[me]:
                held.setdefault(me, []).append((day, got, other))
            else:
                for (d0, g0, src) in held.get(me, []):
                    if g0 == gave:
                        out.append(dict(agent=me, accepted_day=d0, good=good_names[g0], from_agent=src,
                                        spent_day=day, paid_to=other, food=good_names[got]))
                        held[me].remove((d0, g0, src))
                        break
    out.sort(key=lambda m: (m["spent_day"], m["accepted_day"]))
    return out[:limit]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--gens", type=int, nargs="+", required=True)
    ap.add_argument("--total", type=int, default=300, help="same --gens value used in run_batch")
    ap.add_argument("--shell-find", type=float, default=None)
    ap.add_argument("--out", default="replays")
    a = ap.parse_args()
    extra = dict(generations=max(a.gens) + 1, log_gens=a.gens)
    if a.shell_find is not None:
        extra["shell_find_p"] = a.shell_find
    r = sim.run_seed(a.seed, extra)
    os.makedirs(a.out, exist_ok=True)
    names = ["fisher", "gardener", "forester"]
    for g in a.gens:
        ev = r["events"][g]
        path = os.path.join(a.out, f"seed_{a.seed:03d}_gen_{g:03d}.csv")
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["day", "event", "agent_a", "agent_b", "a_gives", "b_gives"])
            for (day, kind, x, y, ga, gb) in ev:
                w.writerow([day, kind, x, y,
                            sim.GOODS[ga] if ga >= 0 else "", sim.GOODS[gb] if gb >= 0 else ""])
        h = r["history"][g]
        print(f"\nseed {a.seed} gen {g}: {len(ev)} events -> {path}")
        print(f"  meals {h['meals']:.1f}  survivors {h['survivors']}  trades {h['trades']}  "
              f"shell share {h['moneyness_shell']:.2f}  grain share {h['moneyness_grain']:.2f}")
        for m in money_moments(ev, r["types"]):
            print(f"  day {m['accepted_day']:3d}: {names[r['types'][m['agent']]]} #{m['agent']} takes "
                  f"{m['good']} from #{m['from_agent']} -> day {m['spent_day']}: pays it to "
                  f"#{m['paid_to']} for {m['food']}")


if __name__ == "__main__":
    main()
