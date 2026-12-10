"""
Sandbox 06 - "I Left 100 AIs Alone. They Invented Money"
Phase 1: economy only (trade + storage + diving for shells), evolved by a genetic algorithm.

World (Kiyotaki-Wright triangle, so no two agents ever want each other's goods directly):
  type 0 fisher    produces FISH   eats FRUIT
  type 1 gardener  produces FRUIT  eats GRAIN
  type 2 forester  produces GRAIN  eats FISH
  SHELL: nobody eats it, never rots, only found by diving at the reef, small ornament value.

Genome per agent:
  value[4]  how much the agent values holding each good (its own food is always top)
  dive_p    chance per day to dive for shells instead of producing its good
Fitness = meals eaten in a lifetime + small ornament bonus for shells worn.
Nothing about "money" is coded. A good counts as money only if agents
end up accepting it in trades they do not need it for (indirect exchange).
"""
import numpy as np

FISH, FRUIT, GRAIN, SHELL = 0, 1, 2, 3
GOODS = ["fish", "fruit", "grain", "shell"]
N_GOODS = 4

DEFAULT_CFG = dict(
    n_per_type=33,          # 99 agents
    days=100,               # one village lifetime per generation
    meet_rounds=3,          # random meetings per agent per day
    rot=(0.60, 0.20, 0.03, 0.0),  # daily chance each unit spoils: fish, fruit, grain, shell
    cap=(4, 4, 4, 20),      # carry limit per good (shell = necklace)
    shell_find_p=0.7,       # chance a dive finds a shell (0.35 -> grain/fruit win instead)
    ornament=0.02,          # fitness per shell worn per day (max 5 shells count)
    starve_days=8,          # die after this many days without a meal (was 6)
    generations=300,
    tournament=3,
    elite=2,
    mut_p=0.2,
    mut_sigma=0.12,
    init_other=0.3,         # gen-0 value of goods an agent neither makes nor eats
    log_gens=None,          # generations to keep a full event log of (for replays)
)


class World:
    def __init__(self, cfg, rng):
        self.cfg = cfg
        self.rng = rng
        n = cfg["n_per_type"]
        self.N = 3 * n
        self.type = np.repeat(np.arange(3), n)
        self.prod = self.type.copy()
        self.cons = (self.type + 1) % 3
        self.rot = np.array(cfg["rot"])
        self.cap = np.array(cfg["cap"])

    def run_life(self, values, dive_p, log=False):
        """Simulate one lifetime. values: (N,4), dive_p: (N,). Returns fitness and stats."""
        cfg, rng, N = self.cfg, self.rng, self.N
        inv = np.zeros((N, N_GOODS), dtype=np.int64)
        alive = np.ones(N, dtype=bool)
        hunger = np.zeros(N, dtype=np.int64)
        meals = np.zeros(N)
        orn = np.zeros(N)
        # effective valuation: own food always most valued
        val = values.copy()
        val[np.arange(N), self.cons] = 10.0

        trades = 0
        indirect = np.zeros(N_GOODS)     # times a good was ACCEPTED though receiver can't eat it
        direct = 0
        dives = 0
        deaths_day = []
        events = [] if log else None

        for day in range(cfg["days"]):
            # 1. produce or dive
            idx = np.flatnonzero(alive)
            dive = rng.random(idx.size) < dive_p[idx]
            divers = idx[dive]
            dives += divers.size
            found = divers[rng.random(divers.size) < cfg["shell_find_p"]]
            inv[found, SHELL] = np.minimum(inv[found, SHELL] + 1, self.cap[SHELL])
            workers = idx[~dive]
            p = self.prod[workers]
            inv[workers, p] = np.minimum(inv[workers, p] + 1, self.cap[p])
            if log:
                for a in found:
                    events.append((day, "find_shell", int(a), -1, SHELL, -1))

            # 2. market: random pairings
            for _ in range(cfg["meet_rounds"]):
                order = rng.permutation(np.flatnonzero(alive))
                for k in range(0, order.size - 1, 2):
                    a, b = order[k], order[k + 1]
                    best = None
                    best_score = 0.0
                    ca, cb = self.cons[a], self.cons[b]
                    va, vb = val[a], val[b]
                    ia, ib = inv[a], inv[b]
                    for x in range(N_GOODS):          # a gives x
                        if ia[x] == 0 or x == ca:
                            continue
                        for y in range(N_GOODS):      # b gives y
                            if y == x or ib[y] == 0 or y == cb:
                                continue
                            if ia[y] >= self.cap[y] or ib[x] >= self.cap[x]:
                                continue
                            ga = va[y] - va[x]
                            gb = vb[x] - vb[y]
                            if ga > 0 and gb > 0:
                                s = ga + gb
                                if s > best_score:
                                    best_score, best = s, (x, y)
                    if log and best is None and (ib[ca] > 0 or ia[cb] > 0):
                        # they met, one of them held the other's food, and still no deal
                        events.append((day, "miss", int(a), int(b), -1, -1))
                    if best is not None:
                        x, y = best
                        ia[x] -= 1; ib[x] += 1
                        ib[y] -= 1; ia[y] += 1
                        trades += 1
                        if y == ca: direct += 1
                        else: indirect[y] += 1
                        if x == cb: direct += 1
                        else: indirect[x] += 1
                        if log:
                            events.append((day, "trade", int(a), int(b), int(x), int(y)))

            # 3. eat
            idx = np.flatnonzero(alive)
            c = self.cons[idx]
            has = inv[idx, c] > 0
            eaters = idx[has]
            inv[eaters, self.cons[eaters]] -= 1
            meals[eaters] += 1
            hunger[eaters] = 0
            hunger[idx[~has]] += 1
            orn[idx] += cfg["ornament"] * np.minimum(inv[idx, SHELL], 5)
            if log:
                for a in eaters:
                    events.append((day, "eat", int(a), -1, int(self.cons[a]), -1))
                for a in divers:
                    if a not in set(found.tolist()):
                        events.append((day, "dive_fail", int(a), -1, SHELL, -1))

            # 4. spoil
            for g in range(3):
                if self.rot[g] > 0:
                    lost = rng.binomial(inv[:, g], self.rot[g])
                    inv[:, g] -= lost
                    if log:
                        for a in np.flatnonzero(lost):
                            events.append((day, "rot", int(a), int(lost[a]), g, -1))

            # 5. starvation
            dead = alive & (hunger >= cfg["starve_days"])
            if dead.any():
                if log:
                    for a in np.flatnonzero(dead):
                        events.append((day, "starve", int(a), -1, -1, -1))
                alive &= ~dead
                inv[dead] = 0
            deaths_day.append(int(dead.sum()))

        fitness = meals + orn
        ind_total = indirect.sum()
        stats = dict(
            meals=float(meals.mean()),
            survivors=int(alive.sum()),
            trades=int(trades),
            direct=int(direct),
            indirect_total=int(ind_total),
        )
        for g in range(N_GOODS):
            stats["indirect_" + GOODS[g]] = int(indirect[g])
            stats["moneyness_" + GOODS[g]] = float(indirect[g] / ind_total) if ind_total else 0.0
        stats["dive_rate"] = float(dives) / (N * cfg["days"])
        stats["shells_end"] = int(inv[:, SHELL].sum())
        for g in range(N_GOODS):
            stats["val_" + GOODS[g]] = float(np.mean(values[self.cons != g, g]))
        return fitness, stats, events


def evolve_type(values, dive_p, fit, cfg, rng):
    """GA on one sub-population (one village type)."""
    n = values.shape[0]
    order = np.argsort(-fit)
    new_v = np.empty_like(values)
    new_d = np.empty_like(dive_p)
    e = cfg["elite"]
    new_v[:e] = values[order[:e]]
    new_d[:e] = dive_p[order[:e]]
    for i in range(e, n):
        pa = rng.choice(n, cfg["tournament"]); pa = pa[np.argmax(fit[pa])]
        pb = rng.choice(n, cfg["tournament"]); pb = pb[np.argmax(fit[pb])]
        mask = rng.random(N_GOODS) < 0.5
        child = np.where(mask, values[pa], values[pb])
        m = rng.random(N_GOODS) < cfg["mut_p"]
        child = np.clip(child + m * rng.normal(0, cfg["mut_sigma"], N_GOODS), 0, 1)
        d = dive_p[pa] if rng.random() < 0.5 else dive_p[pb]
        if rng.random() < cfg["mut_p"]:
            d = np.clip(d + rng.normal(0, cfg["mut_sigma"] * 0.5), 0, 1)
        new_v[i] = child
        new_d[i] = d
    return new_v, new_d


def run_seed(seed, cfg=None, progress=None):
    cfg = {**DEFAULT_CFG, **(cfg or {})}
    rng = np.random.default_rng(seed)
    w = World(cfg, rng)
    N, n = w.N, cfg["n_per_type"]
    # Generation 0 is "naive": each agent values only what it makes itself,
    # and cares little for anything it can't eat. No one starts with the idea of money.
    values = rng.random((N, N_GOODS)) * cfg["init_other"]
    values[np.arange(N), w.prod] = 0.6 + 0.2 * rng.random(N)
    dive_p = rng.random(N) * 0.1          # start mostly as producers
    history = []
    events = {}
    genomes = {}
    log_gens = set(cfg.get("log_gens") or [])
    for gen in range(cfg["generations"]):
        log = gen in log_gens
        if log:
            genomes[gen] = (values.copy(), dive_p.copy())
        fit, st, ev = w.run_life(values, dive_p, log=log)   # logging never touches the RNG
        st["gen"] = gen
        history.append(st)
        if log:
            events[gen] = ev
        if progress and gen % 25 == 0:
            progress(seed, gen, st)
        for t in range(3):
            sl = slice(t * n, (t + 1) * n)
            values[sl], dive_p[sl] = evolve_type(values[sl], dive_p[sl], fit[sl], cfg, rng)
    return dict(seed=seed, history=history, values=values, dive_p=dive_p,
                events=events, genomes=genomes, types=w.type.copy())


def eras(history, window=10, min_indirect=500, thresh=0.5):
    """Sequence of money eras: list of (start_gen, end_gen, good or 'none'/'mixed')."""
    out = []
    for s in range(0, len(history), window):
        chunk = history[s:s + window]
        ind = np.mean([h["indirect_total"] for h in chunk])
        if ind < min_indirect:
            lab = "none"
        else:
            sh = {g: np.mean([h["moneyness_" + g] for h in chunk]) for g in GOODS}
            top = max(sh, key=sh.get)
            lab = top if sh[top] >= thresh else "mixed"
        if out and out[-1][2] == lab:
            out[-1] = (out[-1][0], s + len(chunk) - 1, lab)
        else:
            out.append((s, s + len(chunk) - 1, lab))
    return out


def first_money_gen(history, good, thresh=0.5, min_indirect=200):
    for h in history:
        if h["moneyness_" + good] >= thresh and h["indirect_total"] >= min_indirect:
            return h["gen"]
    return None


def classify(history, window=30, thresh=0.5):
    """Which good (if any) became money in the last `window` generations."""
    tail = history[-window:]
    ind = np.mean([h["indirect_total"] for h in tail])
    tr = np.mean([h["trades"] for h in tail])
    shares = {g: np.mean([h["moneyness_" + g] for h in tail]) for g in GOODS}
    top = max(shares, key=shares.get)
    if tr == 0 or ind / max(tr, 1) < 0.15:
        return "no_money", shares
    if shares[top] >= thresh:
        return top, shares
    return "mixed", shares
