"""Approval stills for Sandbox 06 (EEVEE, the same engine/settings as the final shot files).
python stills.py --shot S1 [--res 1280x720] [--samples 16] [--blend out.blend]
"""
import bpy, sys, math, random, argparse
from mathutils import Vector
import os as _os
_H = _os.path.dirname(_os.path.abspath(__file__))
sys.path.insert(0, _os.path.join(_H, "..", "characters")); sys.path.insert(0, _H)
import s06_world as W
import ue_villager2 as V

MALE = ["Bill01", "Bill02", "Bill03", "Bill04", "Bill05", "Bill08", "Bill09", "Bill11", "Bill12"]
FEMALE = ["BillW01", "BillW02", "BillW03", "BillW04"]
COLL = None
TORCH_LIGHTS = []


def put(model, tribe, wealth, kind, x, y, rot, seed=0, props=None):
    root, arm, mesh = V.villager(model, tribe, wealth, kind, (x, y, 0), rot, COLL, seed=seed, props=props)
    root.location.z += W.height(x, y)
    V.upd()
    return root, arm, mesh


def facing(x, y, tx, ty):
    """yaw (deg) so a villager at x,y faces tx,ty (rest pose faces -y)"""
    return math.degrees(math.atan2(tx - x, -(ty - y)))


def gcam(name, loc, target, **kw):
    """camera with heights given above the ground under the camera / the target"""
    loc = (loc[0], loc[1], W.height(loc[0], loc[1]) + loc[2]) if W.height(loc[0], loc[1]) > 0 else (loc[0], loc[1], loc[2])
    target = (target[0], target[1], max(0.0, W.height(target[0], target[1])) + target[2])
    return W.camera(name, loc, target, **kw)


def key_az(cam, target, side=35.0):
    """sun direction (deg) behind the camera, swung `side` degrees: lights the faces turned to the lens"""
    c = Vector((target[0] - cam[0], target[1] - cam[1]))
    return math.degrees(math.atan2(-c.y, -c.x)) + side


def light_torches(energy=90.0):
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("flame") and o.parent is not None:
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            c = sum(bb, Vector()) / 8
            W.point_light(c + Vector((0, 0, 0.15)), energy, (1.0, 0.55, 0.22), radius=0.15, name="torch_light", shadow=False)
            for s in o.material_slots:
                if s.material and "flame" in s.material.name:
                    b = s.material.node_tree.nodes.get("Principled BSDF")
                    if b:
                        b.inputs["Emission Color"].default_value = (1.0, 0.45, 0.12, 1)
                        b.inputs["Emission Strength"].default_value = 7.0


def village_fires(out, energy=500, skip=()):
    for o in out["flames"]:
        if o.name in skip:
            continue
        if o.name.startswith("firepit"):
            fl = W.place(W.flame_mesh(1), o.location + Vector((0, 0, 0.1)), coll=COLL, name="flame_pit", scale=1.4)
            W.point_light(o.location + Vector((0, 0, 1.0)), energy, (1.0, 0.5, 0.2), radius=0.4, name="fire_light")
        elif o.name.startswith("torchpost"):
            W.place(W.flame_mesh(2), o.location + Vector((0, 0, 2.4)), coll=COLL, name="flame_post", scale=0.6)
            W.point_light(o.location + Vector((0, 0, 2.8)), 150, (1.0, 0.55, 0.22), radius=0.2, name="post_light", shadow=False)


# ------------------------------------------------------------------ shots
def S1(out):
    """VO 01 hook: night, torches flood the forest village towards the chief's house; the rich man waits at his door"""
    W.sky("night"); village_fires(out, skip=("firepit_forest",))
    ch = out["chief_house"]; cx, cy = ch.location.x, ch.location.y
    porch_y = cy - 3.0 - 2.4
    # two porch torches light the rich man's door
    for dx in (-3.2, 3.2):
        x, y = cx + dx, porch_y - 0.9; z = W.height(x, y)
        W.place(W.torchpost_mesh(), (x, y, z), coll=COLL, name="porch_torch")
        W.place(W.flame_mesh(5), (x, y, z + 2.4), coll=COLL, name="flame_porch", scale=0.6)
        W.point_light((x, y + 0.4, z + 2.7), 220, (1.0, 0.55, 0.22), radius=0.2, name="porch_light")
    rng = random.Random(1)
    # the rich forester on his porch, two guards with spears
    put("Bill05", "forester", 3, "rich", cx, porch_y + 0.6, 0, seed=2)
    put("Bill11", "forester", 0, "guard", cx - 2.4, porch_y - 0.4, 15, seed=3)
    put("Bill02", "forester", 0, "guard", cx + 2.4, porch_y - 0.4, -15, seed=4)
    # the crowd: poor of all villages, torches high
    tribes = ["fisher", "fisher", "gardener", "gardener", "forester", "fisher"]
    k = 0
    for row in range(4):
        for col in range(6):
            x = cx - 5.0 + col * 2.0 + rng.uniform(-0.5, 0.5) + (0.8 if row % 2 else 0)
            y = porch_y - 5.0 - row * 1.8 + rng.uniform(-0.4, 0.4)
            kind = rng.choice(["torch", "torch", "rally", "torch", "cheer"])
            model = rng.choice(MALE + FEMALE[:2]) if kind != "cheer" else rng.choice(MALE)
            rot = 180 + rng.uniform(-20, 20) + (cx - x) * 3
            put(model, tribes[k % 6], 0, kind, x, y, rot, seed=10 + k); k += 1
    light_torches()
    cam = gcam("CAM_S1", (cx - 6.5, porch_y - 15.0, 1.1), (cx + 0.5, porch_y + 1.5, 2.6), lens=30, fstop=2.2, focus=10.0)
    return cam


def S2(out):
    """VO 02 establishing: morning light raking across the forest village, the fisher island beyond"""
    camp, tgt = (36, -44, 17), (10, 20, 0)
    W.sky("golden", az_o=key_az(camp, tgt, 95), elev_o=13)
    F = W.VIL["forest"]; rng = random.Random(2)
    for k in range(10):
        x, y = F.x + rng.uniform(-8, 8), F.y + rng.uniform(-7, 5)
        put(rng.choice(MALE + FEMALE), "forester", 1, rng.choice(["idle", "carry", "point", "sack"]), x, y, rng.uniform(0, 360), seed=30 + k)
    return W.camera("CAM_S2", camp, tgt, lens=26, fstop=None)


def S3(out):
    """VO 07: the fisher holds up his fish to a gardener carrying exactly the fruit he needs. No."""
    M = W.VIL["market"]
    fx, fy = M.x - 1.9, M.y - 4.6
    gx, gy = M.x - 0.6, M.y - 4.0
    mx, my = (fx + gx) / 2, (fy + gy) / 2
    d = Vector((gx - fx, gy - fy, 0)).normalized(); side = Vector((d.y, -d.x, 0))
    camp = (mx + side.x * 4.4 - d.x * 1.0, my + side.y * 4.4 - d.y * 1.0, 1.2); tgt = (mx, my, 1.1)
    W.sky("day", az_o=key_az(camp, tgt, -40), elev_o=32)
    put("Bill04", "fisher", 0, "offer_fish", fx, fy, facing(fx, fy, gx, gy), seed=5)
    put("Bill09", "gardener", 1, "eat", gx, gy, facing(gx, gy, fx, fy) + 40, seed=6)   # turns away, eating his own fruit
    rng = random.Random(3)
    for k, (dx, dy, kind, tribe) in enumerate(((5, 3, "idle", "forester"), (-5, 4, "carry", "gardener"), (6, -1, "idle", "fisher"), (-3, 7, "point", "forester"))):
        put(rng.choice(MALE + FEMALE), tribe, 1, kind, M.x + dx, M.y + dy, rng.uniform(0, 360), seed=40 + k)
    return gcam("CAM_S3", camp, tgt, lens=50, fstop=2.2)


def S4(out):
    """VO 26-28: golden hour at the richest house; a hungry fisher passes below"""
    ch = out["chief_house"]; cx, cy = ch.location.x, ch.location.y
    porch_y = cy - 3.0 - 2.3       # front edge of the porch, in the low sun
    camp, tgt = (cx + 3.0, porch_y - 8.8, 0.75), (cx - 0.8, porch_y, 1.9)
    W.sky("golden", az_o=key_az(camp, tgt, 35), elev_o=11)
    put("Bill05", "forester", 3, "rich", cx - 0.8, porch_y + 0.1, 12, seed=2)
    put("BillW02", "forester", 2, "idle", cx + 0.6, porch_y + 0.6, -10, seed=8)
    put("Bill11", "forester", 0, "guard", cx + 2.6, porch_y - 1.6, -30, seed=3)
    put("Bill03", "fisher", 0, "poor", cx - 4.0, porch_y - 4.2, -75, seed=7)
    return gcam("CAM_S4", camp, tgt, lens=40, fstop=2.8, focus=9.0)


def S5(out):
    """VO 17-21: shells become money at the beach market"""
    M = W.VIL["market"]; rng = random.Random(5)
    camp, tgt = (M.x - 3.0, M.y - 10.5, 2.0), (M.x + 0.3, M.y - 1.5, 1.1)
    W.sky("day", az_o=key_az(camp, tgt, 40), elev_o=35)
    pairs = [((-3.2, -2.0), (-2.0, -2.0), "fisher", "forester"), ((1.0, 0.0), (2.2, 0.2), "gardener", "fisher"), ((-0.6, -4.5), (0.6, -4.3), "forester", "gardener")]
    k = 0
    for (ax, ay), (bx, by), ta, tb in pairs:
        x1, y1, x2, y2 = M.x + ax, M.y + ay, M.x + bx, M.y + by
        put(rng.choice(MALE), ta, 1, "offer", x1, y1, facing(x1, y1, x2, y2), seed=50 + k); k += 1
        put(rng.choice(MALE + FEMALE), tb, 1, "receive", x2, y2, facing(x2, y2, x1, y1), seed=50 + k); k += 1
    for j in range(5):
        x, y = M.x + rng.uniform(-6, 6), M.y + rng.uniform(4, 8)
        put(rng.choice(MALE + FEMALE), rng.choice(["fisher", "gardener", "forester"]), 1, rng.choice(["idle", "carry", "eat"]), x, y, rng.uniform(0, 360), seed=70 + j)
    return gcam("CAM_S5", camp, tgt, lens=40, fstop=2.8)


SHOTS = {"S1": S1, "S2": S2, "S3": S3, "S4": S4, "S5": S5}


def main():
    global COLL
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(); ap.add_argument("--shot"); ap.add_argument("--res", default="1280x720")
    ap.add_argument("--samples", type=int, default=16); ap.add_argument("--blend", default=None); ap.add_argument("--out", default="/tmp")
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    COLL = bpy.context.scene.collection
    out = W.build_world(COLL)
    res = tuple(int(v) for v in a.res.split("x"))
    W.setup_render(res=res, samples=a.samples); W.compositor()
    cam = SHOTS[a.shot](out)
    sc = bpy.context.scene; sc.camera = cam
    sc.render.filepath = f"{a.out}/still_{a.shot}.png"
    bpy.ops.render.render(write_still=True)
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=a.blend)


if __name__ == "__main__":
    main()
