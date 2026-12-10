"""Turn the staged action (capture logs) + the sampled motion/camera of the delivered .blend files into sound cues.
Every cue is anchored to a global frame and placed by where the character is relative to the camera on that frame."""
import json, glob, math, sys, os, numpy as np
_H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_H, "..", "scenes"))
import bpy                                   # s06_world needs it for import only
import s06_world as W
FPS = 24
LAST = 14118
WORK = os.environ.get("S06_WORK", os.path.join(_H, "..", "..", "work"))
ANA, CAP = os.path.join(WORK, "ana"), os.path.join(WORK, "cap")
CUES = []
rng = np.random.default_rng(6)
STEM = {"step_grass": "steps", "step_wood": "steps", "step_sand": "steps", "step_run": "steps"}
VOICE = {"hum_no", "hum_ok", "yawn", "sigh", "effort", "snore", "gasp", "laugh", "shout_hey"}
CROWD = {"crowd_angry", "crowd_cheer", "crowd_murmur", "crowd_groan"}


def stem_of(slot):
    return STEM.get(slot) or ("voices" if slot in VOICE else "crowd" if slot in CROWD else "foley")


class Shot:
    def __init__(self, path):
        d = np.load(path)
        self.P, self.VIS, self.CAM = d["P"], d["VIS"], d["CAM"]
        self.f0, self.f1 = int(d["f0"]), int(d["f1"])
        self.roots = [str(r) for r in d["roots"]]
        self.idx = {r: i for i, r in enumerate(self.roots)}

    def i(self, f):
        return min(max(f - self.f0, 0), self.f1 - self.f0)

    def hear(self, p, f, near=2.5):
        """gain (dB) and pan for a world point heard from the camera at frame f"""
        c = self.CAM[self.i(f)]
        C = c[:3]; R = c[3:12].reshape(3, 3); lens, sw, asp = c[12], c[13], c[14]
        v = R.T @ (np.asarray(p) - C)
        depth = -v[2]; dist = float(np.linalg.norm(np.asarray(p) - C))
        tx = sw / (2 * lens)
        db = -20 * math.log10(max(dist, near) / near)
        # long lenses bring the subject close: credit part of the zoom (35 mm = neutral)
        db += 6 * math.log2(max(lens, 20) / 35) * 0.5
        if depth > 0.1:
            nx, ny = v[0] / depth / tx, v[1] / depth / (tx / asp)
            on = abs(nx) < 1.08 and abs(ny) < 1.12
            pan = float(np.clip(nx, -1, 1)) * 0.6
        else:
            on, pan = False, float(np.sign(v[0])) * 0.7
        if not on:
            db -= 12 if depth > 0 else 18
        return db, pan, on, dist


TRIM = 8.0          # overall foley level against the VO (dB)
# loudest a single sound may get, even in a close-up (dB on top of its file's own peak level)
MAXDB = {"step_grass": -14, "step_wood": -13, "step_sand": -15, "step_run": -11, "cloth": -16, "sit_thud": -12, "body_fall": -9,
       "hand_fish": -12, "hand_fruit": -13, "hand_sack": -11, "shell_click": -10, "shell_string": -10, "bite": -11,
       "splash": -9, "torch_whoosh": -12, "wood_bang": -4, "wood_knock": -8, "swish": -13,
       "hum_no": -11, "hum_ok": -12, "yawn": -9, "sigh": -12, "effort": -12, "snore": -12, "gasp": -10, "laugh": -12, "shout_hey": -11}
def add(slot, f, db, pan=0.0, rate=None, dt=0.0, seed=None, why=""):
    db += TRIM
    db = min(db, MAXDB.get(slot, -12.0))
    if db < -32:
        return
    CUES.append(dict(f=int(f), slot=slot, db=round(float(db), 1), pan=round(float(pan), 2), stem=stem_of(slot),
                     rate=round(float(rate if rate is not None else rng.uniform(0.95, 1.05)), 3), dt=round(dt, 3),
                     seed=int(seed if seed is not None else rng.integers(1 << 30)), why=why))


def add_bed(slot, f0, f1, env_f, env_db, env_pan, seed, why=""):
    CUES.append(dict(type="bed", slot=slot, stem=stem_of(slot), f0=int(f0), f1=int(f1), env_f=[int(x) for x in env_f],
                     env_db=[round(float(x), 1) for x in env_db], env_pan=[round(float(x), 2) for x in env_pan], seed=int(seed), why=why))


# ------------------------------------------------------------------ footsteps from the feet themselves
def footsteps(sh):
    P, V = sh.P, sh.VIS
    N, A = V.shape
    out = []
    for j in range(A):
        if V[:, j].sum() < 6:
            continue
        pel = P[:, j, 0]
        pv = np.r_[0, np.linalg.norm(np.diff(pel[:, :2], axis=0), axis=1)] * FPS
        for k in (2, 3):
            ft = P[:, j, k]; z = ft[:, 2]
            sp = np.r_[0, np.linalg.norm(np.diff(ft[:, :2], axis=0), axis=1)] * FPS
            last = -99
            for i in range(3, N - 1):
                if not (V[i, j] and V[i - 3, j]):
                    continue
                if pv[max(0, i - 4):i + 4].mean() < 0.35 or pv[i] > 30:      # standing still / a teleport between uses
                    continue
                if sp[i] < 0.45 and sp[max(0, i - 6):i].max() > 1.1 and z[i] <= z[max(0, i - 8):i + 9].min() + 0.035 and i - last > 7:
                    last = i
                    f = sh.f0 + i
                    run = pv[max(0, i - 4):i + 4].mean() > 2.6
                    gz = W.height(float(ft[i, 0]), float(ft[i, 1]))
                    surf = "step_wood" if z[i] - gz > 0.22 else ("step_sand" if gz < 0.45 else "step_grass")
                    db, pan, on, dist = sh.hear(ft[i], f, near=2.0)
                    base = -15 if not run else -9
                    if surf == "step_wood": base += 2
                    out.append((f, surf if not run or surf == "step_wood" else "step_run", db + base, pan, j))
    # in a crowd, only the nearest few steps per instant are worth hearing
    out.sort(key=lambda e: (e[0], -e[2]))
    kept, per = [], {}
    for e in out:
        b = e[0] // 2
        per[b] = per.get(b, 0) + 1
        if per[b] <= 3:
            kept.append(e)
    for f, slot, db, pan, j in kept:
        add(slot, f, db, pan, rate=rng.uniform(0.9, 1.1), why=f"step a{j}")
    return len(kept)


# ------------------------------------------------------------------ actions from the staging logs
STAND = {"idle", "hold_fruit", "offer_fish", "offer_fruit", "offer", "receive", "carry", "fish", "sack", "poor_fish",
         "basket_fish", "axe_rest", "guard", "torch", "rally", "cheer", "shell"}
LOW = {"sit", "kneel"}
EAT = {"eat", "eat_low"}


def expand(e):
    st = [tuple(s) for s in e["steps"]]
    if not e["loop"] or len(st) < 2:
        return st
    per = st[-1][0] - st[0][0]
    if per <= 0:
        return st
    out = []; k = 0
    while st[0][0] + k * per <= e["f1"] + per:
        out += [(f + k * per, kd, ex) for (f, kd, ex) in st[:-1]]
        k += 1
    return out


def pos_of(sh, j, f, bone=1):
    return sh.P[sh.i(f), j, bone]


def visible(sh, j, f):
    return 0 <= f - sh.f0 < sh.VIS.shape[0] and sh.VIS[f - sh.f0, j]


def actions(sh, log, hungry_blocks):
    roots = sh.idx
    n_ev = 0
    for e in log:
        if e["t"] != "seq" or e["root"] not in roots:
            continue
        j = roots[e["root"]]
        st = expand(e)
        hungry = e["n"] in hungry_blocks
        female = str(e["model"]) in FEMALE
        looks = []
        for a, b in zip(st, st[1:]):
            fa, ka, xa = a; fb, kb, xb = b
            if fb < sh.f0 or fa > sh.f1:
                continue
            if not visible(sh, j, min(max(fb, sh.f0), sh.f1)):
                continue
            p = pos_of(sh, j, fb)
            db, pan, on, dist = sh.hear(p, fb)
            if kb != ka:
                if kb in LOW and ka not in LOW:
                    add("cloth", fa + 2, db - 12, pan, why=f"{ka}->{kb}")
                    add("sit_thud", fb - 1, db - 9, pan, why="sits")
                    if hungry: add("sigh", fb + 3, db - 8, pan, rate=1.1 if female else 0.95, why="hungry sigh")
                elif ka in LOW and kb not in LOW and kb != "collapse" and kb not in EAT:
                    add("effort", fa + 3, db - 10, pan, rate=1.15 if female else 1.0, why="stands up")
                    add("cloth", fa + 4, db - 12, pan, why="stands up")
                elif kb == "collapse":
                    add("sigh", fa + 2, db - 7, pan, rate=1.1 if female else 0.9, why="last breath")
                    add("cloth", fa + 6, db - 11, pan)
                    add("body_fall", fb - 1, db - 6, pan, why="collapses")
                elif kb == "eat" and ka == "eat_low":
                    add("bite", fb, db - 9, pan, rate=rng.uniform(0.9, 1.1), why="another bite")
                elif kb in ("eat", "eat_low") and ka not in ("eat", "eat_low"):
                    add("cloth", fa + 2, db - 15, pan)
                    for k in range(4):
                        add("bite", fb + k * int(rng.integers(9, 14)), db - (8 if k == 0 else 15), pan, rate=rng.uniform(0.9, 1.1), why="eats")
                elif kb.startswith("offer") or kb in ("receive", "hold_fruit", "carry"):
                    add("cloth", (fa + fb) // 2, db - 14, pan, why=f"{ka}->{kb}")
                    item = "hand_fish" if "fish" in kb else ("hand_fruit" if "fruit" in kb else None)
                    if item: add(item, fb - 2, db - 12, pan)
                elif kb.startswith("swim"):
                    add("splash", fb, db - 6, pan, why=kb)
                n_ev += 1
            # extras
            q = xb or ""
            if q.startswith("look."):
                looks.append(fb)
            if q.startswith("_yawn"):
                add("yawn", fa, db - 2, pan, rate=1.1 if female else 1.0, why="yawn"); n_ev += 1
            if q.startswith("_doze") and xa != xb:
                for k in range(0, max(1, (fb - fa) // 60 + 1)):
                    add("snore", fa + 10 + k * 66, db - 9, pan, why="dozes"); n_ev += 1
            if q.startswith("_swat"):
                add("swish", fb - 3, db - 6, pan, why="swats"); n_ev += 1
        # head shakes: three or more quick looks in a row = 'mm-mm'
        looks.sort(); i = 0
        while i < len(looks):
            k = i
            while k + 1 < len(looks) and looks[k + 1] - looks[k] <= 14:
                k += 1
            if k - i >= 1 and sh.f0 <= looks[i] <= sh.f1 and visible(sh, j, looks[i]):
                db, pan, on, dist = sh.hear(pos_of(sh, j, looks[i]), looks[i])
                add("hum_no", looks[i] - 2, db - 5, pan, rate=1.12 if female else 1.0, why="shakes head: no"); n_ev += 1
            i = k + 1
    return n_ev


def exchanges(sh, log):
    n = 0
    for e in log:
        if e["t"] != "exchange":
            continue
        ia, ib = e["items"]
        a = np.array([*e["a"], 1.1]); b = np.array([*e["b"], 1.1]); m = (a + b) / 2
        for f, it, who in ((e["give"], ia, "give"), (e["pay"], ib, "pay")):
            if not sh.f0 <= f <= sh.f1:
                continue
            db, pan, on, dist = sh.hear(m, f)
            slot = {"fish": "hand_fish", "fruit": "hand_fruit", "sack": "hand_sack", "shell": "shell_click"}.get(it, "hand_fruit")
            add("cloth", f - 9, db - 13, pan, why=f"reach ({who})")
            n += 1
    return n


def crowds(sh, log):
    """torch / rally / cheer crowds: one continuous crowd layer per block, its level from who is in shot and how close"""
    groups = {}
    for e in log:
        if e["t"] == "pose" and e["kind"] in ("torch", "rally", "cheer") and e["root"] in sh.idx:
            groups.setdefault((e["n"], "crowd_cheer" if e["kind"] == "cheer" else "crowd_angry"), []).append(e)
        elif e["t"] == "seq" and not e["loop"] and e.get("root") in sh.idx and any(st[1] in ("torch", "rally") for st in e["steps"]):
            fr = min(st[0] for st in e["steps"] if st[1] in ("torch", "rally"))
            groups.setdefault((e["n"], "crowd_angry"), []).append(dict(e, kind="torch", f0=fr))
        elif e["t"] == "walk" and "up_torch" in str(e.get("upper")) and e.get("root") in sh.idx:
            groups.setdefault((e["n"], "crowd_angry"), []).append(dict(e, kind="torch"))
    n = 0
    for (blk, slot), es in groups.items():
        f0 = max(min(e["f0"] for e in es), sh.f0); f1 = min(max(e["f1"] for e in es), sh.f1)
        if f1 - f0 < 12:
            continue
        ef, edb, ep = [], [], []
        for f in range(f0, f1 + 1, 6):
            pw = 0.0; px = 0.0
            for e in es:
                j = sh.idx[e["root"]]
                if f < e["f0"] or not visible(sh, j, f): continue
                db, pan, on, dist = sh.hear(pos_of(sh, j, f), f, near=3.0)
                w = 10 ** (db / 10); pw += w; px += w * pan
            g = 10 * math.log10(pw) if pw > 0 else -60
            ef.append(f); edb.append(min(-5.0, g - 8)); ep.append(px / pw if pw else 0.0)
        add_bed(slot, f0, f1, ef, edb, ep, seed=blk * 10 + (slot == "crowd_cheer"), why=f"block {blk} {len(es)} people")
        # a few individual torch whooshes / shouts from the nearest ones
        near = sorted(es, key=lambda e: -sh.hear(pos_of(sh, sh.idx[e["root"]], (f0 + f1) // 2), (f0 + f1) // 2)[0])[:3]
        for e in near:
            j = sh.idx[e["root"]]
            for f in range(f0 + int(rng.integers(6, 30)), f1, int(rng.integers(40, 70))):
                if not visible(sh, j, f): continue
                db, pan, on, dist = sh.hear(pos_of(sh, j, f), f)
                if e["kind"] == "torch": add("torch_whoosh", f, db - 12, pan, why="torch pump")
        n += 1
    return n


def objects(sh, fid):
    """props moved by the characters: a door kicked in, houses brought down, shells added to a string, flies"""
    p = f"{ANA}/o{fid:02d}.json"
    if not os.path.exists(p):
        return 0
    O = json.load(open(p)); n = 0
    for o in O.get("door", []):
        k = o["keys"]["rotation_euler"]
        db, pan, on, dist = sh.hear(o["loc"], k[1] + 3)
        add("wood_bang", k[1] + 2, db - 1, pan, why="door bursts open"); add("wood_bang", k[1] + 5, db - 7, pan, why="door hits the wall"); n += 1
    for name, objs in O.items():
        if not name.startswith("falling_"):
            continue
        for o in objs:
            k = o["keys"]["rotation_euler"]; ff = k[1]
            db, pan, on, dist = sh.hear(o["loc"], ff + 6)
            add("wood_knock", ff + 1, db - 4, pan, why="house buckles")
            add("wood_bang", ff + 7, db + 2, pan, why="house falls")
            add("body_fall", ff + 13, db + 2, pan, rate=0.7, why="house settles"); n += 1
    groups = {}
    for o in O.get("hero_cowrie", []):
        v = o["keys"].get("hide_render", [])
        if len(v) >= 3: groups.setdefault(v[1], []).append(o)
    starts = sorted(groups)
    for fa in starts:
        if len(groups[fa]) == 1 and fa != starts[0]:
            db, pan, on, dist = sh.hear(groups[fa][0]["loc"], fa)
            add("shell_string", fa, db - 3, pan, why="one more shell on the string"); n += 1
    for o in O.get("flies", []):
        v = o["keys"]["hide_render"]; f0, f1 = v[1], v[2] - 1
        ef, edb, ep = [], [], []
        for f in range(f0, f1 + 1, 6):
            db, pan, on, dist = sh.hear(o["loc"], f, near=1.0)
            ef.append(f); edb.append(min(-16.0, db - 6) if on else -60); ep.append(pan)
        if max(edb) > -40:
            add_bed("fly", f0, f1, ef, edb, ep, seed=f0, why="flies over the food"); n += 1
    return n


def murmur(sh, log, blocks):
    """a busy market: the chatter of whoever is in shot"""
    n = 0
    for b in [e for e in log if e["t"] == "block" and e["n"] in blocks]:
        f0, f1 = max(b["f0"], sh.f0), min(b["f1"], sh.f1)
        ef, edb, ep = [], [], []
        for f in range(f0, f1 + 1, 6):
            pw = px = 0.0
            for j in range(sh.VIS.shape[1]):
                if not visible(sh, j, f): continue
                db, pan, on, dist = sh.hear(pos_of(sh, j, f), f, near=3.0)
                if on: w = 10 ** (db / 10); pw += w; px += w * pan
            ef.append(f); edb.append(min(-12.0, 10 * math.log10(pw) - 13) if pw else -60); ep.append(px / pw if pw else 0)
        add_bed("crowd_murmur", f0, f1, ef, edb, ep, seed=b["n"], why=f"market chatter, block {b['n']}"); n += 1
    return n


WORDS = json.load(open(os.path.join(_H, "..", "overlay", "timing.json")))
def word_frame(blk, word, k=0):
    B = WORDS[blk - 1] if isinstance(WORDS, list) else WORDS["blocks"][blk - 1]
    hits = [w for w in B["words"] if w[0].split("(")[0] == word]
    return int(round(hits[k][1] * FPS)) + 1


def specials(sh, log):
    """moments the script calls out"""
    n = 0
    runs = [e for e in log if e["t"] == "walk" and e["n"] == 30 and "Run" in e["clip"]]
    if runs and sh.f0 <= runs[0]["f0"] <= sh.f1:
        thief, chaser = sorted(runs, key=lambda e: e["f0"])[:2]
        for e, slot, dt, d in ((thief, "gasp", -6, 0), (chaser, "shout_hey", 4, 0), (chaser, "shout_hey", 30, -3)):
            if e["root"] in sh.idx:
                j = sh.idx[e["root"]]; f = e["f0"] + dt
                db, pan, on, dist = sh.hear(pos_of(sh, j, max(f, e["f0"])), f)
                add(slot, f, db + d, pan, why="thief seen" if slot == "gasp" else "the owner gives chase"); n += 1
    for blk, word, slot, db in ((41, "lose", "crowd_groan", -10), (42, "same", "crowd_groan", -14)):
        try:
            f = word_frame(blk, word)
        except Exception:
            continue
        if sh.f0 <= f <= sh.f1:
            add(slot, f, db, 0.0, why=f"block {blk}: they lose"); n += 1
    return n


ITEM = {"fish": "hand_fish", "sack": "hand_sack", "fruit": "hand_fruit", "trade_shell": "shell_click", "torch": "torch_whoosh"}
def held(sh, fid, arms):
    """every time a thing appears in a hand (taken, handed over, a torch picked up) - from the hand props' own windows"""
    p = f"{ANA}/h{fid:02d}.json"
    if not os.path.exists(p):
        return 0
    n = 0
    for r in json.load(open(p)):
        slot = ITEM.get(r["base"])
        if not slot or r["arm"] not in arms:
            continue
        j = arms[r["arm"]]
        vis = np.where(sh.VIS[:, j])[0]
        if not len(vis):
            continue
        first = sh.f0 + vis[0]
        for f, kind in ((r["a0"], "take"), (r["a1"] + 1, "let go")):
            if f <= first + 2 or f >= sh.f1 - 1 or not visible(sh, j, min(f, sh.f1)):
                continue
            if kind == "let go" and slot == "torch_whoosh":
                continue
            hand = (sh.P[sh.i(f), j, 4] + sh.P[sh.i(f), j, 5]) / 2
            db, pan, on, dist = sh.hear(hand, f)
            g = {"hand_fish": -7, "hand_sack": -6, "hand_fruit": -8, "shell_click": -5, "torch_whoosh": -6}[slot]
            add(slot, f, db + g - (4 if kind == "let go" else 0), pan, why=f"{kind} {r['base']}")
            n += 1
    return n


FEMALE = set()
if __name__ == "__main__":
    import s06_film as FM
    FEMALE |= set(getattr(FM, "FEMALE", []))
    hungry = {4, 9, 13, 15, 53}
    tot = {}
    for p in sorted(glob.glob(f"{ANA}/a*.npz")):
        fid = int(os.path.basename(p)[1:3])
        sh = Shot(p)
        if not os.path.exists(f"{CAP}/log_{fid:02d}.json"):
            print("no log yet for", fid); continue
        L = json.load(open(f"{CAP}/log_{fid:02d}.json"))
        log = [e for e in L["log"] if e.get("root") not in set(L["removed"])]
        # sanity: logged actors must exist in the delivered file at the logged spot
        miss = [e["root"] for e in log if e["t"] == "seq" and e["root"] not in sh.idx]
        s = footsteps(sh); a = actions(sh, log, hungry); x = exchanges(sh, log); c = crowds(sh, log) + held(sh, fid, {str(a): k for k, a in enumerate(np.load(p)['arms'])}) + objects(sh, fid) + murmur(sh, log, {20, 21, 25}) + specials(sh, log)
        tot[fid] = (s, a, x, c, len(miss))
        print(f"file {fid:02d}: steps {s}, actions {a}, exchanges {x}, crowds {c}, unmatched actors {len(miss)}")
    # thin out repeats: the same kind of sound closer together than its spacing keeps only the loudest
    SPACE = {"hum_no": 12, "hum_ok": 12, "swish": 18, "sigh": 10, "torch_whoosh": 8, "yawn": 48, "snore": 30, "effort": 8,
             "bite": 4, "hand_fish": 3, "hand_sack": 3, "hand_fruit": 3, "shell_click": 3, "sit_thud": 3, "body_fall": 4, "cloth": 3, "gasp": 24, "shout_hey": 12}
    one = [c for c in CUES if c.get("type") != "bed"]; beds = [c for c in CUES if c.get("type") == "bed"]
    keep = []
    for slot in sorted({c["slot"] for c in one}):
        cs = sorted([c for c in one if c["slot"] == slot and c["db"] > -30], key=lambda c: -c["db"])
        sp = SPACE.get(slot, 0); taken = []
        for c in cs:
            if all(abs(c["f"] - t) >= sp for t in taken) or sp == 0:
                taken.append(c["f"]); keep.append(c)
    CUES[:] = keep + beds
    CUES.sort(key=lambda c: c.get("f", c.get("f0")))
    json.dump(dict(fps=FPS, last_frame=LAST, cues=CUES), open(os.path.join(_H, "cues.json"), "w"), indent=0)
    print("cues", len(CUES))
