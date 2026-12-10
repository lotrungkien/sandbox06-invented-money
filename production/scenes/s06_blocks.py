import math
"""Staging for every VO block: who is where doing what, time of day, and the camera setups.
Each block function gets (f0, f1) in global frames and returns dict(light=(kind, side_deg), cams=[setup, ...]).
A setup is dict(pos, tgt, lens, f, mv); the builder hands setups to the block's sub-shots in order."""
import bpy, math, random
from mathutils import Vector, Matrix
import s06_world as W
import s06_actors as Act
import s06_film as FM
from s06_film import G, CAST, MALE, FEMALE, facing, crowd
import build_anim_test as BT
import ue_villager2 as V

P = Act.pose; S = Act.seq; WK = Act.walk
F_ = W.VIL["forest"]; M_ = W.VIL["market"]; GV = W.VIL["garden"]; SV = W.VIL["fisher"]


def obj(name):
    return bpy.data.objects[name]


def front(o, dist, side=0.0):
    """point in front of a house's door (world xy)"""
    big = "big" in o.data.name
    d = 6.0 + (2.7 if big else 0) if big else 4.6
    if o.name.startswith("stilthouse"):
        d = 4.0 + 1.6
    if o.name.startswith("roundhouse"):
        d = 4.6
    p = o.matrix_world @ Vector((side, -d / 2 - dist, 0))
    return Vector((p.x, p.y))


def HL(h, x, y):
    """house-local point (x right, y towards the door side = negative) to world xy"""
    p = h.matrix_world @ Vector((x, y, 0))
    return Vector((p.x, p.y))


def hdepth(h):
    n = h.data.name
    return 6.0 if "big" in n else (4.0 if n.startswith("stilthouse") else 4.6)


def cam(pos, tgt, lens=35, f=2.8, **mv):
    return dict(pos=pos, tgt=tgt, lens=lens, f=f, mv=mv)


def two_shot(a, b, dist=4.2, side=1, back=0.6, h=1.25, lens=50, f=2.2, **mv):
    """camera perpendicular to the line between two people"""
    a, b = Vector(a), Vector(b); m = (a + b) / 2; d = (b - a).normalized(); s = Vector((d.y, -d.x)) * side
    p = m + s * dist - d * back
    return cam(G(p.x, p.y, h), G(m.x, m.y, 1.15), lens, f, **mv)


def ots(a, b, h=1.55, lens=50, f=2.0, **mv):
    """over-the-shoulder of a, looking at b"""
    a, b = Vector(a), Vector(b); d = (b - a).normalized(); s = Vector((d.y, -d.x))
    p = a - d * 1.35 + s * 0.62
    return cam(G(p.x, p.y, h), G(b.x, b.y, 1.4), lens, f, **mv)


def refuse_steps(kind, period=84):
    """holds `kind` and every few seconds shakes his head: no, no, no"""
    return [(1, kind, None), (period - 50, kind, None), (period - 45, kind, BT.look(32)), (period - 39, kind, BT.look(-32)),
            (period - 33, kind, BT.look(30)), (period - 27, kind, BT.look(-26)), (period - 20, kind, BT.look(8)), (period, kind, None)]


def refuser(model, tribe, wealth, kind, x, y, yaw, f0, f1, seed):
    return S(model, tribe, wealth, refuse_steps(kind, random.Random(seed).randint(70, 90)), x, y, yaw, f0 - 30, f1, seed=seed)


def trade(giver, taker, gk, tk, a, b, f0, f1, seed, refuse=False, gw=1, tw=1):
    """two villagers facing each other; refuse = the taker turns his shoulder away and shakes his head"""
    ya, yb = facing(a[0], a[1], b[0], b[1]), facing(b[0], b[1], a[0], a[1])
    ra = P(giver[0], giver[1], gw, gk, a[0], a[1], ya, f0, f1, seed=seed)
    if refuse:
        rb = refuser(taker[0], taker[1], tw, tk, b[0], b[1], yb + 35, f0, f1, seed + 1)
        Act.ALL[-1] = (rb[0], f0, f1)
    else:
        rb = P(taker[0], taker[1], tw, tk, b[0], b[1], yb, f0, f1, seed=seed + 1)
    return ra, rb


# ====================================================================== OPENING
def b1(f0, f1):
    """night, torches flood the forest village towards the big house; the rich man waits at his door"""
    ch = obj("chief_house"); cx, cy = ch.location.x, ch.location.y
    py = cy - 5.4
    P("Bill05", "forester", 3, "rich", cx, py + 0.4, 0, f0, f1, seed=2)
    P("Bill11", "forester", 0, "guard", cx - 2.4, py - 0.4, 15, f0, f1, seed=3)
    P("Bill02", "forester", 0, "guard", cx + 2.4, py - 0.4, -15, f0, f1, seed=4)
    rng = random.Random(1); k = 0
    for row in range(3):
        for col in range(6):
            x = cx - 5.5 + col * 2.1 + rng.uniform(-0.4, 0.4) + (0.9 if row % 2 else 0)
            y0 = py - 5.0 - row * 2.0 + rng.uniform(-0.4, 0.4)
            t = ["fisher", "gardener", "fisher", "forester", "gardener", "fisher"][k % 6]
            m = rng.choice(MALE + FEMALE[:2])
            if k % 3 == 0:   # torch-bearers walking in
                r = WK(m, t, 0, "MM_Walk_Fwd", [(x + rng.uniform(-0.5, 0.5), y0 - 2.6), (x, y0 + 0.3)], f0, f1, seed=10 + k, upper=BT.up_torch, prop_kind="torch")
            else:
                kind = rng.choice(["torch", "rally", "torch", "cheer"])
                r = P(m, t, 0, kind, x, y0, 180 + rng.uniform(-15, 15) + (cx - x) * 3, f0, f1, seed=10 + k)
            FM.torch_light_for(r[1], f0, f1)
            k += 1
    return dict(light=("night", 0), cams=[
        cam(G(cx - 6.5, py - 15.5, 1.0), G(cx + 0.4, py + 1.2, 2.4), 30, 2.2, push=0.18),
        cam(G(cx + 1.4, py - 4.6, 0.9), G(cx, py + 0.4, 1.6), 40, 2.0, push=0.08),
        cam(G(cx + 9, py - 12, 7.5), G(cx, py - 3, 1.0), 35, None, slide=-2.0),
    ])


def b2(f0, f1):
    """day: nobody eats what they make. Fisher -> gardener: no. Gardener -> forester: no. Forester -> fisher: no."""
    a1, b1_ = (M_.x - 2.0, M_.y - 4.8), (M_.x - 0.8, M_.y - 4.3)
    trade(("Bill04", "fisher"), ("Bill09", "gardener"), "offer_fish", "hold_fruit", a1, b1_, f0, f1, 21, refuse=True)
    a2, b2_ = (GV.x + 1.0, GV.y - 14.0), (GV.x + 2.2, GV.y - 14.4)
    trade(("BillW02", "gardener"), ("Bill02", "forester"), "offer_fruit", "sack", a2, b2_, f0, f1, 23, refuse=True)
    FM.fruit_pile(a2[0] - 0.6, a2[1] + 0.4, 9, f0, f1, seed=2)
    a3, b3_ = (SV.x - 3.0, SV.y + 3.5), (SV.x - 1.8, SV.y + 3.9)
    P("Bill11", "forester", 1, "sack", a3[0], a3[1], facing(a3[0], a3[1], b3_[0], b3_[1]), f0, f1, seed=25)
    refuser("Bill12", "fisher", 1, "poor_fish", b3_[0], b3_[1], facing(b3_[0], b3_[1], a3[0], a3[1]) + 35, f0, f1, 26)
    Act.ALL[-1] = (Act.ALL[-1][0], f0, f1)
    return dict(light=("day", 35), cams=[
        cam(G(28, -40, 22), G(24, 30, 0), 24, None, rise=4, push=0.06),
        FM_two(a1, b1_), FM_two(a2, b2_, side=-1), FM_two(a3, b3_)])


def FM_two(a, b, side=1, **kw):
    return two_shot(a, b, side=side, push=0.06, **kw)


def b3(f0, f1):
    """fish rots in a day, grain keeps for weeks, shells never rot"""
    x, y = SV.x + 3.0, SV.y + 9.5
    FM.fish_pile(x, y, 14, f0, f1, rot_from=f0 + 5, rot_to=f0 + 60, seed=3)
    FM.flies(x, y, 0.35, 9, f0 + 30, f1, seed=3)
    gx_, gy_ = F_.x - 3.0, F_.y + 8.8
    rx, ry = 111.0, -6.0
    for k in range(6):
        FM.one_shell(rx + random.Random(k).uniform(-0.6, 0.6), ry + random.Random(k + 9).uniform(-0.5, 0.5), W.height(rx, ry) + 0.06, f0, f1, scale=1.6)
    return dict(light=("day", -30), cams=[
        cam(G(x - 1.2, y - 1.3, 0.75), G(x, y, 0.1), 60, 2.0, push=0.15),
        cam(G(obj("granary").location.x - 5.5, obj("granary").location.y - 5.0, 1.4), G(obj("granary").location.x, obj("granary").location.y, 1.6), 40, 3.5, slide=0.8),
        cam(Vector((rx - 2.2, ry - 2.2, 1.6)), Vector((rx, ry, W.height(rx, ry))), 40, 3.5, orbit=12),
    ])


def b4(f0, f1):
    """each villager a simple evolving AI; 8 days without food it dies (a hungry gardener walking, slowing)"""
    y0 = GV.y - 17
    path = [(GV.x - 7, y0), (GV.x + 5, y0 + 1)]
    r = WK("Bill03", "gardener", 0, "MM_Walk_Fwd", path, f0, f1, seed=31, upper=lambda a, F: (V_hang(a, F)), lean=8, head=12, slow=1.3)
    crowd(4, GV.x + 2, GV.y + 2, 4, f0, f1, "G", ("idle", "eat"), seed=4)
    return dict(light=("day", 50), cams=[
        cam(G(GV.x - 6, y0 - 4.5, 1.1), G(GV.x - 5, y0, 1.1), 40, 2.4, follow=(r[0], Vector((1.2, -4.2, 0.2)), 1.1)),
        cam(G(GV.x + 2, y0 - 5, 1.0), G(GV.x - 1, y0 + 0.4, 1.2), 85, 2.0, follow=(r[0], Vector((4.5, -6.5, 0.6)), 1.3)),
    ])


def V_hang(a, F):
    import ue_villager2 as V
    V.hang_arm(a, "l", F, 0.4); V.hang_arm(a, "r", F, 0.4)


def b5(f0, f1):
    """scale: pull back from our three islands (plate for the grid of worlds)"""
    return dict(light=("day", 80), cams=[
        cam(Vector((40, -30, 30)), Vector((30, 35, 0)), 28, None, p1=(60, -140, 160), aim=(0, 10, 0)),
        cam(Vector((150, 40, 90)), Vector((30, 35, 0)), 24, None, p1=(260, 60, 220)),
    ])


def b6(f0, f1):
    """dawn market, generation 0: everyone holds food, nobody moves"""
    rng = random.Random(6)
    kinds = {"S": "poor_fish", "G": "hold_fruit", "F": "sack"}
    k = 0
    for row in range(4):
        for col in range(6):
            x = M_.x - 6 + col * 2.3 + rng.uniform(-0.4, 0.4); y = M_.y - 7 + row * 2.2 + rng.uniform(-0.4, 0.4)
            t = "SGF"[(row + col) % 3]
            P(rng.choice(MALE + FEMALE), FM.TRIBE_OF[t], 1, kinds[t] if rng.random() < 0.8 else "idle", x, y, rng.uniform(0, 360), f0, f1, seed=600 + k)
            k += 1
    return dict(light=("dawn", 30), cams=[
        cam(G(M_.x - 10, M_.y - 16, 6), G(M_.x, M_.y - 3, 0.8), 30, None, push=0.12),
        cam(G(M_.x + 1, M_.y - 12.5, 1.5), G(M_.x - 1, M_.y - 6, 1.4), 85, 2.0, slide=1.5),
    ])


# ====================================================================== PART 1
def b7(f0, f1):
    """fisher #27 offers his fish 22 times; every gardener says no (montage: four places)"""
    fm, ft = CAST["fisher27"]
    spots = [(M_.x - 2, M_.y - 5), (GV.x + 3, GV.y - 6), (M_.x - 5.5, M_.y - 7.5), (GV.x, GV.y - 18)]
    cams_ = []
    for i, (x, y) in enumerate(spots):
        a, b = (x, y), (x + 1.3, y + 0.4)
        trade((fm, ft), (["Bill09", "Bill12", "BillW03", "Bill01"][i], "gardener"), "offer_fish", "hold_fruit", a, b, f0, f1, 70 + i * 2, refuse=True)
        cams_.append(ots(a, b) if i % 2 == 0 else two_shot(a, b, side=-1, lens=40, push=0.08))
    return dict(light=("day", 40), cams=cams_)


def b8(f0, f1):
    """frozen market: the double coincidence of wants (plate for the 2D triangle)"""
    rng = random.Random(8); k = 0
    for g, (dx, dy) in zip("SGF", ((-5, -3), (5, -3), (0, 5))):
        kind = {"S": "poor_fish", "G": "hold_fruit", "F": "sack"}[g]
        for j in range(5):
            x = M_.x + dx + rng.uniform(-1.5, 1.5); y = M_.y + dy + rng.uniform(-1.2, 1.2)
            if j < 2:   # a few in each group keep shaking their heads: nobody trades
                rb = refuser(rng.choice(MALE + FEMALE), FM.TRIBE_OF[g], 1, kind, x, y, facing(x, y, M_.x, M_.y), f0, f1, seed=800 + k)
                Act.ALL[-1] = (rb[0], f0, f1)
            else:
                P(rng.choice(MALE + FEMALE), FM.TRIBE_OF[g], 1, kind, x, y, facing(x, y, M_.x, M_.y), f0, f1, seed=800 + k)
            k += 1
    return dict(light=("day", 20), cams=[
        cam(G(M_.x, M_.y - 2, 22), G(M_.x, M_.y, 0), 30, None, rise=2, orbit=8),
        cam(G(M_.x - 13, M_.y - 13, 5), G(M_.x, M_.y, 1), 35, None, push=0.1),
        cam(G(M_.x + 12, M_.y - 9, 3), G(M_.x - 1, M_.y - 1, 1), 40, 4.0, slide=-2),
        cam(G(M_.x, M_.y - 2, 22), G(M_.x, M_.y, 0), 30, None, orbit=-6),
    ])


def b9(f0, f1):
    """day 8: everyone slows, sits, lies down; the last one falls"""
    rng = random.Random(9); k = 0
    for c, g, n in ((F_ + Vector((0, -2)), "F", 6), (SV + Vector((0, 2)), "S", 5), (GV + Vector((0, -2)), "G", 5)):
        for j in range(n):
            x, y = c.x + rng.uniform(-6, 6), c.y + rng.uniform(-5, 5)
            if g == "F" and math.hypot(x - (F_.x + 0.4), y - (F_.y - 7.2)) < 3.2:   # keep the close-up lane to the last forester clear
                x -= 5.0
            fall = rng.randint(10, max(11, (f1 - f0) - 40))
            S(rng.choice(MALE + FEMALE), FM.TRIBE_OF[g], 0, [(1, "poor", None), (max(2, fall - 18), "poor", None), (fall, "sit", None), (fall + 40, "sit", None), (fall + 70, "collapse", None), (fall + 400, "collapse", None)],
              x, y, rng.uniform(0, 360), f0, f1, seed=900 + k, loop=False); k += 1
    lx, ly = F_.x + 2, F_.y - 6
    S("Bill09", "forester", 0, [(1, "poor", None), (90, "poor", None), (110, "sit", None), (128, "sit", None), (156, "collapse", None), (f1 - f0 + 40, "collapse", None)],
      lx, ly, 30, f0, f1, seed=999, loop=False)
    return dict(light=("golden", 60), cams=[
        cam(G(F_.x - 12, F_.y - 16, 4), G(F_.x, F_.y - 2, 0.6), 35, None, push=0.1),
        cam(G(SV.x - 12, SV.y - 9, 2.2), G(SV.x, SV.y + 2, 0.5), 60, None, slide=1),
        cam(G(lx - 4.6, ly - 3.4, 1.1), G(lx, ly, 0.7), 40, 2.0, push=0.1),
        cam(G(F_.x + 14, F_.y - 26, 18), G(F_.x, F_.y, 0), 28, None, pull=0.15),
    ])


def b10(f0, f1):
    """generation 10, dawn: fisher #24 offers a fish to Moss, who is eating fruit. Moss shakes his head, then takes it anyway"""
    a = (M_.x - 1.5, M_.y - 5.5)
    d = Vector((1.3, 0.5)).normalized(); b = (a[0] + d.x * 0.95, a[1] + d.y * 0.95)     # within arm's reach
    fm = CAST["fisher24"]; mm = CAST["moss"]
    ya, yb = facing(*a, *b), facing(*b, *a)
    gr, rk = V.grip_at, BT.look
    side = (-0.2, -0.12, 0.98)                    # fish hanging at the fisher's side
    give = (-0.1, -0.44, 1.22)                     # fist held out between them (fisher's frame)
    take = (0.1, -0.6, 1.14)                      # Moss's left fist, just under it (Moss's frame)
    # VO: "...Moss does something stupid." (0) / "He's offered a fish. Moss doesn't eat fish." (~130) / "He takes it anyway." (~216)
    fis = S(fm[0], fm[1], 1, [(1, "idle", gr("r", side, "fish")), (104, "idle", gr("r", side, "fish")),
                              (126, "idle", gr("r", give, "fish", lean=6)), (209, "idle", gr("r", give, "fish", lean=6)),
                              (213, "idle", gr("r", give, open_hand=True, lean=6)), (234, "idle", None), (400, "idle", None)],
            a[0], a[1], ya, f0, f1, seed=101, loop=False)
    t = Act.to_local(Act.fist_world(fis[1], "r", f0 + 208), b[0], b[1], yb)
    take = (t[0], t[1], t[2] - 0.08)
    chew = [(1, "eat", None), (8, "eat", None), (20, "eat_low", rk(4)), (32, "eat_low", rk(-3)), (42, "eat", None), (50, "eat", None),
            (62, "eat_low", rk(-4)), (74, "eat_low", rk(3)), (84, "eat", None), (92, "eat", None), (104, "eat_low", None),
            (118, "hold_fruit", None)]
    S(mm[0], mm[1], 1, chew + [(150, "hold_fruit", rk(-28)), (162, "hold_fruit", rk(26)), (174, "hold_fruit", rk(-26)),
                               (186, "hold_fruit", rk(8)), (196, "hold_fruit", None),
                               (205, "hold_fruit", gr("l", take, open_hand=True, lean=10)),
                               (211, "hold_fruit", gr("l", take, "fish", drop=0.08, lean=10)),
                               (232, "hold_fruit", gr("l", (0.22, -0.3, 1.12), "fish", drop=0.08)), (400, "hold_fruit", gr("l", (0.22, -0.3, 1.12), "fish", drop=0.08))],
      b[0], b[1], yb, f0, f1, seed=102, loop=False)
    return dict(light=("dawn", 30), cams=[
        two_shot(a, b, lens=40, push=0.05), ots(a, b), two_shot(a, b, side=-1, dist=3.4, lens=50, slide=0.5),
        medium(b, a, 3.0, h=1.35, tz=1.1, lens=45)])


def medium(a, b, dist=2.4, h=1.5, lens=50, f=2.0, tz=1.35, **mv):
    """medium shot of person a, seen from the side of b at an angle (waist up)"""
    a, b = Vector(a), Vector(b); d = (b - a).normalized(); s = Vector((d.y, -d.x))
    p = a + (d * 0.75 + s * 0.65).normalized() * dist
    return cam(G(p.x, p.y, h), G(a.x, a.y, tz), lens, f, **mv)


def b11(f0, f1):
    """Moss trades the fish to a forester for a sack of grain: he never wanted the fish"""
    a = (F_.x + 12, F_.y - 4)
    d = Vector((1.3, 0.4)).normalized(); b = (a[0] + d.x * 0.95, a[1] + d.y * 0.95)
    mm = CAST["moss"]
    gr, hug, both = V.grip_at, V.hug_at, V.both
    m_side, m_give = (-0.2, -0.12, 0.98), (-0.08, -0.44, 1.22)          # Moss's frame
    f_take = (0.08, -0.6, 1.14)                                         # forester's right fist under Moss's (forester's frame)
    f_fish = (-0.22, -0.15, 1.0)                                        # fish at the forester's side
    s_side, s_out = (0.22, -0.08, 1.02), (0.12, -0.44, 1.26)              # sack hanging from his left fist: at his side / held out
    sack_c = (-0.12, -0.6, 1.26 - V.SACK_R[1] - 0.03)                    # its centre, in Moss's frame
    ya_, yb_ = facing(*a, *b), facing(*b, *a)

    def moss(sack_c):
        return S(mm[0], mm[1], 1, [(1, "idle", gr("r", m_side, "fish")), (14, "idle", gr("r", m_side, "fish")),
                        (26, "idle", gr("r", m_give, "fish", lean=6)), (34, "idle", gr("r", m_give, "fish", lean=6)),
                        (37, "idle", gr("r", m_give, open_hand=True, lean=6)), (54, "idle", None), (70, "idle", None),
                        (86, "idle", hug(sack_c, hold=False, lean=12)), (90, "idle", hug(sack_c, lean=12)),
                        (112, "idle", hug((0.0, -0.32, 1.05))), (400, "idle", hug((0.0, -0.32, 1.05)))],
                 a[0], a[1], ya_, f0, f1, seed=111, loop=False)
    probe = moss(sack_c)
    t = Act.to_local(Act.fist_world(probe[1], "r", f0 + 33), b[0], b[1], yb_)
    f_take = (t[0], t[1], t[2] - 0.08)
    fo = S(CAST["forester93"][0], "forester", 1, [
        (1, "idle", gr("l", s_side, "sack")), (20, "idle", gr("l", s_side, "sack")),
        (28, "idle", both(gr("l", s_side, "sack"), gr("r", f_take, open_hand=True, lean=8))),
        (34, "idle", both(gr("l", s_side, "sack"), gr("r", f_take, "fish", drop=0.08, lean=8))),
        (52, "idle", both(gr("l", s_side, "sack"), gr("r", f_fish, "fish", drop=0.08))),
        (68, "idle", both(gr("l", s_out, "sack", lean=6, tag="out"), gr("r", f_fish, "fish", drop=0.08))),
        (89, "idle", both(gr("l", s_out, "sack", lean=6, tag="out"), gr("r", f_fish, "fish", drop=0.08))),
        (92, "idle", both(gr("l", s_out, open_hand=True, lean=6), gr("r", f_fish, "fish", drop=0.08))),
        (112, "idle", gr("r", f_fish, "fish", drop=0.08)),
        (140, "idle", gr("r", (-0.12, -0.34, 1.2), "fish", drop=0.08)), (400, "idle", gr("r", (-0.12, -0.34, 1.2), "fish", drop=0.08))],
      b[0], b[1], yb_, f0, f1, seed=112, loop=False)
    sc_ = Act.fist_world(fo[1], "l", f0 + 88) - Vector((0, 0, V.SACK_R[1] + 0.03))
    Act.remove_actor(probe[0])
    moss(Act.to_local(sc_, a[0], a[1], ya_))
    W.place(W.sacks_mesh(3, 4, jars=False), (b[0] + 0.9, b[1] + 0.9, W.height(*b)), 0.3, Act.COLL, name="sacks_b11")
    return dict(light=("day", 30), cams=[
        two_shot(a, b, push=0.08), ots(b, a),
        fish_cam(a, b)])


def fish_cam(a, b):
    """'the first money in this world is a fish': the fish hanging from the forester's hand, Moss soft behind"""
    A_, B_ = Vector(a), Vector(b); d = (A_ - B_).normalized(); s = Vector((d.y, -d.x))
    m = B_ + d * 0.34 + s * 0.12                  # where the forester holds the fish up to look at it
    p = m + s * 2.3 + d * 1.0
    return cam(G(p.x, p.y, 1.35), G(m.x, m.y, 1.0), 45, 2.4, push=0.12)


def b12(f0, f1):
    """the problem with fish money: Moss with an armful of fish"""
    mm = CAST["moss"]
    r = WK(mm[0], mm[1], 1, "MM_Walk_Fwd", [(GV.x - 4, GV.y - 16), (GV.x + 4, GV.y - 15)], f0, f1, seed=121, upper=BT.up_carry, basket=True)
    FM.fish_pile(0, 0, 8, f0, f1, rot_from=f0, rot_to=f1, seed=12, radius=0.22, name="basket_fish")
    bf = bpy.data.objects["basket_fish"]
    sc = bpy.context.scene; sc.frame_set(f0)
    bk = [o for o in Act.descendants(r[1]) if o.name.startswith("basket")]
    if bk:
        bb = [bk[0].matrix_world @ Vector(c) for c in bk[0].bound_box]
        top = Vector((sum(v.x for v in bb) / 8, sum(v.y for v in bb) / 8, max(v.z for v in bb) - 0.12))
        bf.parent = bk[0]; bf.matrix_parent_inverse = bk[0].matrix_world.inverted(); bf.location = top
    return dict(light=("day", 40), cams=[cam(G(GV.x, GV.y - 20, 1.0), G(GV.x, GV.y - 16, 1.2), 50, 2.0, follow=(r[0], Vector((2.0, -3.6, 0.3)), 1.3))])


def b13(f0, f1):
    """33 fish rot before he can spend them; Moss sits alone by green fish; nobody survives"""
    x, y = GV.x + 5, GV.y - 4
    mm = CAST["moss"]
    S(mm[0], mm[1], 1, [(1, "sit", None), (90, "sit", None), (150, "collapse", None), (400, "collapse", None)], x, y, 200, f0, f1, seed=131, loop=False, clamp=True)
    fx, fy = x - 0.45, y - 0.55      # in the sunlit patch beside his feet, facing the first camera
    FM.fish_pile(fx, fy, 33, f0, f1, rot_from=f0, rot_to=f0 + 40, seed=13, radius=0.32)
    FM.flies(fx, fy, 0.4, 14, f0, f1, seed=13)
    return dict(light=("golden", -40), cams=[
        cam(G(x - 2.5, y - 2.8, 1.0), G(x - 0.1, y - 0.3, 0.35), 40, 2.4, push=0.1),
        cam(G(GV.x - 10, GV.y - 26, 14), G(GV.x, GV.y, 0), 30, None, pull=0.2)])


def SHORE(back=1.5):
    """a dry spot on the fisher island's shore facing the reef (back = metres inland from the waterline)"""
    c = W.ISL["fisher"][0]; d = (Vector((W.REEF.x, W.REEF.y)) - c).normalized()
    t = 0.0
    while W.height(c.x + d.x * t, c.y + d.y * t) > 0.35:
        t += 0.25
    t -= back
    return c.x + d.x * t, c.y + d.y * t


def b14(f0, f1):
    """across the island a forester we'll call Ash stands at the reef's edge"""
    sx, sy = SHORE()
    am = CAST["ash"]
    dd = (Vector((111, -6)) - Vector((sx, sy))).normalized()
    P(am[0], am[1], 1, "idle", sx, sy, facing(sx, sy, 111, -6), f0, f1, seed=141)   # upright, sure of himself
    for k in range(5):
        FM.one_shell(111 + k * 0.4 - 1, -6 + (k % 2) * 0.5, W.height(111, -6) + 0.06, f0, f1, scale=1.5)
    return dict(light=("day", -20), cams=[
        cam(G(sx - 3.2 * dd.x - 1.2 * dd.y, sy - 3.2 * dd.y + 1.2 * dd.x, 1.6), G(sx + 6 * dd.x, sy + 6 * dd.y, 0.0), 35, 5.0, push=0.08),
        cam(G(sx + 2.6 * dd.x + 0.8 * dd.y, sy + 2.6 * dd.y - 0.8 * dd.x, 1.4), G(sx, sy, 1.5), 60, 2.0, slide=0.6)])


def b15(f0, f1):
    """Ash dives 32 days, 23 shells, starves on top of his pile"""
    am = CAST["ash"]
    rx, ry = 110.0, -3.0
    r = S(am[0], am[1], 1, [(1, "swim", None), (9, "swim_out", None), (16, "swim_in", None), (21, "swim_kick", None), (26, "swim", None), (40, "swim", None)],
          rx, ry, 30, f0, f0 + 120, seed=151, clamp=False)
    r[0].rotation_euler = (math.radians(90), 0, math.radians(30)); Act.lift(r[0], -0.3 - W.height(rx, ry))
    hx, hy = SHORE()
    FM.shell_pile(hx + 0.8, hy + 0.2, f0, f1, grow=(f0 + 40, f0 + 140), seed=15)
    S(am[0], am[1], 1, [(1, "sit", None), (45, "sit", None), (75, "collapse", None), (400, "collapse", None)], hx, hy, 160, f0 + 121, f1, seed=152, loop=False)
    return dict(light=("day", 10), cams=[
        cam(Vector((rx - 3.5, ry - 4.5, 2.4)), Vector((rx, ry, -0.3)), 35, 4.0, slide=1.5),
        cam(Vector((rx + 2.5, ry - 3.0, 0.9)), Vector((rx, ry, -0.2)), 40, 3.0, push=0.1),
        cam(G(hx - 2.6, hy - 2.8, 0.9), G(hx + 0.4, hy, 0.5), 45, 2.2, push=0.1),
        cam(G(hx - 6, hy - 9, 5), G(hx, hy, 0.5), 50, None, pull=0.1)])


def b16(f0, f1):
    """a worthless shell, catching the light"""
    x, y = SHORE(0.2)
    z = W.height(x, y) + 0.02
    FM.hero_cowrie(x, y, z, f0, f1)
    return dict(light=("golden", -150), cams=[cam(Vector((x - 0.42, y - 0.5, z + 0.24)), Vector((x, y, z - 0.01)), 85, 2.8, orbit=25)])


# ====================================================================== PART 2
# ---------------------------------------------------------------- real two-way trades
GOODS = {"fisher": "fish", "gardener": "fruit", "forester": "sack"}


def _hold_side(item, side):
    sx = 1 if side == "l" else -1
    if item in ("fish", "sack"):
        return V.grip_at(side, (sx * 0.2, -0.1, 1.0), item, drop=0.0, tag="side")
    return V.palm_at(side, (sx * 0.17, -0.3, 1.02), up=True, hold=item, tag="side")


def _give(item, side="r", lean=6, hold=True):
    loc = (-0.06, -0.42, 1.24) if item in ("fish", "sack") else (-0.05, -0.47, 1.16)
    if item in ("fish", "sack"):
        return V.grip_at(side, loc, item if hold else None, open_hand=not hold, lean=lean, tag="out")
    return V.palm_at(side, loc, up=True, hold=item if hold else None, lean=lean, tag="out")


def _take(item, loc, side="l", lean=10, hold=True):
    """a hand closing on the partner's item at loc (item point, own frame)"""
    if item == "fish":
        return V.grip_at(side, (loc[0], loc[1], loc[2] - 0.08), "fish" if hold else None, open_hand=not hold, lean=lean, drop=0.08, tag="in")
    if item == "sack":
        return V.grip_at(side, (loc[0], loc[1], loc[2] - 0.07), "sack" if hold else None, open_hand=not hold, lean=lean, drop=0.07, tag="in")
    return V.palm_at(side, loc, up=False, hold=item if hold else None, lean=lean, tag="in")


def _kept(item, side="l"):
    """what someone does with what they just got: a shell is held up in the palm and looked at, goods hang at the side"""
    if item == "shell":
        return V.palm_at(side, (0.12, -0.32, 1.18), up=True, hold="shell", tag="kept")
    return _hold_side(item, side)


def _trader(person, own, got, T1, T2, giver_first, take_loc, x, y, yaw, f0, f1, seed, w):
    """one side of a trade: gives 'own' (right hand) at T1 or T2, receives 'got' (left hand) at the other"""
    both = V.both
    Tg, Tr = (T1, T2) if giver_first else (T2, T1)
    side_r, side_l = _hold_side(own, "r"), None
    steps = []
    def st(fr, *fns):
        fns = [f for f in fns if f]
        steps.append((fr, "idle", both(*fns) if fns else None))
    left_kept = None
    seq_ = []
    # timeline of (frame, right-hand fn, left-hand fn)
    R = [(1, side_r), (Tg - 22, side_r), (Tg - 6, _give(own)), (Tg + 2, _give(own)), (Tg + 6, _give(own, hold=False)), (Tg + 22, None)]
    L = [(1, None), (Tr - 14, None), (Tr - 3, _take(got, take_loc, hold=False)), (Tr + 1, _take(got, take_loc)), (Tr + 20, _kept(got)), (400, _kept(got))]
    frames = sorted(set([f for f, _ in R] + [f for f, _ in L]))
    def at(track, fr):
        cur = None
        for f, fn in track:
            if f <= fr:
                cur = fn
        return cur
    for fr in frames:
        st(fr, at(R, fr), at(L, fr))
    return S(person[0], person[1], w, steps, x, y, yaw, f0, f1, seed=seed, loop=False)


def exchange(A, B, a, b_dir, f0, f1, seed, T1=40, gap=46, gw=1, tw=1, items=None, dist=0.95):
    """A gives his goods to B (A right hand -> B left hand) at T1; then B pays A back at T1+gap.
    items = (what A gives, what B gives); defaults: their tribe's goods / a shell. Returns (a, b) positions."""
    ia, ib = items or (GOODS[A[1]], GOODS[B[1]])
    d = (Vector(b_dir) - Vector(a)).normalized(); b = (a[0] + d.x * dist, a[1] + d.y * dist)
    ya, yb = facing(*a, *b), facing(*b, *a)
    T2 = T1 + gap
    guess_a = (0.06, -(dist - 0.45), 1.16)
    pa = _trader(A, ia, ib, T1, T2, True, guess_a, a[0], a[1], ya, f0, f1, seed, gw)          # probe
    pa_pt = Act.to_local(V.item_point(pa[1], "r", ia) if False else _item_at(pa[1], "r", ia, f0 + T1 - 1), b[0], b[1], yb)
    pb = _trader(B, ib, ia, T1, T2, False, pa_pt, b[0], b[1], yb, f0, f1, seed + 1, tw)
    pb_pt = Act.to_local(_item_at(pb[1], "r", ib, f0 + T2 - 1), a[0], a[1], ya)
    Act.remove_actor(pa[0])
    _trader(A, ia, ib, T1, T2, True, pb_pt, a[0], a[1], ya, f0, f1, seed, gw)
    fill_lights(a, b, f0, f1)
    return a, b


def _item_at(arm, side, kind, frame):
    bpy.context.scene.frame_set(frame); bpy.context.view_layer.update()
    return V.item_point(arm, side, kind)


def fill_lights(a, b, f0, f1, energy=120):
    """soft key + fill on a trading pair so faces and hands read (area lights, never seen by the camera)"""
    A_, B_ = Vector(a), Vector(b); m = (A_ + B_) / 2; d = (B_ - A_).normalized(); s = Vector((d.y, -d.x))
    z = Act.support_z(m.x, m.y)
    for k, (side, e) in enumerate(((1, energy), (-1, energy * 0.6))):
        p = m + s * side * 2.4
        ld = bpy.data.lights.new(f"fill_{k}", "AREA"); ld.energy = e; ld.size = 1.6; ld.color = (1.0, 0.93, 0.82)
        ld.use_shadow = False
        o = bpy.data.objects.new(f"fill_{k}", ld); Act.COLL.objects.link(o)
        o.location = (p.x, p.y, z + 2.3)
        o.rotation_euler = (Vector((m.x, m.y, z + 1.2)) - o.location).to_track_quat("-Z", "Y").to_euler()
        Act.ALL.append((o, f0, f1))


def path_fill(pts, f0, f1, energy=260):
    """soft area lights over a walking path at golden hour so the walkers' faces read"""
    A_, B_ = Vector(pts[0]), Vector(pts[1]); d = (B_ - A_).normalized(); s = Vector((d.y, -d.x))
    for k in range(3):
        m = A_.lerp(B_, (k + 0.5) / 3)
        z = W.height(m.x, m.y)
        ld = bpy.data.lights.new("path_fill", "AREA"); ld.energy = energy; ld.size = 3.0; ld.color = (1.0, 0.9, 0.78); ld.use_shadow = False
        o = bpy.data.objects.new("path_fill", ld); Act.COLL.objects.link(o)
        p = m + s * 3.0
        o.location = (p.x, p.y, z + 3.0)
        o.rotation_euler = (Vector((m.x, m.y, z + 1.1)) - o.location).to_track_quat("-Z", "Y").to_euler()
        Act.ALL.append((o, f0, f1))


def low_fill(c, f0, f1, energy=(90, 45), aim_h=0.45):
    """soft key + fill for something low (a kneeling man and what lies before him)"""
    C = Vector(c); z = Act.support_z(C.x, C.y)
    for k, (dx, dy, h, e) in enumerate(((1.6, -1.4, 1.8, energy[0]), (-1.8, -0.6, 1.4, energy[1]))):
        ld = bpy.data.lights.new(f"low_fill_{k}", "AREA"); ld.energy = e; ld.size = 1.2; ld.color = (1.0, 0.9, 0.78); ld.use_shadow = False
        o = bpy.data.objects.new(f"low_fill_{k}", ld); Act.COLL.objects.link(o)
        o.location = (C.x + dx, C.y + dy, z + h)
        o.rotation_euler = (Vector((C.x, C.y, z + aim_h)) - o.location).to_track_quat("-Z", "Y").to_euler()
        Act.ALL.append((o, f0, f1))


def face_fill(who, toward, f0, f1, energy=(110, 50)):
    """soft key light in front of someone (from the 'toward' side, off to one side), plus a weaker fill from the other"""
    W_ = Vector(who); d = (Vector(toward) - W_).normalized(); s = Vector((d.y, -d.x)); z = Act.support_z(W_.x, W_.y)
    for k, (side, e) in enumerate(((1, energy[0]), (-1, energy[1]))):
        p = W_ + d * 2.0 + s * side * 1.4
        ld = bpy.data.lights.new(f"face_fill_{k}", "AREA"); ld.energy = e; ld.size = 1.2; ld.color = (1.0, 0.92, 0.8); ld.use_shadow = False
        o = bpy.data.objects.new(f"face_fill_{k}", ld); Act.COLL.objects.link(o)
        o.location = (p.x, p.y, z + 2.1)
        o.rotation_euler = (Vector((W_.x, W_.y, z + 1.3)) - o.location).to_track_quat("-Z", "Y").to_euler()
        Act.ALL.append((o, f0, f1))


def b17(f0, f1):
    """generations pass: people carry what they don't eat along the village paths; survivors home at dusk"""
    rng = random.Random(17)
    for k in range(4):
        o = k * 1.9
        WK(rng.choice(MALE), "forester", 1, "MM_Walk_Fwd", [(37 - o, 15.6 - o * 0.33), (24 - o, 11.2 - o * 0.33)], f0, f1, seed=170 + k, upper=BT.up_sack, sack=True)
    for k in range(3):
        o = k * 1.8
        WK(rng.choice(MALE + FEMALE), "fisher", 1, "MM_Walk_Fwd", [(60 - o, 17.2 - o * 0.4), (47 - o, 11.8 - o * 0.4)], f0, f1, seed=176 + k, upper=BT.up_carry, basket=True)
    path_fill([(37, 15.6), (24, 11.2)], f0, f1)
    path_fill([(60, 17.2), (47, 11.8)], f0, f1)
    return dict(light=("golden", 70), cams=[
        cam(G(32, 5.5, 1.4), G(32, 13.5, 1.0), 35, 4.0, slide=2),
        cam(G(33.5, 8.3, 1.3), G(29.5, 12.8, 1.1), 50, 2.8, slide=0.6),
        cam(G(51.4, 19.4, 1.5), G(53.5, 14.5, 1.0), 40, 3.0, push=0.08),
        cam(G(30, -12, 24), G(40, 14, 0), 30, None, slide=-6)])


def b18(f0, f1):
    """Clover takes a shell from a fisher for her fruit; next morning hands it to forester #93 for grain"""
    cm = CAST["clover"]; f22 = CAST["fisher22"]; f93 = CAST["forester93"]
    half = FM.block_cuts(18, want=3)[1][1]          # the last shot starts on "Next morning..."
    # VO: "...a gardener we'll call Clover takes a shell from a fisher." / "Next morning she hands it to a forester. And he gives her grain."
    a, b = exchange(f22, cm, (GV.x - 0.5, GV.y - 17.6), (GV.x + 0.7, GV.y - 17.9), f0, half, 181, T1=34, gap=40, items=("shell", "fruit"))
    c, d = exchange(cm, f93, (F_.x + 11, F_.y - 6), (F_.x + 12.2, F_.y - 5.6), half + 1, f1, 183, T1=26, gap=40, items=("shell", "sack"))
    return dict(light=("golden", 30), light2=(half + 1, "dawn", 30), cams=[
        two_shot(a, b, lens=50, push=0.06), two_shot(a, b, side=-1, dist=3.0, lens=60, slide=0.4),
        two_shot(c, d, side=1, dist=2.8, lens=45, push=0.08)])


def b19(f0, f1):
    """in the whole world, that happened exactly once: pull out to the archipelago at dusk, one light"""
    x, y = F_.x + 11.6, F_.y - 5.8
    l = W.point_light(G(x, y, 2.0), 400, (1.0, 0.75, 0.4), radius=0.3, name="once_light")
    Act.ALL.append((l, f0, f1))
    return dict(light=("dusk", 40), cams=[cam(G(x - 6, y - 8, 4), G(x, y, 1), 35, None, p1=(x - 70, y - 120, 110), aim=(0, 0, -1))])


def b20(f0, f1):
    """montage to generation 60: shells change hands faster, necklaces appear"""
    rng = random.Random(20); cams_ = []
    spots = [(M_.x - 3, M_.y - 2), (M_.x + 2, M_.y + 1), (M_.x - 1, M_.y - 6), (M_.x + 5, M_.y - 3)]
    for i, (x, y) in enumerate(spots):
        tr = "SGF"
        seller = (rng.choice(MALE), FM.TRIBE_OF[tr[i % 3]]); buyer = (rng.choice(MALE + FEMALE), FM.TRIBE_OF[tr[(i + 1) % 3]])
        # the buyer pays a shell, the seller hands over his goods
        a, b = exchange(buyer, seller, (x, y), (x + 1.25, y + 0.3), f0, f1, 200 + i * 2, T1=30 + i * 14, gap=38,
                        gw=2, tw=2 + (i % 2), items=("shell", GOODS[seller[1]]))
        cams_.append(two_shot(a, b, side=1 if i % 2 else -1, lens=50, slide=0.6))
    crowd(8, M_.x, M_.y + 6, 5, f0, f1, "SGF", ("idle", "carry", "eat"), seed=20, wealth=(1, 2))
    return dict(light=("day", 30), cams=cams_)


def b21(f0, f1):
    """the peaceful busy market: everyone pays in shells"""
    rng = random.Random(21)
    for i in range(4):
        x, y = M_.x - 5 + i * 3.2, M_.y - 3 + (i % 2) * 2
        seller = (rng.choice(MALE), FM.TRIBE_OF["SGF"[i % 3]]); buyer = (rng.choice(MALE + FEMALE), FM.TRIBE_OF["SGF"[(i + 2) % 3]])
        exchange(buyer, seller, (x, y), (x + 1.25, y + 0.2), f0, f1, 210 + i * 2, T1=40 + i * 30, gap=40, gw=1, tw=2,
                 items=("shell", GOODS[seller[1]]))
    crowd(10, M_.x, M_.y + 5, 6, f0, f1, "SGF", ("idle", "carry", "eat", "sack"), seed=21, wealth=(1, 2))
    return dict(light=("day", 30), cams=[
        cam(G(M_.x - 12, M_.y - 14, 7), G(M_.x, M_.y, 0.8), 28, None, push=0.1),
        cam(G(M_.x + 6, M_.y - 9, 1.6), G(M_.x - 1, M_.y - 1, 1.2), 50, 2.8, slide=-2),
        cam(G(M_.x - 2, M_.y - 7, 1.3), G(M_.x - 1, M_.y - 2, 1.2), 85, 2.0, slide=1.2),
        cam(G(M_.x, M_.y - 3, 25), G(M_.x, M_.y + 1, 0), 35, None, orbit=10)])


def b22(f0, f1):
    """real cowries: shells laid on a woven mat (the 2D photo overlays this), back to the market"""
    x, y = M_.x + 3.0, M_.y - 4.5
    FM.necklace_on_table(x, y + 1.3, f0, f1, n=22)
    for k in range(9):
        FM.hero_cowrie(x + (k % 3) * 0.11 - 0.11, y + 1.0 + (k // 3) * 0.09, W.height(x, y) + 0.02, f0, f1, scale=0.7)
    return dict(light=("day", -60), cams=[
        cam(G(x - 0.7, y + 0.2, 0.85), G(x, y + 1.15, 0.03), 50, 2.8, slide=0.4),
        cam(G(M_.x - 9, M_.y - 11, 3), G(M_.x, M_.y, 1), 35, None, push=0.06)])


def b23(f0, f1):
    """not one lucky world: plates of the villages at work (the split screen is 2D)"""
    crowd(6, M_.x, M_.y, 5, f0, f1, "SGF", ("idle", "carry", "eat"), seed=23, wealth=(1, 2))
    return dict(light=("day", 20), cams=[
        cam(G(GV.x + 18, GV.y - 22, 16), G(GV.x, GV.y, 0), 28, None, slide=-5),
        cam(G(SV.x - 20, SV.y - 18, 12), G(SV.x, SV.y, 0), 28, None, slide=5),
        cam(G(F_.x + 20, F_.y - 22, 14), G(F_.x, F_.y + 4, 0), 28, None, slide=-5)])


def b24(f0, f1):
    """money that never rots piles up: a string of shells, one more, one more"""
    x, y = F_.x + 4.0, F_.y - 6.0
    FM.necklace_on_table(x, y, f0, f1, n=18, appear=(f0, f1 - 20))
    S("Bill11", "forester", 2, [(1, "kneel", None), (400, "kneel", None)], x, y + 1.35, facing(x, y + 1.35, x, y), f0, f1, seed=241, clamp=True)
    low_fill((x, y + 0.65), f0, f1)
    return dict(light=("golden", 20), cams=[
        cam(G(x + 0.6, y - 0.8, 0.9), G(x, y, 0.05), 50, 2.0, push=0.15),
        cam(G(x - 1.2, y - 1.6, 1.1), G(x, y + 0.6, 0.6), 35, 2.8, orbit=-10)])


# ====================================================================== PART 3
def b25(f0, f1):
    """bargaining (the hungry pay more, sellers hold back), a funeral, the child moves in"""
    a, b = (M_.x + 3.8, M_.y + 1.0), (M_.x + 5.0, M_.y + 1.4)
    trade(("Bill03", "fisher"), ("Bill02", "forester"), "poor_fish", "rich", a, b, f0, f1, 251, gw=0, tw=2)
    h = obj("longhouse_5"); dh = hdepth(h) / 2; fp = HL(h, 2.0, -dh - 4.5)
    FM.mound(fp.x, fp.y, f0, f1)
    for k in range(4):
        aa = k / 4 * 6.28
        x, y = fp.x + math.cos(aa) * 1.9, fp.y + math.sin(aa) * 1.5
        P(random.Random(k).choice(MALE + FEMALE), "forester", 1, "kneel" if k % 2 else "poor", x, y, facing(x, y, fp.x, fp.y), f0, f1, seed=255 + k)
    dp = HL(h, 0.0, -dh - 0.6)
    WK("Bill09", "forester", 1, "MM_Walk_Fwd", [tuple(HL(h, -3.0, -dh - 5.0)), tuple(dp)], f0, f1, seed=259, size=0.72)
    c1 = HL(h, -2.5, -dh - 9.5); c2 = HL(h, 3.5, -dh - 7.0)
    return dict(light=("day", 30), cams=[
        two_shot(a, b, lens=60, push=0.06), ots(a, b),
        cam(G(c1.x, c1.y, 2.2), G(fp.x, fp.y, 0.4), 35, 3.0, push=0.08),
        cam(G(c2.x, c2.y, 1.2), G(*HL(h, -1.0, -dh - 2.5), 1.0), 40, 2.8, slide=1)])


def b26(f0, f1):
    """house 74: over 200 shells; walks slow and upright, neighbours look up"""
    h = obj("longhouse_0"); p = front(h, 3.0)
    hm = CAST["h74"]
    r = WK(hm[0], hm[1], 3, "MM_Walk_Fwd", [(p.x, p.y), (p.x + 6, p.y - 1)], f0, f1, seed=261, upper=_up_rich, slow=1.25)
    for k in range(4):
        x, y = p.x + 2 + k * 1.4, p.y - 3.0 - (k % 2)
        P(random.Random(k + 3).choice(MALE + FEMALE), random.Random(k).choice(["fisher", "gardener"]), 0, "poor", x, y, facing(x, y, p.x + 3, p.y), f0, f1, seed=262 + k)
    return dict(light=("golden", 20), cams=[
        cam(G(p.x + 2, p.y - 2.0, 0.5), G(p.x + 1.5, p.y, 1.7), 28, 2.4, follow=(r[0], Vector((3.4, -1.8, 0.35)), 1.6)),
        cam(G(p.x + 6, p.y - 6, 1.5), G(p.x + 3, p.y - 1, 1.3), 60, 2.4, follow=(r[0], Vector((3.0, -3.6, 0.3)), 1.4))])


def _up_rich(arm, F):
    import ue_villager2 as V
    V.spine_bend(arm, -8, F); V.head_tilt(arm, -10, F)
    for s, sx in (("l", 1), ("r", -1)):
        hip = V.head_w(arm, f"thigh_{s}") + Vector(F @ Vector((sx * 0.1, 0.0, 0.1)))
        V.fist(arm, s, 0.9); V.place_hand(arm, s, hip, F @ Vector((sx * 1, 0.4, 0)))


def b27(f0, f1):
    """a generation later house 74 has fallen to 38th; another house rises (fly back across the islands)"""
    h = obj("longhouse_0"); p = front(h, 3.0)
    for k, m in enumerate(("Bill11", "BillW02", "Bill09")):
        WK(m, "forester", 0 if k else 1, "MM_Walk_Fwd", [(p.x + k * 0.8, p.y - k), (p.x + 5 + k * 0.8, p.y - 1 - k)], f0, f1, seed=271 + k, upper=V_hang, lean=6, head=10, slow=1.4)
    h2 = obj("longhouse_3"); p2 = front(h2, 2.5)
    P("Bill08", "forester", 3, "rich", p2.x, p2.y, facing(p2.x, p2.y, p2.x, p2.y - 5), f0, f1, seed=275)
    return dict(light=("day", 30), cams=[
        cam(G(p.x + 4, p.y - 5, 1.4), G(p.x + 2, p.y - 0.5, 1.1), 50, 2.4, slide=1),
        cam(G(p2.x - 1.5, p2.y - 3.2, 1.0), G(p2.x, p2.y, 1.5), 50, 2.0, push=0.08),
        cam(G(F_.x, F_.y - 20, 12), G(F_.x, F_.y + 5, 0), 28, None, p1=(60, -60, 90), aim=(25, 20, 0))])


def b28(f0, f1):
    """it is a whole village: the foresters hold more than half the shells"""
    out = []
    for i, name in enumerate(("chief_house", "longhouse_2", "longhouse_3", "longhouse_4")):
        h = obj(name); p = front(h, 1.8 if name == "chief_house" else 2.0)
        P(["Bill05", "Bill08", "Bill11", "Bill02"][i], "forester", 3, "rich", p.x, p.y, math.degrees(h.rotation_euler.z) + (0 if name == "chief_house" else 0), f0, f1, seed=280 + i)
        d = Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))
        cp = Vector((p.x, p.y)) + d.normalized() * 3.2
        face_fill((p.x, p.y), (cp.x, cp.y), f0, f1)
        out.append(cam(G(cp.x, cp.y, 0.8), G(p.x, p.y, 1.5), 45, 2.2, push=0.06))
    out.insert(0, cam(G(F_.x + 4, F_.y - 30, 20), G(F_.x, F_.y + 4, 0), 30, None, push=0.1))
    return dict(light=("day", 25), cams=out)


def b29(f0, f1):
    """a thin man looks at his rich neighbour's shells"""
    h = obj("longhouse_2"); p = front(h, 2.0)
    P("Bill08", "forester", 3, "rich", p.x, p.y, math.degrees(h.rotation_euler.z), f0, f1, seed=290)
    face_fill((p.x, p.y), (p.x, p.y) if False else tuple(Vector((p.x, p.y)) + (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized() * 3), f0, f1)
    q = Vector((p.x, p.y)) + (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized() * 4.5 + Vector((2, 0))
    P("Bill03", "fisher", 0, "poor", q.x, q.y, facing(q.x, q.y, p.x, p.y), f0, f1, seed=291)
    return dict(light=("golden", 30), cams=[ots((q.x, q.y), (p.x, p.y), lens=70, push=0.05)])


def _locked(look_deg):
    """kneeling in the stocks: both wrists through the plank either side of the neck, hands hanging out in front"""
    def f(arm, F):
        V.head_tilt(arm, 0, F)
        BT.look(look_deg)(arm, F)
        nk = V.head_w(arm, "neck_01")
        for sd, sx in (("l", 1), ("r", -1)):
            V.place_hand(arm, sd, nk + F @ Vector((sx * 0.31, -0.09, -0.03)), F @ Vector((sx * 1.0, 0.5, -0.4)))
            V.palm_to(arm, sd, F @ Vector((0, 0, -1))); V.fist(arm, sd, 0.45)
    return f


def b30(f0, f1):
    """theft: a thief sneaks to a rich porch, is seen and chased across the open ground; then thieves in the stocks"""
    h = obj("longhouse_2"); dh = hdepth(h) / 2
    cuts = FM.block_cuts(30, want=4)
    c2, c3 = cuts[1][0], cuts[2][0]
    stash = HL(h, 0.9, -dh - 0.7)
    FM.shell_pile(stash.x, stash.y, f0, f1, seed=30)
    a0, a1 = HL(h, 6.0, -dh - 3.0), HL(h, 1.4, -dh - 1.5)
    r1 = WK("Bill04", "fisher", 0, "MM_Walk_Fwd", [tuple(a0), tuple(a1)], f0, c2 - 1, seed=301, upper=BT.up_sneak, crouch=0.16, lean=26, head=-22, slow=1.6)
    # "...pays five shells and loses five days of work": seen, he bolts straight out across the yard, the owner after him
    b0, b1 = HL(h, 1.2, -dh - 2.0), HL(h, 3.4, -dh - 15.0)
    r2 = WK("Bill04", "fisher", 0, "MM_Run_Fwd", [tuple(b0), tuple(b1)], c2, c3 - 1, seed=301)
    rc = WK("Bill11", "forester", 2, "MM_Run_Fwd", [tuple(HL(h, 0.2, -dh - 0.8)), tuple(HL(h, 2.6, -dh - 13.6))], c2 + 10, c3 - 1, seed=302)
    d = (b1 - b0).normalized(); sd = Vector((d.y, -d.x))
    # "over a hundred and thirty attempts": a row of thieves in the stocks
    sx, sy = F_.x - 3, F_.y - 5
    thieves = []
    for k, m in enumerate(("Bill04", "Bill12", "Bill03")):
        x = sx + k * 1.7
        r = S(m, "fisher" if k != 1 else "gardener", 0, [(1, "kneel", _locked(10 - k * 12)), (400, "kneel", _locked(10 - k * 12))], x, sy, 160, c3, f1, seed=305 + k, clamp=True)
        FM.stocks(r[1], c3, f1)
        thieves.append(x)
    face = Vector((math.sin(math.radians(160)), -math.cos(math.radians(160))))
    low_fill((sx + 1.7, sy), c3, f1, energy=(70, 35), aim_h=0.9)
    return dict(light=("day", 40), cams=[
        cam(G(*HL(h, 2, -dh - 6), 0.8), G(*a1, 1.0), 35, 2.8, follow=(r1[0], Vector((d.x * 3.6 + sd.x * 1.2, d.y * 3.6 + sd.y * 1.2, 0.6)), 0.9)),
        cam(G(*(b0 + sd * 5), 1.2), G(*b0, 1.0), 35, 4.0, follow=(r2[0], Vector((sd.x * 5.0 - d.x * 0.8, sd.y * 5.0 - d.y * 0.8, 1.2)), 1.0)),
        cam(G(sx + 1.7 + face.x * 5.5, sy + face.y * 5.5, 1.4), G(sx + 1.7, sy, 0.9), 35, 4.0, slide=0.8),
        cam(G(sx + face.x * 2.4 + 0.5, sy + face.y * 2.4, 1.0), G(sx, sy, 0.9), 50, 2.0, push=0.12)])


def b31(f0, f1):
    """evolution took notice: thieves fade out over the generations (night, empty lanes)"""
    h = obj("longhouse_4"); p = front(h, 3)
    WK("Bill12", "fisher", 0, "MM_Walk_Fwd", [(p.x - 6, p.y - 4), (p.x, p.y)], f0, f0 + (f1 - f0) // 2, seed=311, upper=BT.up_sneak, crouch=0.16, lean=26, head=-22, slow=1.6)
    return dict(light=("night", 0), cams=[cam(G(p.x - 1, p.y - 7, 3), G(p.x - 3, p.y - 1, 0.8), 30, None, push=0.06)])


def _yawn(arm, F):
    """head thrown back, the free hand over the open mouth"""
    V.spine_bend(arm, -11, F); V.head_tilt(arm, -36, F)
    mouth = V.head_w(arm, "head") + F @ Vector((0, -0.13, -0.03))
    V.place_hand(arm, "l", mouth + F @ Vector((0.01, -0.05, 0.0)), F @ Vector((1, 0.3, -1)))
    V.palm_to(arm, "l", F @ Vector((0, 1, 0.2))); V.fist(arm, "l", 0.35)


def _doze(deep):
    def f(arm, F):
        V.spine_bend(arm, 10 * deep, F); V.head_tilt(arm, 44 * deep, F)
    return f


def _swat(side_x):
    """the free hand swiped through the air in front of the face"""
    def f(arm, F):
        face = V.head_w(arm, "head") + F @ Vector((0, -0.25, -0.02))
        V.place_hand(arm, "l", face + F @ Vector((side_x, -0.05, 0.0)), F @ Vector((1, 0.4, -0.6)))
        V.palm_to(arm, "l", F @ Vector((-1 if side_x > 0 else 1, 0, 0))); V.fist(arm, "l", 0.15)
        V.head_tilt(arm, -6, F)
    return f


def b32(f0, f1):
    """the rich pay the hungry to stand guard: a line of guards doing nothing - one yawns, one dozes off, one swats flies"""
    ch = obj("chief_house"); dh = hdepth(ch) / 2
    cuts = FM.block_cuts(32, want=3)
    L = lambda f: f - f0 + 1                          # global frame -> sequence frame
    xs = [-4.4, -2.2, 0.0, 2.2, 4.4]
    spots = [HL(ch, x, -dh - 6.2) for x in xs]        # out in the yard, clear of the deep porch and its posts
    yaw = facing(spots[2].x, spots[2].y, *HL(ch, 0, -dh - 16))
    look = lambda a, b, k: [(1, "guard", None), (a, "guard", BT.look(k)), (b, "guard", BT.look(-k * 0.6)), (b + 70, "guard", None),
                            (b + 130, "guard", BT.look(k * 0.8)), (b + 200, "guard", None), (400, "guard", None)]
    P("Bill03", "fisher", 0, "guard", spots[0].x, spots[0].y, yaw, f0, f1, seed=321)
    S("Bill04", "fisher", 0, look(40, 110, 30), spots[4].x, spots[4].y, yaw, f0, f1, seed=325, loop=False)
    # yawner: one big yawn in the second shot, a small one in the first
    y0 = L(cuts[1][0]) + 14
    S("Bill12", "gardener", 0, [(1, "guard", None), (40, "guard", None), (58, "guard", _yawn), (84, "guard", _yawn), (100, "guard", None),
                                (y0, "guard", None), (y0 + 16, "guard", _yawn), (y0 + 50, "guard", _yawn), (y0 + 66, "guard", None), (400, "guard", None)],
      spots[1].x, spots[1].y, yaw, f0, f1, seed=322, loop=False)
    # dozer: head sinks... sinks... jerks up
    st = [(1, "guard", None)]
    for t0 in range(12, 400, 76):
        st += [(t0, "guard", None), (t0 + 46, "guard", _doze(1.0)), (t0 + 58, "guard", _doze(1.1)), (t0 + 62, "guard", _doze(-0.25)), (t0 + 70, "guard", None)]
    S("Bill01", "fisher", 0, st, spots[2].x, spots[2].y, yaw, f0, f1, seed=323, loop=False)
    # swatter: quick swipes at the flies round his head
    st = [(1, "guard", None)]
    for t0 in range(20, 400, 34):
        st += [(t0, "guard", _swat(0.26)), (t0 + 3, "guard", _swat(-0.22)), (t0 + 8, "guard", _swat(-0.18)), (t0 + 16, "guard", None)]
    S("Bill09", "gardener", 0, st, spots[3].x, spots[3].y, yaw, f0, f1, seed=324, loop=False)
    hz = Act.support_z(spots[3].x, spots[3].y)
    FM.flies(spots[3].x, spots[3].y, 1.75, 8, f0, f1, spread=0.35, seed=32)
    face_fill((spots[2].x, spots[2].y), tuple(HL(ch, 0, -dh - 14)), f0, f1, energy=(160, 70))
    front_d = (HL(ch, 0, -dh - 14) - HL(ch, 0, -dh)).normalized(); side_d = Vector((front_d.y, -front_d.x))
    def at(i, dist, h, lat=0.0):
        p = spots[i] + front_d * dist + side_d * lat
        return G(p.x, p.y, h)
    mid12 = (spots[1] + spots[2]) / 2
    return dict(light=("day", -30), cams=[
        cam(at(2, 9.5, 1.8, 3.0), G(spots[2].x, spots[2].y, 1.2), 35, 4.0, push=0.07),
        cam(G(*(mid12 + front_d * 4.4 + side_d * 0.8), 1.5), G(mid12.x, mid12.y, 1.35), 45, 2.8, slide=0.4),
        cam(at(3, 2.3, 1.65, 0.5), G(spots[3].x, spots[3].y, 1.6), 70, 2.0, push=0.05)])


def lean_torches(h, f0, f1):
    """two unlit torches leaning on a hut wall beside the door"""
    r = 2.45
    for x, t in ((0.95, -0.2), (1.25, -0.28)):
        p = HL(h, x, -r - 0.25)
        FM.unlit_torch(p.x, p.y, 0, h.rotation_euler.z, t, f0, f1)
    return HL(h, 1.1, -r - 0.1)


def b33(f0, f1):
    """dusk in the poor quarter: unlit torches leaning against the huts"""
    out = []
    for k, n in enumerate(("roundhouse_0", "roundhouse_2", "roundhouse_4")):
        h = obj(n)
        p = lean_torches(h, f0, f1)
        low_fill((p.x, p.y), f0, f1, energy=(60, 25), aim_h=0.9)
        c = HL(h, 2.8 - k * 1.4, -2.4 - 3.6)
        out.append(cam(G(c.x, c.y, 1.0), G(p.x, p.y, 0.9), 50, 2.2, push=0.12))
    out.insert(0, cam(G(GV.x - 14, GV.y - 16, 6), G(GV.x, GV.y, 1), 30, None, push=0.08))
    return dict(light=("dusk", 20), cams=out)


# ====================================================================== PART 4
def b34(f0, f1):
    """revolt rule: everyone has a breaking point (night, the poor sit round a fire)"""
    rng = random.Random(34)
    cuts = FM.block_cuts(34, want=4)
    L = lambda f: f - f0 + 1
    c = Vector((SV.x - 1.5, SV.y + 4.0))
    pts = []
    for k in range(9):
        a = k / 9 * 6.28; x, y = c.x + math.cos(a) * 3.6, c.y + math.sin(a) * 3.0
        pts.append((x, y))
        yaw = facing(x, y, c.x, c.y)
        if k == 0:      # "some will rise alone": he gets up on his own
            S("Bill03", "fisher", 0, [(1, "sit", None), (L(cuts[1][0]) + 30, "sit", None), (L(cuts[1][0]) + 52, "idle", None),
                                      (L(cuts[1][0]) + 64, "idle", BT.look(-20)), (400, "idle", BT.look(-20))], x, y, yaw, f0, f1, seed=340, loop=False)
        elif k == 3:    # "only if half the village already has": she looks round at the others
            t = L(cuts[2][0])
            S("BillW02", "gardener", 0, [(1, "sit", None), (t + 6, "sit", None), (t + 20, "sit", BT.look(-40)), (t + 38, "sit", BT.look(-40)),
                                         (t + 52, "sit", BT.look(38)), (t + 66, "sit", BT.look(38)), (t + 80, "sit", None), (400, "sit", None)],
              x, y, yaw, f0, f1, seed=343, loop=False)
        else:
            P(rng.choice(MALE + FEMALE), rng.choice(["fisher", "fisher", "gardener"]), 0, "sit" if k % 3 else "poor", x, y, yaw, f0, f1, seed=340 + k)
    low_fill((c.x, c.y), f0, f1, energy=(140, 70), aim_h=0.7)
    p0, p3, p5 = Vector(pts[0]), Vector(pts[3]), Vector(pts[5])
    def near(p, dist, h, lens, f, tz=0.9, **mv):
        d = (p - c).normalized()
        q = p + d * -0.2 + Vector((-d.y, d.x)) * 0.4
        cp = c + (p - c) * 0.15 + Vector((-d.y, d.x)) * 0.8
        cp = p + (cp - p).normalized() * dist
        return cam(G(cp.x, cp.y, h), G(p.x, p.y, tz), lens, f, **mv)
    return dict(light=("night", 0), cams=[
        cam(G(c.x - 5, c.y + 10, 5), G(c.x, c.y, 0.5), 30, None, push=0.1),
        near(p0, 3.2, 1.0, 40, 2.4, tz=1.1, push=0.08),
        near(p3, 2.4, 0.9, 50, 2.0, tz=0.8, slide=0.3),
        near(p5, 2.0, 0.8, 60, 2.0, tz=0.9, push=0.12)])


def b35(f0, f1):
    """only the poor can join, only against someone with six times the average; the bigger the crowd the better their odds;
    lose and they pay for it"""
    ch = obj("chief_house"); dh = hdepth(ch) / 2
    cuts = FM.block_cuts(35, want=4)
    porch = HL(ch, 0, -dh - 1.2)
    fwd = (HL(ch, 0, -dh - 10) - HL(ch, 0, -dh)).normalized(); sd = Vector((fwd.y, -fwd.x))
    yaw_out = facing(porch.x, porch.y, *(porch + fwd * 5))
    S("Bill05", "forester", 3, [(1, "rich", None), (400, "rich", None)], porch.x, porch.y, yaw_out, f0, f1, seed=350, loop=False)
    for k, lat in enumerate((-2.4, 2.4)):
        g = porch + sd * lat + fwd * 0.6
        P(["Bill11", "Bill02"][k], "forester", 0, "guard", g.x, g.y, yaw_out, f0, f1, seed=351 + k)
    cc = porch + fwd * 11
    crowd(8, cc.x, cc.y, 3.0, f0, f1, "SSG", ("poor", "idle"), face=(porch.x, porch.y), seed=35, wealth=0)
    # "the bigger the crowd...": more of the poor walk in to join
    rng = random.Random(352)
    for k in range(7):
        side = 1 if k % 2 else -1
        start = cc + sd * side * rng.uniform(11, 15) + fwd * rng.uniform(-2, 4)
        end = cc + sd * side * rng.uniform(3.2, 4.6) + fwd * rng.uniform(-1.5, 1.5)
        WK(rng.choice(MALE + FEMALE), rng.choice(["fisher", "gardener"]), 0, "MM_Walk_Fwd", [tuple(start), tuple(end)],
           cuts[1][1] - 30 + k * 6, f1, seed=353 + k, end_kind="poor")
    face_fill(tuple(porch), tuple(porch + fwd * 6), f0, f1, energy=(130, 60))
    low_fill(tuple(cc), f0, f1, energy=(160, 80), aim_h=1.1)
    # "lose, and they pay for it": a rebel in the stocks
    sx, sy = GV.x + 3, GV.y - 15          # well away from the crowd in the chief's yard
    r = S("Bill12", "gardener", 0, [(1, "kneel", _locked(-8)), (400, "kneel", _locked(-8))], sx, sy, 160, cuts[3][0], f1, seed=359, clamp=True)
    FM.stocks(r[1], cuts[3][0], f1)
    low_fill((sx, sy), cuts[3][0], f1, energy=(110, 40), aim_h=1.0)
    face = Vector((math.sin(math.radians(160)), -math.cos(math.radians(160))))
    behind = cc + fwd * 4.5 + sd * 1.2
    return dict(light=("night", 0), cams=[
        cam(G(behind.x, behind.y, 1.6), G(porch.x, porch.y, 1.4), 40, 5.0, push=0.06),
        cam(G(*(porch + fwd * 4.0 + sd * 1.0), 1.5), G(porch.x, porch.y, 1.5), 50, 2.4, slide=0.4),
        cam(G(*(cc + fwd * 9 - sd * 7), 4.5), G(cc.x, cc.y, 0.8), 30, None, slide=1.2),
        cam(G(sx + face.x * 2.6 + 0.6, sy + face.y * 2.6, 1.0), G(sx, sy, 0.9), 50, 2.0, push=0.1)])


def b36(f0, f1):
    """for eighteen generations nothing happens"""
    return dict(light=("night", 0), cams=[cam(G(F_.x - 25, F_.y - 30, 14), G(F_.x, F_.y + 5, 0), 30, None, slide=-3)])


def b37(f0, f1):
    """generation 218, day 36: one fisher with one shell stands up (on the line); then others rise, torches spread"""
    rng = random.Random(37)
    cuts = FM.block_cuts(37, want=2)
    up = cuts[1][0] - f0 + 1 + 16        # "A fisher with one single shell stands up."
    f8 = CAST["fisher8"]
    c = Vector((SV.x - 1.5, SV.y + 4.0))
    S(f8[0], f8[1], 0, [(1, "sit", None), (up, "sit", None), (up + 22, "idle", None), (up + 40, "torch", None), (400, "torch", None)], c.x, c.y, 200, f0, f1, seed=371, loop=False)
    for k in range(14):
        a = rng.uniform(0, 6.28); r = rng.uniform(2.2, 5.5)
        x, y = c.x + math.cos(a) * r, c.y + math.sin(a) * r * 0.8
        st = up + 40 + k * 6
        rr = S(rng.choice(MALE + FEMALE), rng.choice(["fisher", "fisher", "gardener", "gardener", "forester"]), 0,
               [(1, "sit", None), (st, "sit", None), (st + 20, "torch", None), (400, "torch", None)], x, y, rng.uniform(0, 360), f0, f1, seed=372 + k, loop=False)
        if st + 20 < f1 - f0:
            FM.torch_light_for(rr[1], f0 + st + 20, f1)
    low_fill((c.x, c.y), f0, f1, energy=(120, 50), aim_h=0.8)
    return dict(light=("night", 0), cams=[
        cam(G(c.x - 4.5, c.y + 8.0, 2.2), G(c.x, c.y, 0.7), 35, 3.5, slide=-1),
        cam(G(c.x - 1.0, c.y + 3.2, 0.6), G(c.x, c.y, 1.1), 40, 2.0, push=0.1)])


def b38(f0, f1):
    """35 people against one forester with 67 shells and no guards; they win"""
    h = obj("longhouse_1"); p = front(h, 2.0)
    cuts = FM.block_cuts(38, want=3)
    win = cuts[1][0] - f0 + 1
    fm = CAST["f91"]
    S(fm[0], fm[1], 3, [(1, "rich", None), (win + 6, "rich", BT.look(-15)), (win + 26, "poor", None), (400, "poor", None)], p.x, p.y, math.degrees(h.rotation_euler.z), f0, f1, seed=381, loop=False)
    d = (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized(); sd = Vector((d.y, -d.x))
    c = Vector((p.x, p.y)) + d * 7
    rs = crowd(35, c.x, c.y, 5.5, f0, f1, "SSGGF", ("torch", "rally", "cheer"), face=(p.x, p.y), seed=38, wealth=0)
    for r in rs[::3]:
        FM.torch_light_for(r[1], f0, f1)
    face_fill((p.x, p.y), tuple(c), f0, f1, energy=(120, 50))
    return dict(light=("night", 0), cams=[
        cam(G(*(c + d * 7.5 + sd * 2.0), 2.4), G(p.x, p.y, 1.4), 28, None, push=0.08),
        cam(G(*(Vector((p.x, p.y)) - d * 1.4 + sd * 1.1), 1.75), G(c.x, c.y, 1.4), 32, 4.0, push=0.08),       # "They win.": over his shoulder
        cam(G(p.x + d.x * 3.0 + d.y * 1.2, p.y + d.y * 3.0 - d.x * 1.2, 1.4), G(p.x, p.y, 1.3), 50, 2.0, push=0.05)])


def b39(f0, f1):
    """the morning after: each rebel holds a few shells, they look at each other"""
    a, b, c = (SV.x - 2.5, SV.y + 4.0), (SV.x - 1.2, SV.y + 4.5), (SV.x - 1.9, SV.y + 5.4)
    for k, (p, q) in enumerate(((a, b), (b, c), (c, a))):
        P(["Bill03", "BillW02", "Bill12"][k], ["fisher", "gardener", "fisher"][k], 1, "receive", p[0], p[1], facing(*p, *q), f0, f1, seed=391 + k)
    return dict(light=("dawn", 30), cams=[cam(G(SV.x - 4.5, SV.y + 9.5, 1.4), G(SV.x - 1.9, SV.y + 4.6, 1.2), 50, 2.4, push=0.08)])


def b40(f0, f1):
    """the toppled forester trades calmly again: ends that life with 43 shells, seventh richest"""
    fm = CAST["f91"]
    a, b = exchange(("Bill12", "fisher"), fm, (M_.x + 4.7, M_.y + 2.6), (M_.x + 3.5, M_.y + 2.3), f0, f1, 401, T1=30, gap=36,
                    gw=1, tw=3, items=("shell", "sack"))
    return dict(light=("day", 30), cams=[two_shot(a, b, side=-1, lens=45, push=0.06), medium(b, a, 2.6, h=1.55, tz=1.4, lens=55, push=0.06)])


def b41(f0, f1):
    """the Oakes (VO: 'Next door, a forester family we'll call the Oakes.' / 'Seven rebels come for them.' /
    'They lose, and losers pay half their shells to the family they attacked.' / 'The Oakes end that life as the richest family in the world.')"""
    h = obj("longhouse_3"); p = front(h, 2.0); dh = hdepth(h) / 2
    cuts = FM.block_cuts(41, want=4)
    L = lambda f: f - f0 + 1
    om = CAST["oakes"]
    yaw_h = math.degrees(h.rotation_euler.z)
    d = (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized(); s = Vector((d.y, -d.x))
    P(om[0], om[1], 3, "rich", p.x, p.y, yaw_h, f0, f1, seed=411)
    wife = Vector((p.x, p.y)) + s * 1.1 - d * 0.3
    P("BillW03", "forester", 3, "idle", wife.x, wife.y, yaw_h, f0, f1, seed=416)
    for k, sx in enumerate((-1.8, 2.6, -3.2, 4.0)):
        g = Vector((p.x, p.y)) + d * 1.6 + s * sx
        P(["Bill11", "Bill02", "Bill05", "Bill09"][k], "forester", 0, "guard", g.x, g.y, yaw_h, f0, f1, seed=412 + k)
    # the seven come up with torches (shot 2), are beaten back and pay: they drop shells at the Oakes' feet and go (shot 3)
    arrive = cuts[2][0]
    rng = random.Random(41)
    pile = Vector((p.x, p.y)) + d * 2.6
    FM.shell_pile(pile.x, pile.y, arrive + 20, f1, seed=41)
    for k in range(7):
        st = Vector((p.x, p.y)) + d * 13 + s * (k - 3) * 1.3
        en = Vector((p.x, p.y)) + d * 4.6 + s * (k - 3) * 0.95
        m = rng.choice(MALE); tribe = "fisher" if k % 2 else "gardener"
        r = WK(m, tribe, 0, "MM_Walk_Fwd", [tuple(st), tuple(en)], cuts[1][0] - 40, arrive - 1, seed=420 + k, upper=BT.up_torch, prop_kind="torch", end_kind="torch")
        FM.torch_light_for(r[1], cuts[1][0] - 40, arrive - 1)
        yaw_back = facing(en.x, en.y, p.x, p.y)
        S(m, tribe, 0, [(1, "torch", None), (18, "offer", None), (34, "poor", None), (400, "poor", None)], en.x, en.y, yaw_back, arrive, arrive + 59, seed=420 + k, loop=False)
        WK(m, tribe, 0, "MM_Walk_Fwd", [tuple(en), tuple(st + d * 4)], arrive + 60, f1, seed=420 + k, upper=V_hang, lean=8, head=12)
    face_fill((p.x, p.y), tuple(Vector((p.x, p.y)) + d * 6), f0, f1, energy=(160, 70))
    low_fill(tuple(Vector((p.x, p.y)) + d * 4.6), cuts[1][0] - 40, f1, energy=(120, 50), aim_h=1.1)
    return dict(light=("night", 0), cams=[
        cam(G(*HL(h, 6.5, -dh - 9.0), 1.6), G(*HL(h, 0.4, -dh - 2.0), 1.6), 32, 3.0, slide=-1.0),
        cam(G(*HL(h, -2.0, -dh - 17.0), 1.0), G(*HL(h, 0, -dh - 9.0), 1.3), 35, 3.0, push=0.08),
        cam(G(*HL(h, 8.5, -dh - 4.0), 1.5), G(*HL(h, 0.0, -dh - 3.6), 1.0), 32, 3.5, slide=0.5),
        cam(G(*HL(h, 1.2, -dh - 5.2), 1.5), G(*HL(h, 0, -dh - 2.0), 1.5), 50, 2.2, push=0.08)])


def b42(f0, f1):
    """next generation six more try: same result"""
    h = obj("longhouse_3"); p = front(h, 2.0)
    d = (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized(); s = Vector((d.y, -d.x))
    rng = random.Random(42)
    for k in range(6):
        st = Vector((p.x, p.y)) + d * 4.5 + s * (k - 2.5) * 1.0
        WK(rng.choice(MALE), "fisher", 0, "MM_Run_Fwd", [tuple(st), tuple(st + d * 12)], f0, f1, seed=430 + k)
    P(CAST["oakes"][0], "forester", 3, "rich", p.x, p.y, math.degrees(h.rotation_euler.z), f0, f1, seed=411)
    low_fill(tuple(Vector((p.x, p.y)) + d * 7), f0, f1, energy=(180, 80), aim_h=1.1)
    return dict(light=("night", 0), cams=[cam(G(p.x - d.x * 0.5 + s.x * 2, p.y - d.y * 0.5 + s.y * 2, 1.6), G(p.x + d.x * 8, p.y + d.y * 8, 1), 28, 4.0, pull=0.05)])


def b43(f0, f1):
    """then five fishers. Just five. Up the slope to the Oakes' door"""
    h = obj("longhouse_3"); p = front(h, 1.0)
    d = (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized(); s = Vector((d.y, -d.x))
    for k in range(5):
        st = Vector((p.x, p.y)) + d * 13 + s * (k - 2) * 1.1
        en = Vector((p.x, p.y)) + d * 3.0 + s * (k - 2) * 0.9
        r = WK(["Bill03", "Bill12", "Bill01", "Bill04", "Bill09"][k], "fisher", 0, "MM_Walk_Fwd", [tuple(st), tuple(en)], f0, f1 + 40, seed=440 + k, upper=BT.up_torch, prop_kind="torch")
        FM.torch_light_for(r[1], f0, f1 + 40)
    low_fill(tuple(Vector((p.x, p.y)) + d * 9), f0, f1, energy=(160, 70), aim_h=1.2)
    return dict(light=("night", 0), cams=[
        cam(G(p.x + d.x * 15 + s.x * 2, p.y + d.y * 15 + s.y * 2, 0.5), G(p.x + d.x * 10, p.y + d.y * 10, 1.4), 24, 3.0, push=0.08),
        cam(G(p.x + d.x * 1.0 + s.x * 2.2, p.y + d.y * 1.0 + s.y * 2.2, 1.6), G(p.x, p.y, 1.4), 35, 2.8)])


def b44(f0, f1):
    """the Oakes fall: the door bursts open"""
    h = obj("longhouse_3")
    FM.door_burst(h, f0 + 6, f0, f1)
    p = front(h, 3.2)
    d = (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized()
    for k in range(5):
        P(["Bill03", "Bill12", "Bill01", "Bill04", "Bill09"][k], "fisher", 0, "rally", p.x + (k - 2) * 0.9, p.y, math.degrees(h.rotation_euler.z) + 180, f0, f1, seed=440 + k)
    low_fill((p.x, p.y), f0, f1, energy=(150, 60), aim_h=1.2)
    return dict(light=("night", 0), cams=[cam(G(p.x + d.x * 5, p.y + d.y * 5, 1.2), G(p.x - d.x * 3, p.y - d.y * 3, 1.4), 28, 3.0, push=0.1)])


def b45(f0, f1):
    """Marlin ('And then there's Marlin.' / 'A fisher who, in one lifetime, leads three revolutions.' /
    'Thirty-eight people. Thirty. Thirty-five.' / 'Three of the richest houses, down.')"""
    mm = CAST["marlin"]
    cuts = FM.block_cuts(45, want=4)
    h4 = obj("longhouse_4"); dh = hdepth(h4) / 2
    # 1: Marlin, torch up, in close   2: he leads them up to the first house   3: the crowd at its door
    m = HL(h4, 0.4, -dh - 5.5)
    face_h = math.degrees(h4.rotation_euler.z) + 180
    rr = S(mm[0], mm[1], 0, [(1, "torch", None), (400, "torch", None)], m.x, m.y, face_h, f0, cuts[0][1], seed=451)
    FM.torch_light_for(rr[1], f0, cuts[0][1])
    lead0, lead1 = HL(h4, 0.6, -dh - 20.0), HL(h4, 0.4, -dh - 6.0)
    rw = WK(mm[0], mm[1], 0, "MM_Walk_Fwd", [tuple(lead0), tuple(lead1)], cuts[1][0], f1, seed=451, upper=BT.up_torch, prop_kind="torch", end_kind="torch")
    FM.torch_light_for(rw[1], cuts[1][0], f1)
    rng = random.Random(452)
    for k in range(14):
        off = HL(h4, rng.uniform(-3.2, 3.2), -dh - 20.0 - 1.6 - rng.uniform(0, 6)) - HL(h4, 0, -dh - 20.0)
        st = lead0 + off; en = lead1 + off * 0.8 - (HL(h4, 0, -dh - 6.0) - HL(h4, 0, -dh - 7.5))
        r = WK(rng.choice(MALE + FEMALE), rng.choice(["fisher", "fisher", "gardener"]), 0, "MM_Walk_Fwd", [tuple(st), tuple(en)], cuts[1][0] + rng.randint(0, 10), f1,
               seed=455 + k, upper=BT.up_torch if k % 2 == 0 else None, prop_kind="torch" if k % 2 == 0 else None, end_kind="torch" if k % 2 == 0 else "auto")
        if k % 4 == 0:
            FM.torch_light_for(r[1], cuts[1][0], f1)
    low_fill(tuple(HL(h4, 0, -dh - 9)), cuts[1][0], f1, energy=(200, 90), aim_h=1.2)
    face_fill(tuple(m), tuple(HL(h4, 0, -dh - 12)), f0, cuts[0][1], energy=(120, 50))
    # 4: three of the richest houses come down, one after another, seen from high above
    houses = [obj(n) for n in ("longhouse_4", "longhouse_5", "longhouse_6")]
    for k, h in enumerate(houses):
        FM.collapse_existing(h, cuts[3][0] + 6 + k * 18, cuts[3][0], f1)
        ld = bpy.data.lights.new("house_fill", "AREA"); ld.energy = 900; ld.size = 8; ld.color = (1.0, 0.75, 0.5); ld.use_shadow = False
        o = bpy.data.objects.new("house_fill", ld); Act.COLL.objects.link(o)
        o.location = (h.location.x, h.location.y - 4, h.location.z + 9); o.rotation_euler = (math.radians(20), 0, 0)
        Act.ALL.append((o, cuts[3][0], f1))
    ctr = sum((Vector((h.location.x, h.location.y)) for h in houses), Vector((0, 0))) / 3
    return dict(light=("night", 0), cams=[
        cam(G(*(m - (HL(h4, 0, -dh - 12) - HL(h4, 0, -dh)).normalized() * 2.0 + (HL(h4, 0.6, 0) - HL(h4, 0, 0))), 1.55), G(m.x, m.y, 1.65), 50, 2.0, push=0.06),
        cam(G(*HL(h4, 4.5, -dh - 12.0), 1.2), G(*HL(h4, 0.4, -dh - 13.0), 1.4), 30, 3.0, follow=(rw[0], (HL(h4, 4.5, 0) - HL(h4, 0, 0)).to_3d() + Vector((0, 0, 1.2)), 1.4)),
        cam(G(*HL(h4, 3.2, -dh - 2.6), 1.9), G(*HL(h4, 0, -dh - 8.0), 1.2), 28, None, push=0.06),
        cam(G(ctr.x, ctr.y - 34, 26), G(ctr.x, ctr.y + 2, 0), 32, None, push=0.05)])


def b46(f0, f1):
    """how rich does a man who led three revolutions end up? Marlin walks home alone at dusk"""
    mm = CAST["marlin"]
    r = WK(mm[0], mm[1], 0, "MM_Walk_Fwd", [(SV.x - 13, SV.y + 14), (SV.x - 4, SV.y + 7)], f0, f1, seed=461, upper=V_hang, lean=6, head=8, slow=1.3)
    return dict(light=("dusk", 160), cams=[cam(G(SV.x - 3, SV.y + 6, 0.8), G(SV.x - 9, SV.y + 10, 1.4), 50, 2.4, follow=(r[0], Vector((3.6, -3.0, 0.4)), 1.4))])


def b47(f0, f1):
    """'Four shells. Seventy-sixth out of ninety-nine.' / 'In 350 generations, his family never once made the top ten.'"""
    mm = CAST["marlin"]
    h = obj("stilthouse_3"); p = HL(h, 1.8, -hdepth(h) / 2 - 3.2)
    yaw = math.degrees(h.rotation_euler.z)
    S(mm[0], mm[1], 0, [(1, "sit", None), (400, "sit", None)], p.x, p.y, yaw, f0, f1, seed=471)
    fw = Vector((math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)))); sd = Vector((fw.y, -fw.x))
    sh = p + fw * 1.15 + sd * 0.55            # in the dirt before him, clear of his feet
    for k in range(4):
        q = sh + sd * (k - 1.5) * 0.09
        FM.hero_cowrie(q.x, q.y, Act.support_z(q.x, q.y) + 0.01, f0, f1, scale=0.8)
    # his family: a son and a daughter by the hut, poor
    for k, (mdl, off) in enumerate((("Bill12", (-1.6, 0.8)), ("BillW02", (1.8, 0.6)))):
        q = p + sd * off[0] - fw * off[1]
        P(mdl, "fisher", 0, "poor" if k == 0 else "idle", q.x, q.y, yaw, f0, f1, seed=475 + k)
    low_fill(tuple(p), f0, f1, energy=(120, 50), aim_h=0.6)
    return dict(light=("golden", -20), cams=[
        cam(G(*(sh + fw * 0.9 + sd * 0.5), 0.45), G(sh.x, sh.y, 0.04), 85, 1.6, push=0.05),
        cam(G(*(p + fw * 2.4 + sd * 1.4), 0.8), G(p.x, p.y, 0.65), 50, 2.0, push=0.1),
        cam(G(*(p + fw * 9.0 + sd * 3.0), 2.2), G(*(p - fw * 2.0), 1.6), 32, 4.0, pull=0.05)])


def b48(f0, f1):
    """'Fourteen revolts in ten generations. The poor won ten.' / 'Then they stopped. For 120 generations, nobody rose again.'"""
    out = []
    for k, n in enumerate(("roundhouse_1", "roundhouse_3")):
        h = obj(n)
        p = lean_torches(h, f0, f1)
        low_fill((p.x, p.y), f0, f1, energy=(90, 40), aim_h=0.9)
        if k == 0:       # wide: the hut, its door, the torches left against the wall
            c = HL(h, 4.5, -2.4 - 6.5)
            out.append(cam(G(c.x, c.y, 1.5), G(p.x, p.y, 1.2), 32, 3.0, slide=0.6))
        else:
            c = HL(h, 2.2, -2.4 - 3.4)
            out.append(cam(G(c.x, c.y, 0.9), G(p.x, p.y, 0.9), 50, 2.0, push=0.1))
    ctr = sum((Vector((obj(n).location.x, obj(n).location.y)) for n in ("longhouse_4", "longhouse_5", "longhouse_6")), Vector((0, 0))) / 3
    out = [cam(G(ctr.x + 18, ctr.y - 26, 14), G(ctr.x, ctr.y, 0), 30, None, slide=-3)] + out
    out.append(cam(G(GV.x - 20, GV.y - 22, 10), G(GV.x, GV.y, 0), 30, None, pull=0.1))
    return dict(light=("dusk", 10), cams=out)


def b49(f0, f1):
    """look at the villages (plate for the before/after bars)"""
    return dict(light=("day", 40), cams=[
        cam(Vector((-30, -60, 45)), Vector((25, 35, 0)), 26, None, slide=8),
        cam(Vector((100, -40, 40)), Vector((25, 35, 0)), 26, None, slide=-8)])


def b50(f0, f1):
    """'...the number of revolts made no measurable difference.' / 'Even where they rose up most, the forest village kept about sixty percent.' /
    'The revolutions brought down rich people. Never the rich village.'"""
    cuts = FM.block_cuts(50, want=4)
    out = []
    for i, name in enumerate(("longhouse_4", "chief_house")):
        h = obj(name); dh = hdepth(h) / 2
        c = HL(h, 0, -dh - 9.0)
        rs = crowd(10, c.x, c.y, 2.4, f0, f1, "SSGF", ("torch", "rally"), face=tuple(HL(h, 0, 0)), seed=500 + i, wealth=0)
        for r in rs[::2]:
            FM.torch_light_for(r[1], f0, f1)
        low_fill(tuple(c), f0, f1, energy=(180, 80), aim_h=1.2)
        if i == 0:
            out.append(cam(G(*HL(h, 2.5, -dh - 19.0), 2.0), G(*HL(h, 0, -dh - 6.0), 1.6), 30, 6.0, push=0.06))
        else:
            out.append(cam(G(*HL(h, -4.0, -dh - 4.8), 1.4), G(*HL(h, 0, -dh - 9.0), 1.4), 32, 4.0, push=0.08))
    # the forest village from high up, torches in its yards; then a rich house comes down while the village stands
    out.append(cam(G(F_.x - 26, F_.y - 30, 22), G(F_.x + 6, F_.y + 2, 0), 30, None, slide=-3))
    h5 = obj("longhouse_5")
    FM.collapse_existing(h5, cuts[3][0] + 18, cuts[3][0], f1)
    ld = bpy.data.lights.new("house_fill", "AREA"); ld.energy = 700; ld.size = 8; ld.color = (1.0, 0.75, 0.5); ld.use_shadow = False
    o = bpy.data.objects.new("house_fill", ld); Act.COLL.objects.link(o)
    o.location = (h5.location.x, h5.location.y - 4, h5.location.z + 9); o.rotation_euler = (math.radians(20), 0, 0)
    Act.ALL.append((o, cuts[3][0], f1))
    out.append(cam(G(*HL(h5, 14.0, -18.0), 7.0), G(*HL(h5, 0, 0), 1.5), 30, None, push=0.05))
    return dict(light=("night", 0), cams=out)


def b51(f0, f1):
    """'...forty-eight different families took the top spot.' / 'Every single forester household had a turn. A fisher family, almost never.' /
    'People rose and fell. The village stayed on top.'"""
    out = []
    for i, name in enumerate(("longhouse_0", "longhouse_1", "longhouse_6", "longhouse_4")):
        h = obj(name); p = front(h, 1.6)
        P([*MALE, *FEMALE][i * 2 % 13], "forester", 3, "rich", p.x, p.y, math.degrees(h.rotation_euler.z), f0, f1, seed=510 + i)
        d = (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized()
        face_fill((p.x, p.y), tuple(Vector((p.x, p.y)) + d * 5), f0, f1, energy=(120, 50))
        if i == 0:
            out.append(cam(G(p.x + d.x * 3.2 + d.y * 0.9, p.y + d.y * 3.2 - d.x * 0.9, 1.45), G(p.x, p.y, 1.4), 50, 2.0, push=0.06))
        elif i == 1:
            out.append(cam(G(p.x + d.x * 7.0 - d.y * 3.0, p.y + d.y * 7.0 + d.x * 3.0, 1.6), G(p.x, p.y, 1.6), 35, 3.0, slide=0.6))
    # a fisher family by their stilt house: poor, as always
    h = obj("stilthouse_3"); dh = hdepth(h) / 2
    yaw = math.degrees(h.rotation_euler.z)
    fam = [("Bill03", "poor", (-0.8, -3.0)), ("BillW02", "idle", (0.4, -3.2)), ("Bill12", "sit", (1.4, -2.6))]
    for k, (mdl, kind, (lx, ly)) in enumerate(fam):
        q = HL(h, lx, -dh + ly)
        P(mdl, "fisher", 0, kind, q.x, q.y, yaw, f0, f1, seed=515 + k)
    q = HL(h, 0.3, -dh - 3.0)
    low_fill(tuple(q), f0, f1, energy=(110, 45), aim_h=1.0)
    out.append(cam(G(*HL(h, 3.5, -dh - 8.5), 1.5), G(q.x, q.y, 1.0), 40, 3.0, slide=0.6))
    # the forest village stays on top
    out.append(cam(G(F_.x - 18, F_.y - 24, 13), G(F_.x + 4, F_.y + 2, 1), 30, None, push=0.05))
    return dict(light=("day", 20), cams=out)


def b52(f0, f1):
    """'Then what was protecting the forest? Not guards.' / 'Not luck. Every village learned by exactly the same rules.'"""
    h = obj("longhouse_0"); dh = hdepth(h) / 2
    x, y = M_.x - 3.5, M_.y - 8.0
    P("Bill02", "forester", 1, "axe_rest", x, y, 0, f0, f1, seed=521)
    P("Bill04", "fisher", 1, "axe_rest", x + 1.4, y, 0, f0, f1, seed=522)
    return dict(light=("day", 20), cams=[
        cam(G(*HL(h, 6.0, -dh - 9.0), 1.6), G(*HL(h, 0, -dh - 1.0), 1.6), 30, 4.0, slide=0.8),          # an unguarded rich porch
        cam(G(x + 0.7, y - 5, 1.2), G(x + 0.7, y, 1.1), 50, 2.8, push=0.08),
        cam(G(x + 0.7, y - 2.8, 0.4), G(x + 0.7, y, 1.4), 28, 2.8, slide=1)])


# ====================================================================== PART 5
def b53(f0, f1):
    """'Our first guess was bargaining.' / 'A hungry fisher holding a fish that's turning has to sell fast, and cheap.' / 'It sounded right.'
    The forester sits easy by his grain; the fisher stands before him holding out a fish that is going green."""
    x, y = F_.x + 4, F_.y - 6
    S("Bill11", "forester", 1, [(1, "sit", None), (400, "sit", None)], x, y, 180, f0, f1, seed=531)
    sk = W.place(W.sacks_mesh(4, 5, jars=False), (x + 0.9, y - 0.7, W.height(x, y)), 0.2, Act.COLL, name="sacks_b53")      # beside and behind him
    Act.ALL.append((sk, f0, f1))
    fw = Vector((math.sin(math.radians(180)), -math.cos(math.radians(180))))      # the way he faces
    q = Vector((x, y)) + fw * 1.25
    r = S("Bill04", "fisher", 0, [(1, "offer_fish", None), (30, "offer_fish", BT.look(-14)), (60, "offer_fish", BT.look(12)), (90, "offer_fish", None),
                                  (400, "offer_fish", None)], q.x, q.y, facing(q.x, q.y, x, y), f0, f1, seed=532, loop=False)
    for o in list(Act.descendants(r[1])) + [o for o in bpy.data.objects if o.get("hang_owner") == r[1].name]:
        if o.name.startswith("fish") and o.material_slots:
            m = o.material_slots[0].material.copy(); o.material_slots[0].material = m
            FM.anim_color(m, f0, f1, (0.30, 0.45, 0.55), (0.30, 0.42, 0.20))
    face_fill((x, y), tuple(q + fw * 2), f0, f1, energy=(110, 50))
    sd = Vector((fw.y, -fw.x))
    mid = (Vector((x, y)) + q) / 2
    return dict(light=("day", 30), cams=[
        cam(G(*(Vector((x, y)) + fw * 2.4 + sd * 1.6), 1.0), G(x, y, 0.7), 50, 2.4, push=0.08),
        cam(G(*(q - fw * 1.6 + sd * 1.2), 1.5), G(q.x, q.y, 1.5), 50, 2.4, push=0.08),
        cam(G(*(q - fw * 0.45 + sd * 1.5), 1.15), G(*(q - fw * 0.45), 1.0), 70, 2.2, push=0.05),
        cam(G(*(mid + sd * 4.2), 1.3), G(mid.x, mid.y, 1.0), 35, 3.0, slide=0.4)])


def b54(f0, f1):
    """'So we tested it. We switched hunger off in every deal, and ran a hundred new worlds.' /
    'The forest was still the richest village. In all one hundred.' / 'We were wrong.'"""
    mk = (GV.x + 1, GV.y - 16)              # a market day on open ground
    crowd(9, mk[0], mk[1], 3.6, f0, f1, "SGF", ("offer", "receive", "idle"), seed=54, wealth=(1, 2))
    h = obj("longhouse_0"); p = front(h, 1.6)
    P("Bill05", "forester", 3, "rich", p.x, p.y, math.degrees(h.rotation_euler.z), f0, f1, seed=541)
    d = (Vector((p.x, p.y)) - Vector((h.location.x, h.location.y))).normalized()
    face_fill((p.x, p.y), tuple(Vector((p.x, p.y)) + d * 5), f0, f1, energy=(120, 50))
    return dict(light=("day", 40), cams=[
        cam(G(mk[0] - 9, mk[1] - 9, 5), G(mk[0], mk[1], 0.8), 30, None, orbit=10),
        cam(Vector((F_.x + 60, F_.y - 70, 60)), Vector((F_.x, F_.y + 10, 0)), 28, None, slide=10),
        cam(G(p.x + d.x * 8 - d.y * 3, p.y + d.y * 8 + d.x * 3, 2.0), G(p.x, p.y, 1.6), 32, 4.0, push=0.06),
        cam(G(p.x + d.x * 2.6 + d.y * 0.8, p.y + d.y * 2.6 - d.x * 0.8, 1.5), G(p.x, p.y, 1.5), 55, 2.0, push=0.05)])


def b55(f0, f1):
    """'So we looked at what each village loses.' / 'About a quarter of everything a fisher catches rots before anyone takes it.' /
    'A forester loses about three percent.'"""
    x, y = SV.x, SV.y + 12.0              # open ground, clear of the drying racks
    FM.fish_pile(x, y, 12, f0, f1, seed=55, name="fresh")
    FM.fish_pile(x + 0.75, y + 0.2, 5, f0, f1, rot_from=f0, rot_to=f0 + 60, seed=56, radius=0.3, name="rotting")
    FM.flies(x + 0.75, y + 0.2, 0.3, 7, f0, f1, seed=55)
    g = obj("granary")
    return dict(light=("day", -30), cams=[
        cam(G(SV.x - 22, SV.y - 14, 14), G(SV.x + 2, SV.y + 6, 0.5), 30, None, slide=1.5),
        cam(G(x - 1.0, y - 1.6, 0.8), G(x + 0.4, y + 0.1, 0.1), 50, 2.2, push=0.12),
        cam(G(g.location.x + 3.0, g.location.y - 6.5, 1.6), G(g.location.x, g.location.y, 1.8), 35, 2.8, push=0.08)])


def b56(f0, f1):
    """'And because grain keeps, other villagers accept it in trade.' / 'Foresters often pay for food with grain and keep their shells.' /
    'Everyone else pays in shells.' / 'A small edge, every single lifetime, handed down for generations.'"""
    cuts = FM.block_cuts(56, want=4)
    a, b = exchange(("Bill02", "forester"), ("Bill12", "fisher"), (M_.x - 3, M_.y - 2), (M_.x - 1.75, M_.y - 1.7), f0, cuts[1][1], 561,
                    T1=40, gap=40, gw=3, tw=1, items=("sack", "fish"))
    c, d = exchange(("BillW02", "gardener"), ("Bill04", "fisher"), (M_.x - 1, M_.y - 6), (M_.x + 0.25, M_.y - 5.7), cuts[2][0], cuts[2][1], 566,
                    T1=14, gap=22, gw=1, tw=1, items=("shell", "fish"))
    # father and son on the rich porch: the edge handed down
    h = obj("chief_house"); dh = hdepth(h) / 2
    pf, ps = HL(h, -0.6, -dh - 1.6), HL(h, 0.7, -dh - 1.6)
    yaw = facing(pf.x, pf.y, *HL(h, 0, -dh - 10))
    P("Bill05", "forester", 3, "rich", pf.x, pf.y, yaw, cuts[3][0], f1, seed=565)
    P("Bill11", "forester", 2, "rich", ps.x, ps.y, yaw, cuts[3][0], f1, seed=566, size=0.82)
    face_fill(tuple((pf + ps) / 2), tuple(HL(h, 0, -dh - 8)), cuts[3][0], f1, energy=(130, 60))
    return dict(light=("day", 30), cams=[
        two_shot(a, b, lens=45, push=0.06), medium(a, b, 2.6, h=1.55, tz=1.4, lens=50, push=0.05),
        two_shot(c, d, side=-1, lens=45, push=0.06),
        cam(G(*HL(h, 3.0, -dh - 7.5), 1.6), G(*HL(h, 0, -dh - 1.6), 1.4), 35, 3.0, push=0.06)])


def b57(f0, f1):
    """'If that's right, we should be able to flip it.' / 'Same villagers, same rules, one change.' /
    'Fish now keeps for weeks, and grain rots overnight.' / 'A hundred new worlds.'"""
    crowd(7, SV.x, SV.y + 4, 5, f0, f1, "S", ("carry", "idle", "offer_fish"), seed=57, wealth=(1, 2))
    cuts = FM.block_cuts(57, want=4)
    # fresh fish that stays fresh beside grain sacks going green
    x, y = SV.x, SV.y + 12.0
    FM.fish_pile(x, y, 12, f0, f1, seed=571, name="fresh")
    sk = W.place(W.sacks_mesh(3, 3, jars=False), (x + 1.1, y + 0.1, W.height(x + 1.1, y + 0.1) - 0.08), 0.3, Act.COLL, name="sacks_rot")
    Act.ALL.append((sk, f0, f1))
    for o in [sk]:
        for slot in getattr(o, "material_slots", []):
            if slot.material:
                m = slot.material.copy(); slot.material = m
                try:
                    FM.anim_color(m, cuts[2][0], cuts[2][1], (0.85, 0.70, 0.40), (0.35, 0.40, 0.18))
                except Exception:
                    pass
    FM.flies(x + 1.1, y + 0.1, 0.5, 8, cuts[2][0], f1, seed=57)
    return dict(light=("day", 40), cams=[
        cam(G(SV.x - 12, SV.y - 8, 6), G(SV.x, SV.y + 3, 0.5), 30, None, push=0.1),
        cam(G(SV.x + 8, SV.y + 14, 2.0), G(SV.x + 2, SV.y + 6, 1.0), 40, 3.0, slide=-2),
        cam(G(x + 0.4, y + 2.6, 1.1), G(x + 0.6, y + 0.1, 0.25), 45, 2.4, push=0.08),
        cam(Vector((F_.x + 60, F_.y - 70, 60)), Vector((F_.x, F_.y + 10, 0)), 28, None, slide=-10)])


def b58(f0, f1):
    """'The forest village went from richest to poorest.' / 'Seven percent of the shells. Poorest in all one hundred worlds.'"""
    a = (SV.x - 1.5, SV.y + 7.0); b = (GV.x + 1, GV.y - 14); c = (F_.x + 4, F_.y - 6)
    P("Bill12", "fisher", 3, "rich", a[0], a[1], 180, f0, f1, seed=581)
    P("BillW03", "gardener", 3, "rich", b[0], b[1], 0, f0, f1, seed=582)
    P("Bill02", "forester", 0, "poor", c[0], c[1], 160, f0, f1, seed=583)
    low_fill(c, f0, f1, energy=(100, 40), aim_h=1.1)
    return dict(light=("day", 30), cams=[
        cam(G(c[0] + 1.6, c[1] + 2.8, 1.4), G(c[0], c[1], 1.2), 50, 2.2, push=0.06),
        cam(G(a[0] - 0.6, a[1] + 3.0, 1.0), G(a[0], a[1], 1.5), 40, 2.2, push=0.08),
        cam(G(b[0] + 0.5, b[1] - 3.0, 1.0), G(b[0], b[1], 1.5), 40, 2.2, push=0.08)])


def b59(f0, f1):
    """every food spoils at the same speed (plate)"""
    return dict(light=("day", 50), cams=[cam(G(M_.x - 6, M_.y - 9, 1.2), G(M_.x, M_.y + 3, 1), 35, 3.0, slide=2)])


def b60(f0, f1):
    """a third each: three equal necklaces side by side"""
    x, y = M_.x, M_.y - 5
    for k, (m, t) in enumerate((("Bill12", "fisher"), ("BillW03", "gardener"), ("Bill02", "forester"))):
        P(m, t, 2, "idle", x - 1.3 + k * 1.3, y, 0, f0, f1, seed=600 + k)
    return dict(light=("day", 20), cams=[cam(G(x, y - 4.2, 1.3), G(x, y, 1.3), 45, 2.4, push=0.06)])


def b61(f0, f1):
    """every revolt went after a person; what decided it was how fast food spoils (back to the torches, then dawn fly-back)"""
    ch = obj("chief_house"); cx, cy = ch.location.x, ch.location.y; py = cy - 5.4
    half = f0 + (f1 - f0) * 2 // 5
    P("Bill05", "forester", 3, "rich", cx, py + 0.4, 0, f0, half, seed=2)
    rs = crowd(12, cx, py - 7, 4, f0, half, "SSGGF", ("torch", "rally"), face=(cx, cy), seed=61, wealth=0)
    for r in rs[::2]:
        FM.torch_light_for(r[1], f0, half)
    low_fill((cx, py - 7), f0, half, energy=(180, 80), aim_h=1.2)
    face_fill((cx, py + 0.4), (cx, py - 7), f0, half, energy=(120, 50))
    return dict(light=("night", 0), light2=(half + 1, "dawn", 40), cams=[
        cam(G(cx - 6, py - 15, 1.0), G(cx, py + 1, 2.4), 30, 2.4, push=0.12),
        cam(G(cx + 20, py - 30, 25), G(cx, py, 0), 28, None, p1=(-60, -110, 120), aim=(10, 25, 0)),
        cam(Vector((120, -50, 70)), Vector((25, 35, 0)), 26, None, slide=-12)])


def b62(f0, f1):
    """what this is (text card plate): slow drone over the three villages at dawn"""
    return dict(light=("dawn", 40), cams=[
        cam(Vector((-60, -40, 50)), Vector((25, 35, 0)), 26, None, slide=15),
        cam(Vector((90, 130, 55)), Vector((25, 35, 0)), 26, None, slide=-15)])


def b63(f0, f1):
    """'Everything else, who traded, what became money, who got rich and who rose up, they worked out on their own.' / 'The code is public...'"""
    rng = random.Random(63)
    for i, (x, y) in enumerate([(M_.x - 3, M_.y - 2), (M_.x + 2, M_.y + 1), (M_.x + 5, M_.y - 3)]):
        tr = "SGF"
        seller = (rng.choice(MALE), FM.TRIBE_OF[tr[i % 3]]); buyer = (rng.choice(MALE + FEMALE), FM.TRIBE_OF[tr[(i + 1) % 3]])
        exchange(buyer, seller, (x, y), (x + 1.25, y + 0.3), f0, f1, 630 + i * 2, T1=24 + i * 16, gap=34, gw=1 + (i == 1) * 2, tw=2,
                 items=("shell", GOODS[seller[1]]))
    return dict(light=("golden", 50), cams=[
        cam(G(M_.x - 9, M_.y - 11, 5.5), G(M_.x + 1, M_.y - 1, 0.8), 30, None, slide=3),
        cam(Vector((160, -20, 80)), Vector((25, 35, 0)), 24, None, p1=(200, -40, 120))])


def b64(f0, f1):
    """if you were born on these islands, which village would you choose? The three villages wake up"""
    for k, (c, g) in enumerate(((F_, "F"), (SV, "S"), (GV, "G"))):
        crowd(4, c.x, c.y, 4, f0, f1, g, ("idle", "carry"), seed=640 + k)
    return dict(light=("dawn", 60), cams=[cam(Vector((60, -70, 40)), Vector((25, 35, 0)), 24, None, pull=0.15, rise=10)])


BLOCK_FN = {n: globals()[f"b{n}"] for n in range(1, 65)}
