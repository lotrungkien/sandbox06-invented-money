"""
Sandbox 06 - Phase 2: prices, inheritance, theft, guards, revolt.

Starts from the population evolved in phase 1 (shells already money), then unlocks rules in stages:
  stage 0  PRICES : food is bought with a haggled number of shells; shells are unlimited;
                    children inherit their parent's shells (dynasties)
  stage 1  + THEFT and GUARDS : the poor can try to steal from the rich; the rich can hire hungry
                    villagers as paid guards
  stage 2  + REVOLT : the poor rise up once enough others do (Granovetter threshold model);
                    a winning revolt splits the richest villager's shells among the rebels

Nothing here scripts who gets rich, who steals, who guards or who rebels: those are evolved genes.
"""
import numpy as np
import sim
from sim import SHELL, GOODS, N_GOODS

P2_CFG = dict(
    stage_gens=(100, 100, 150),   # generations per stage
    price_noise=0.35,             # luck in each haggle
    money_per_meal=5.0,           # market price of a meal ~ mean shells per villager / 5
    wealth_fitness=0.3,           # fitness += this * log(1 + shells left to heirs)
    ornament=0.005,               # phase 2: shells are mostly money now, little jewellery value
    inherit=True,
    grave_goods=0.3,              # share of a villager's shells buried with them (money sink)
    steal_success=0.3, steal_amount=3, guard_block=0.5, punish_days=5, theft_fine=5,
    hire_min_shells=12, hire_ratio=3.0, afford_days=10,   # hire only if >= 3x mean shells and can pay 10 days
    guard_power=4, home_defense=10,
    revolt_min=5, revolt_cooldown=30, revolt_punish_days=6, poverty_line=0.5,
    tycoon_ratio=6.0,             # a revolt only targets someone with >= 6x the mean shells
    share_min_ratio=2.0,          # only villagers with > 2x mean shells give anything away
)

# gene name -> (low, high, init_low, init_high, mutation sigma)
GENES = dict(
    save=(0, 40, 0, 6, 1.0),      # shells I keep as a safety reserve unless I'm getting hungry
    steal=(0, 0.3, 0, 0.02, 0.02),
    wage=(0, 6, 0, 3, 0.4),       # shells/day I'd pay a guard
    min_wage=(0, 6, 0, 3, 0.4),   # shells/day I need to work as a guard
    guards=(0, 4, 0, 1, 0.3),     # how many guards I want when rich
    theta=(0, 1, 0, 1, 0.08),     # revolt threshold: join when this share of the poor already has
    share=(0, 0.3, 0, 0.05, 0.03),# share of my shells I give away per day when very rich
)
GENE_NAMES = list(GENES)


def init_genes(rng, N, values, dive_p):
    g = dict(values=values.copy(), dive_p=dive_p.copy())
    for k, (lo, hi, a, b, s) in GENES.items():
        g[k] = rng.uniform(a, b, N)
    return g


class World2(sim.World):
    def __init__(self, cfg, p2, rng):
        super().__init__(cfg, rng)
        self.p2 = p2
        self.cap = np.array(cfg["cap"][:3] + (10 ** 9,))

    def run_life(self, G, shells0, stage, log=False):
        cfg, p2, rng, N = self.cfg, self.p2, self.rng, self.N
        inv = np.zeros((N, N_GOODS), dtype=np.int64)
        inv[:, SHELL] = shells0
        alive = np.ones(N, bool)
        hunger = np.zeros(N, np.int64)
        meals = np.zeros(N)
        orn = np.zeros(N)
        punished = np.zeros(N, np.int64)
        employer = -np.ones(N, np.int64)
        estate = np.zeros(N, np.int64)       # shells at death (or at day 100)
        val = G["values"].copy()
        val[np.arange(N), self.cons] = 10.0
        ev = [] if log else None
        S = dict(trades=0, indirect=np.zeros(N_GOODS), price_sum=0, price_n=0,
                 theft_try=0, theft_ok=0, hires=0, guard_days=0, revolts=0, revolt_ok=0,
                 rebels=0, shared=0, max_shells=0, dives=0,
                 f_refuse=0, f_noshell=0, f_afford=0, f_save=0, guards_now=0, base_sum=0.0, holders=0,
                 revolt_log=[])
        cooldown = 0
        T = cfg["starve_days"]

        def nguards(a):
            return int(np.sum((employer == a) & alive))

        for day in range(cfg["days"]):
            idx = np.flatnonzero(alive)
            # --- hiring (stage >= 1)
            if stage >= 1 and p2.get("guards_on", True):
                mw = inv[idx, SHELL].mean() if idx.size else 0
                hire_line = max(p2["hire_min_shells"], p2["hire_ratio"] * mw)
                rich = idx[inv[idx, SHELL] >= hire_line]
                rich = rich[np.argsort(-inv[rich, SHELL])]
                for r in rich:
                    offer = G["wage"][r]
                    afford = int(inv[r, SHELL] // max(1, round(offer) * p2["afford_days"]))
                    want = min(int(round(G["guards"][r])), afford) - nguards(r)
                    if want <= 0 or employer[r] >= 0:
                        continue
                    cand = idx[(employer[idx] < 0) & (inv[idx, SHELL] < hire_line)
                               & (hunger[idx] >= 1) & (G["min_wage"][idx] <= offer) & (idx != r)
                               & ~np.isin(idx, rich)]
                    if cand.size:
                        pick = rng.choice(cand, min(want, cand.size), replace=False)
                        employer[pick] = r
                        S["hires"] += pick.size
                        if log:
                            for c in pick:
                                ev.append((day, "hire", int(r), int(c), int(round(offer)), -1))

            # --- produce or dive (guards and punished villagers don't)
            free = idx[(employer[idx] < 0) & (punished[idx] == 0)]
            dive = rng.random(free.size) < G["dive_p"][free]
            divers = free[dive]
            S["dives"] += divers.size
            found = divers[rng.random(divers.size) < cfg["shell_find_p"]]
            inv[found, SHELL] += 1
            workers = free[~dive]
            p = self.prod[workers]
            inv[workers, p] = np.minimum(inv[workers, p] + 1, self.cap[p])

            # --- market
            al = np.flatnonzero(alive)
            base_price = max(1.0, inv[al, SHELL].mean() / p2["money_per_meal"]) if al.size else 1.0
            S["base_sum"] += base_price
            S["holders"] += int((inv[al, SHELL] > 0).sum())
            for _ in range(cfg["meet_rounds"]):
                order = rng.permutation(np.flatnonzero(alive))
                for k in range(0, order.size - 1, 2):
                    a, b = order[k], order[k + 1]
                    ca, cb = self.cons[a], self.cons[b]
                    ia, ib = inv[a], inv[b]
                    va, vb = val[a], val[b]
                    best, best_s = None, 0.0
                    for x in range(3):
                        if ia[x] == 0 or x == ca:
                            continue
                        for y in range(3):
                            if y == x or ib[y] == 0 or y == cb or ia[y] >= self.cap[y] or ib[x] >= self.cap[x]:
                                continue
                            ga, gb = va[y] - va[x], vb[x] - vb[y]
                            if ga > 0 and gb > 0 and ga + gb > best_s:
                                best_s, best = ga + gb, (x, y)
                    if best is not None:
                        x, y = best
                        ia[x] -= 1; ib[x] += 1; ib[y] -= 1; ia[y] += 1
                        S["trades"] += 1
                        if y != ca: S["indirect"][y] += 1
                        if x != cb: S["indirect"][x] += 1
                        if log: ev.append((day, "trade", int(a), int(b), int(x), int(y)))
                        continue
                    # priced deal: buy your own food with shells, if the seller accepts shells
                    opts = []
                    if ib[ca] > 0 and ia[SHELL] > 0:
                        if vb[SHELL] > vb[ca]: opts.append((a, b))
                        else: S["f_refuse"] += 1
                    if ia[cb] > 0 and ib[SHELL] > 0:
                        if va[SHELL] > va[cb]: opts.append((b, a))
                        else: S["f_refuse"] += 1
                    if (ib[ca] > 0 and ia[SHELL] == 0) or (ia[cb] > 0 and ib[SHELL] == 0):
                        S["f_noshell"] += 1
                    if not opts:
                        continue
                    buyer, seller = opts[rng.integers(len(opts))]
                    db = min(hunger[buyer], T) / T
                    ds = min(hunger[seller], T) / T
                    # haggle around the market price: luck + whoever is hungrier pays for it
                    price = max(1, int(round(base_price * np.exp(rng.normal(0, p2["price_noise"])
                                                                  + p2.get("hunger_price", 0.5) * (db - ds)))))
                    have = inv[buyer, SHELL]
                    if have < price:
                        S["f_afford"] += 1
                        continue
                    if have - price < G["save"][buyer] and db < 0.5:
                        S["f_save"] += 1
                        continue           # not hungry enough to dip into savings
                    g = self.cons[buyer]
                    inv[seller, g] -= 1; inv[buyer, g] += 1
                    inv[buyer, SHELL] -= price; inv[seller, SHELL] += price
                    S["trades"] += 1; S["indirect"][SHELL] += 1
                    S["price_sum"] += price; S["price_n"] += 1
                    if log: ev.append((day, "buy", int(buyer), int(seller), int(g), int(price)))

            idx = np.flatnonzero(alive)
            mean_w = inv[idx, SHELL].mean() if idx.size else 0

            # --- theft (stage >= 1)
            if stage >= 1 and p2.get("theft", True) and idx.size > 5:
                w = inv[idx, SHELL]
                top = idx[w >= np.quantile(w, 0.8)]
                top = top[inv[top, SHELL] > 0]
                thieves = idx[(punished[idx] == 0) & (rng.random(idx.size) < G["steal"][idx])]
                for t in thieves:
                    tg = top[top != t]
                    if tg.size == 0:
                        continue
                    v = rng.choice(tg)
                    S["theft_try"] += 1
                    block = min(0.9, p2["guard_block"] * nguards(v))
                    if rng.random() < p2["steal_success"] * (1 - block):
                        amt = int(min(p2["steal_amount"], inv[v, SHELL]))
                        inv[v, SHELL] -= amt; inv[t, SHELL] += amt
                        S["theft_ok"] += 1
                        if log: ev.append((day, "steal", int(t), int(v), amt, nguards(v)))
                    else:
                        punished[t] = p2["punish_days"]
                        fine = int(min(p2["theft_fine"], inv[t, SHELL]))
                        inv[t, SHELL] -= fine; inv[v, SHELL] += fine
                        if log: ev.append((day, "caught", int(t), int(v), fine, nguards(v)))

            # --- revolt (stage >= 2)
            if stage >= 2 and cooldown == 0 and idx.size > 5:
                elig = idx[(employer[idx] < 0) & (punished[idx] == 0)
                           & (inv[idx, SHELL] < p2["poverty_line"] * mean_w)]
                if elig.size >= p2["revolt_min"]:
                    # hunger lowers the threshold: a starving villager needs almost no one else to rise
                    th = G["theta"][elig] * (1 - np.minimum(hunger[elig], T) / T)
                    joined = np.zeros(elig.size, bool)
                    while True:
                        frac = joined.mean()
                        new = (~joined) & (th <= frac + 1e-9)
                        if not new.any():
                            break
                        joined |= new
                    rebels = elig[joined]
                    target = idx[np.argmax(inv[idx, SHELL])]
                    if rebels.size >= p2["revolt_min"] and inv[target, SHELL] >= p2["tycoon_ratio"] * mean_w:
                        rebels = rebels[rebels != target]
                        leader = int(rebels[np.argmin(G["theta"][rebels])])
                        ng = nguards(target)
                        defend = p2["home_defense"] + p2["guard_power"] * ng
                        punished[rebels] = np.maximum(punished[rebels], 1)   # the day spent rising up
                        win = rng.random() < rebels.size / (rebels.size + defend)
                        S["revolts"] += 1; S["rebels"] += rebels.size
                        loot = int(inv[target, SHELL])
                        S["revolt_log"].append(dict(day=day, leader=leader, target=int(target), rebels=int(rebels.size),
                                                    loot=loot, win=bool(win), guards=ng,
                                                    leader_before=int(inv[leader, SHELL]),
                                                    mean_shells=float(mean_w)))
                        if win:
                            S["revolt_ok"] += 1
                            share, rem = divmod(loot, rebels.size)
                            inv[rebels, SHELL] += share
                            inv[leader, SHELL] += rem
                            inv[target, SHELL] = 0
                            employer[employer == target] = -1
                        else:
                            punished[rebels] = p2["revolt_punish_days"] + 1
                            fines = inv[rebels, SHELL] // 2
                            inv[rebels, SHELL] -= fines
                            inv[target, SHELL] += fines.sum()
                        cooldown = p2["revolt_cooldown"]
                        if log:
                            ev.append((day, "revolt_win" if win else "revolt_lose", leader, int(target),
                                       int(rebels.size), loot))
            cooldown = max(0, cooldown - 1)

            # --- eat
            c = self.cons[idx]
            has = inv[idx, c] > 0
            eaters = idx[has]
            inv[eaters, self.cons[eaters]] -= 1
            meals[eaters] += 1
            hunger[eaters] = 0
            hunger[idx[~has]] += 1

            # --- pay guards
            gidx = np.flatnonzero((employer >= 0) & alive)
            S["guard_days"] += gidx.size
            for gd in gidx:
                boss = employer[gd]
                wage = max(1, int(round(G["wage"][boss])))
                if inv[boss, SHELL] >= wage:
                    inv[boss, SHELL] -= wage; inv[gd, SHELL] += wage
                else:
                    employer[gd] = -1
                    if log: ev.append((day, "quit_unpaid", int(gd), int(boss), -1, -1))

            # --- giving (any stage)
            if mean_w > 0:
                givers = idx[inv[idx, SHELL] > p2["share_min_ratio"] * mean_w]
                poor = idx[inv[idx, SHELL] < p2["poverty_line"] * mean_w]
                for gv in givers:
                    amt = int(G["share"][gv] * inv[gv, SHELL])
                    if amt > 0 and poor.size:
                        r = rng.choice(poor)
                        inv[gv, SHELL] -= amt; inv[r, SHELL] += amt
                        S["shared"] += amt
                        if log: ev.append((day, "give", int(gv), int(r), amt, -1))

            orn[idx] += p2["ornament"] * np.minimum(inv[idx, SHELL], 5)
            S["max_shells"] = max(S["max_shells"], int(inv[idx, SHELL].max()) if idx.size else 0)

            # --- spoil
            for g in range(3):
                lost = rng.binomial(inv[:, g], self.rot[g])
                inv[:, g] -= lost
                if log:
                    for a in np.flatnonzero(lost):
                        ev.append((day, "rot", int(a), int(lost[a]), g, -1))

            punished = np.maximum(0, punished - 1)

            # --- starvation
            dead = alive & (hunger >= T)
            if dead.any():
                for a in np.flatnonzero(dead):
                    estate[a] = inv[a, SHELL]
                    if log: ev.append((day, "starve", int(a), int(inv[a, SHELL]), -1, -1))
                alive &= ~dead
                inv[dead] = 0
                employer[np.isin(employer, np.flatnonzero(dead))] = -1
                employer[dead] = -1

        estate[alive] = inv[alive, SHELL]
        order = np.argsort(-estate)
        rank = np.empty(N, np.int64); rank[order] = np.arange(1, N + 1)
        for rec in S["revolt_log"]:
            rec["leader_end"] = int(estate[rec["leader"]]); rec["leader_rank_end"] = int(rank[rec["leader"]])
            rec["target_end"] = int(estate[rec["target"]]); rec["target_rank_end"] = int(rank[rec["target"]])
            rec["richest_end"] = int(order[0])
        fitness = meals + orn + p2["wealth_fitness"] * np.log1p(estate)
        S["estate"] = estate
        S["price_n_out"] = S["price_n"]
        S["meals"] = meals
        S["survivors"] = int(alive.sum())
        return fitness, S, ev


def gini(x):
    x = np.sort(np.asarray(x, float))
    if x.sum() == 0:
        return 0.0
    n = x.size
    return float((2 * np.arange(1, n + 1) - n - 1).dot(x) / (n * x.sum()))


ACTIVE = {0: {"save", "share"},
          1: {"save", "share", "steal", "wage", "min_wage", "guards"},
          2: set(GENES)}


def evolve2(G, fit, cfg, rng, n, stage=2):
    """GA per village. Returns new genes and each child's primary parent (global index)."""
    N = fit.size
    NG = {k: np.empty_like(v) for k, v in G.items()}
    parent = np.empty(N, np.int64)
    e = cfg["elite"]
    for t in range(3):
        base = t * n
        f = fit[base:base + n]
        order = np.argsort(-f)
        for i in range(n):
            ci = base + i
            if i < e:
                pa = pb = base + order[i]
            else:
                c = rng.choice(n, cfg["tournament"]); pa = base + c[np.argmax(f[c])]
                c = rng.choice(n, cfg["tournament"]); pb = base + c[np.argmax(f[c])]
            parent[ci] = pa
            # values / dive_p
            if i < e:
                NG["values"][ci] = G["values"][pa]; NG["dive_p"][ci] = G["dive_p"][pa]
                for k in GENE_NAMES: NG[k][ci] = G[k][pa]
                continue
            m = rng.random(N_GOODS) < 0.5
            v = np.where(m, G["values"][pa], G["values"][pb])
            mm = rng.random(N_GOODS) < cfg["mut_p"]
            NG["values"][ci] = np.clip(v + mm * rng.normal(0, cfg["mut_sigma"], N_GOODS), 0, 1)
            d = G["dive_p"][pa] if rng.random() < 0.5 else G["dive_p"][pb]
            if rng.random() < cfg["mut_p"]:
                d = np.clip(d + rng.normal(0, cfg["mut_sigma"] * 0.5), 0, 1)
            NG["dive_p"][ci] = d
            for k, (lo, hi, a, b, s) in GENES.items():
                x = G[k][pa] if rng.random() < 0.5 else G[k][pb]
                # genes for rules not yet unlocked are not expressed, so they must not drift
                if rng.random() < cfg["mut_p"] and k in ACTIVE[stage]:
                    x = np.clip(x + rng.normal(0, s), lo, hi)
                NG[k][ci] = x
    return NG, parent


def stage_of(gen, p2):
    s = np.cumsum(p2["stage_gens"])
    return int(np.searchsorted(s, gen, side="right"))


def run_seed2(seed, cfg=None, p2=None, log_gens=None, phase1_gens=300, progress=None):
    cfg = {**sim.DEFAULT_CFG, **(cfg or {})}
    p2 = {**P2_CFG, **(p2 or {})}
    r1 = sim.run_seed(seed, dict(cfg, generations=phase1_gens))
    rng = np.random.default_rng(seed + 1_000_000)
    w = World2(cfg, p2, rng)
    N, n = w.N, cfg["n_per_type"]
    G = init_genes(rng, N, r1["values"], r1["dive_p"])
    shells = np.zeros(N, np.int64)
    total = int(sum(p2["stage_gens"]))
    log_gens = set(log_gens or [])
    history, events, snapshots = [], {}, {}
    estates, revolt_logs = [], []
    for gen in range(total):
        st = stage_of(gen, p2)
        lg = gen in log_gens
        if lg:
            snapshots[gen] = dict(shells0=shells.copy(),
                                  genes={k: v.copy() for k, v in G.items()})
        fit, S, ev = w.run_life(G, shells, st, log=lg)
        if lg:
            events[gen] = ev
        est = S["estate"]
        top_dyn = int(np.argmax(est))   # richest household
        ind = S["indirect"]
        h = dict(gen=gen, stage=st, meals=float(S["meals"].mean()), survivors=S["survivors"],
                 trades=S["trades"], shell_share=float(ind[SHELL] / ind.sum()) if ind.sum() else 0.0,
                 mean_price=S["price_sum"] / S["price_n"] if S["price_n"] else 0.0,
                 shells_total=int(est.sum()), gini=gini(est),
                 top10_share=float(np.sort(est)[-10:].sum() / est.sum()) if est.sum() else 0.0,
                 richest=int(est.max()), max_shells=S["max_shells"],
                 richest_house=top_dyn, richest_house_share=float(est[top_dyn] / est.sum()) if est.sum() else 0.0,
                 theft_try=S["theft_try"], theft_ok=S["theft_ok"], hires=S["hires"],
                 guard_days=S["guard_days"], revolts=S["revolts"], revolt_ok=S["revolt_ok"],
                 rebels=S["rebels"], shared=S["shared"], dive_rate=S["dives"] / (N * cfg["days"]),
                 shell_buys=S["price_n"],
                 f_refuse=S["f_refuse"], f_noshell=S["f_noshell"], f_afford=S["f_afford"], f_save=S["f_save"],
                 base_price=S["base_sum"] / cfg["days"], holders=S["holders"] / cfg["days"],
                 # do rich parents have rich children? rank correlation inherited vs final shells
                 mobility_corr=float(np.corrcoef(np.argsort(np.argsort(shells)), np.argsort(np.argsort(est)))[0, 1])
                 if shells.std() > 0 and est.std() > 0 else 0.0,
                 inherited_share=float(shells.sum() / est.sum()) if est.sum() else 0.0)
        for k in GENE_NAMES:
            h["g_" + k] = float(G[k].mean())
        h["g_val_shell"] = float(G["values"][:, SHELL].mean())
        tot = est.sum()
        for t, name in enumerate(("fisher", "gardener", "forester")):
            h["wealth_" + name] = float(est[t * n:(t + 1) * n].sum() / tot) if tot else 0.0
        h["richest_village"] = int(np.argmax(est) // n)
        history.append(h)
        estates.append(est.copy())
        if S["revolt_log"]:
            revolt_logs.append((gen, S["revolt_log"]))
        if progress and gen % 25 == 0:
            progress(seed, gen, h)
        # next generation: genes + inheritance
        NG, parent = evolve2(G, fit, cfg, rng, n, stage=st)
        # Inheritance follows the household: the next villager living in house i inherits house i's
        # shells. Strategies (genes) are learned from the village's most successful villagers (the GA).
        kept = np.floor(est * (1 - p2["grave_goods"])).astype(np.int64)
        new_shells = kept if p2["inherit"] else np.zeros(N, np.int64)
        G, shells = NG, new_shells
    return dict(seed=seed, history=history, events=events, snapshots=snapshots,
                types=w.type.copy(), phase1=r1["history"], estates=estates, revolt_logs=revolt_logs)
