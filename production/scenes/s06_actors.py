"""Actors for the Sandbox 06 shot files: villagers placed on the island terrain, posed / sequenced / walking,
timed in global frames (24 fps)."""
import bpy, math, random, sys
from mathutils import Vector, Matrix
import os as _os
_H = _os.path.dirname(_os.path.abspath(__file__))
sys.path.insert(0, _os.path.join(_H, "..", "characters")); sys.path.insert(0, _H)
import s06_world as W
import ue_villager2 as V
import ue_anim as A
import build_anim_test as BT

COLL = None          # set by the builder
REPORT = []
CLIP_TO_SCENE = 24.0 / 30.0     # UE clips are 30 fps, the film is 24 fps
ALL = []             # (root, f0, f1) for visibility


def descendants(o):
    out = [o]
    for c in o.children:
        out += descendants(c)
    return out


def _fcurves(obj):
    cb = A.channelbag(obj)
    return list(cb.fcurves) if cb else []


def retime(obj, f0, scale=1.0):
    """move an object's keys so its frame 1 lands on global frame f0 (optionally time-scaled)"""
    for fc in _fcurves(obj):
        for kp in fc.keyframe_points:
            for attr in ("co", "handle_left", "handle_right"):
                v = getattr(kp, attr); v.x = f0 + (v.x - 1) * scale
        fc.update()


def lift(root, dz):
    """raise a villager by dz, keyed height curve included"""
    done = False
    for fc in _fcurves(root):
        if fc.data_path == "location" and fc.array_index == 2:
            for kp in fc.keyframe_points:
                kp.co.y += dz; kp.handle_left.y += dz; kp.handle_right.y += dz
            fc.update(); done = True
    if not done:
        root.location.z += dz


def support_z(x, y):
    """height of what someone standing at x, y stands on: the terrain, or a porch / deck / step above it"""
    g = W.height(x, y)
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
    o = Vector((x, y, g + 1.6))
    for _ in range(6):
        hit, loc, nrm, idx, ob, M = sc.ray_cast(dg, o, Vector((0, 0, -1)), distance=1.7)
        if not hit:
            break
        if not ob.name.startswith(("chief_house", "longhouse", "stilthouse", "roundhouse", "pier", "granary")):
            o = loc - Vector((0, 0, 0.01)); continue      # only floors of buildings carry people (not tables, grass, people)
        if nrm.z > 0.7 and loc.z > g + 0.03:
            return loc.z
        break
    return g


def _register(root, f0, f1):
    ALL.append((root, f0, f1))


def _holds(arm, F, holds, props, wealth, mesh):
    for h in holds:
        k, s, c, ax, r = h
        if k in ("torch", "club", "spear", "axe", "axe2", "axe_up", "fish", "fruit"):
            c, ax, r = V.tunnel(arm, s)
        V.build_hold(arm, (k, s, c, ax, r), COLL, F)
    if "basket" in props:
        V.basket(arm, mesh, V.body_bvh(mesh), COLL, F)
    BT.necklace(arm, mesh, wealth, F, COLL)


FIRES = []      # (x, y, radius) nobody may stand in
STOPS = {}      # walker armature -> (standing actor (root, arm, mesh), arrival frame)


def nudge(x, y, r_body=0.45):
    """push a standing spot out of any fire pit"""
    for fx, fy, fr in FIRES:
        d = Vector((x - fx, y - fy)); L = d.length
        if L < fr + r_body:
            d = d.normalized() if L > 1e-3 else Vector((1, 0))
            x, y = fx + d.x * (fr + r_body), fy + d.y * (fr + r_body)
    return x, y


def torch_up(arm, F):
    """torch thrust higher (the pump of a torch-bearer)"""
    sh = V.head_w(arm, "upperarm_r")
    V.place_fist(arm, "r", sh + F @ Vector((-0.3, -0.2, 0.36)), F @ Vector((0, -0.1, 1)), F @ Vector((-0.4, 0.5, -1)))
    V.head_tilt(arm, -6, F)


def _crowd_loop(kind, rng):
    """lively loops for people in a crowd, each at its own pace"""
    if kind == "torch":
        p = rng.randint(22, 34)
        return [(1, "torch", None), (p // 2, "torch", torch_up), (p, "torch", None)]
    if kind == "rally":
        p = rng.randint(16, 24)
        return [(1, "rally", None), (p // 2, "rally_low", None), (p, "rally", None)]
    if kind == "cheer":
        p = rng.randint(28, 40)
        return [(1, "cheer", None), (p // 2, "idle", BT.cheer_mid), (p, "cheer", None)]
    return None


def pose(model, tribe, wealth, kind, x, y, yaw, f0, f1, seed=0, props=(), size=None, extra=None):
    """a held pose, alive: crowd poses loop (torch pumps, fist pumps, cheers), others breathe"""
    x, y = nudge(x, y)
    rng = random.Random(seed * 7 + 3)
    steps = _crowd_loop(kind, rng) if extra is None else None
    if steps is None:
        steps = [(1, kind, extra), (49, kind, _breath(extra)), (97, kind, extra)]
    r = seq(model, tribe, wealth, steps, x, y, yaw, f0 - rng.randint(0, 20), f1, seed=seed, props=props, size=size)
    ALL[-1] = (r[0], f0, f1)
    return r


def _breath(extra):
    def f(arm, F):
        if extra:
            extra(arm, F)
        V.spine_bend(arm, 2.0, F); V.head_tilt(arm, 2.0, F)
    return f


def seq(model, tribe, wealth, steps, x, y, yaw, f0, f1, seed=0, loop=True, props=(), prop_frame=None, size=None,
        clamp=False):
    """keyed code poses. steps = [(frame from 1, kind, extra_fn)]"""
    root, arm, mesh, F = BT.villager(model, tribe, wealth, x, y, yaw, seed)
    if size:
        root.scale = tuple(s * size for s in root.scale)
    holds_at = A.key_sequence(root, arm, mesh, F, steps, loop=loop)
    sc = bpy.context.scene
    pf = prop_frame or steps[0][0]
    if loop or len(steps) < 2:
        sc.frame_set(pf); A.upd()
        _holds(arm, F, holds_at.get(pf, []), props, wealth, mesh)
    else:
        # one-off sequences: every pose gets its own hand props, shown only while that pose is on,
        # so things change hands at the pose change instead of passing through the fingers
        sc.frame_set(steps[0][0]); A.upd()
        _holds(arm, F, [], props, wealth, mesh)
        fr = [st[0] for st in steps]
        items = []
        for f in fr:
            for h in holds_at.get(f, []):
                if (h[0], h[1]) not in items:
                    items.append((h[0], h[1]))
        for key in items:          # each held thing separately: it stays the same object while it is held
            have = [next((h for h in holds_at.get(f, []) if (h[0], h[1]) == key), None) for f in fr]
            i = 0
            while i < len(fr):
                if have[i] is None:
                    i += 1
                    continue
                j = i
                while j + 1 < len(fr) and have[j + 1] is not None:
                    j += 1
                lo = -10 ** 6 if i == 0 else (fr[i - 1] + fr[i]) // 2
                hi = 10 ** 6 if j == len(fr) - 1 else (fr[j] + fr[j + 1]) // 2
                sc.frame_set(fr[i]); A.upd()
                before = set(COLL.all_objects)
                k, sd, c, ax, r = have[i]
                if k in ("torch", "club", "spear", "axe", "axe2", "axe_up", "fish", "fruit"):
                    c, ax, r = V.tunnel(arm, sd)
                V.build_hold(arm, (k, sd, c, ax, r), COLL, F)
                for o in set(COLL.all_objects) - before:
                    o["vis_win"] = (lo + f0 - 1, hi + f0 - 1)
                    if "hang_owner" in o:          # follows the fist by constraint, not parented: register it itself
                        ALL.append((o, f0, f1))
                i = j + 1
    if clamp:
        BT.clamp_ground_keys(root, mesh, steps[0][0], steps[-1][0])
    retime(root, f0); retime(arm, f0)
    lift(root, support_z(x, y))
    _register(root, f0, f1)
    return root, arm, mesh


def _stance_speed(root, arm, n, run=False):
    """treadmill speed (m per clip frame): the planted foot slides back over the foot's whole fore-aft range
    while it is on the ground (about 60 % of a walk cycle, 35 % of a run cycle)"""
    sc = bpy.context.scene
    yaw = root.rotation_euler.z
    fwd = Vector((math.sin(yaw), -math.cos(yaw), 0))
    rng_ = []
    for side in ("l", "r"):
        d = []
        for f in range(1, n + 1):
            sc.frame_set(f)
            d.append((arm.matrix_world @ arm.pose.bones[f"foot_{side}"].head).dot(fwd))
        rng_.append(max(d) - min(d))
    stance = 0.35 if run else 0.6
    return (sum(rng_) / 2) / (stance * n)


def walk(model, tribe, wealth, clip, path, f0, f1, seed=0, upper=None, prop_kind=None, basket=False, sack=False,
         crouch=0.0, lean=0.0, head=0.0, slow=1.0, speed=None, size=None, end_kind="auto"):
    """walk/run cycle along a polyline path [(x, y), ...] between global frames f0..f1, feet planted.
    If the walker arrives before f1 he stops: a standing actor (same person, end_kind pose) takes over."""
    path = [path[0]] + [nudge(*p) for p in path[1:]]
    (x, y) = path[0]
    d0 = Vector(path[1]) - Vector(path[0])
    yaw = math.degrees(math.atan2(d0.x, -d0.y))
    if upper:
        root, arm, mesh, F = BT.overlay_walk(model, tribe, clip, x, y, COLL, upper, prop_kind=prop_kind, yaw=yaw, seed=seed,
                                             wealth=wealth, basket=basket, sack=sack, crouch=crouch, lean=lean, head=head, slow=slow)
    else:
        root, arm, mesh, F = BT.loco(model, tribe, clip, x, y, COLL, yaw=yaw, seed=seed, wealth=wealth)
    if size:
        root.scale = tuple(s * size for s in root.scale)
    act = arm.animation_data.action
    n = int(act.frame_range[1])
    v = speed if speed is not None else _stance_speed(root, arm, n, 'Run' in clip)     # metres per clip frame
    if v < 0.008:        # measurement failed: use the clip's nominal pace
        v = 0.085 if "Run" in clip else 0.021
    REPORT.append(f"walk {model} {clip}: {v * 30:.2f} m/s")
    retime(arm, f0, CLIP_TO_SCENE)
    v_scene = v / CLIP_TO_SCENE
    bpy.context.scene.frame_set(1)
    base_z = root.location.z
    cb = A.channelbag(root)
    if cb:      # drop the clip-time ground keys: the path keys below carry the height
        for fc in [fc for fc in cb.fcurves if fc.data_path == "location"]:
            cb.fcurves.remove(fc)
    # root rides along the path at the stride speed
    segs = [(Vector(path[i]), Vector(path[i + 1])) for i in range(len(path) - 1)]
    total = sum((b - a).length for a, b in segs)
    for f in range(f0, f1 + 1, 3):
        s = min(total, (f - f0) * v_scene)
        acc = 0.0
        for a, b in segs:
            L = (b - a).length
            if acc + L >= s or (a, b) == segs[-1]:
                t = min(1.0, (s - acc) / max(1e-6, L)); p = a.lerp(b, t); d = (b - a).normalized(); break
            acc += L
        root.location = (p.x, p.y, base_z + W.height(p.x, p.y))
        root.rotation_euler = (0, 0, math.atan2(d.x, -d.y))
        root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", index=2, frame=f)
    for fc in _fcurves(root):
        if fc.data_path in ("location", "rotation_euler"):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
            for m in list(fc.modifiers):
                fc.modifiers.remove(m)
    arrive = f0 + int(math.ceil(total / max(1e-6, v_scene)))
    if arrive < f1 - 6 and end_kind:
        if end_kind == "auto":
            end_kind = ("torch" if prop_kind == "torch" else "carry" if basket else "sack" if sack
                        else "sneak" if upper is BT.up_sneak else "idle" if not (lean or head) else "poor")
        a, b = segs[-1]; d = (b - a).normalized()
        _register(root, f0, arrive)
        if end_kind in ("carry",):
            stop = pose(model, tribe, wealth, end_kind, b.x, b.y, math.degrees(math.atan2(d.x, -d.y)), arrive + 1, f1, seed=seed, props=("basket",), size=size)
        else:
            stop = pose(model, tribe, wealth, end_kind, b.x, b.y, math.degrees(math.atan2(d.x, -d.y)), arrive + 1, f1, seed=seed, size=size)
        STOPS[arm] = (stop, arrive)
        return root, arm, mesh, stop
    _register(root, f0, f1)
    return root, arm, mesh


def prop(me, x, y, rz=0.0, f0=None, f1=None, dz=0.0, scale=1.0, name=None):
    o = W.place(me, (x, y, W.height(x, y) + dz), rz, COLL, scale, name)
    if f0 is not None:
        ALL.append((o, f0, f1))
    return o


def key_visibility(margin=0):
    """each registered actor/prop renders only inside its frame range (children included)"""
    for root, f0, f1 in ALL:
        for o in descendants(root):
            a0, a1 = f0, f1
            if "vis_win" in o:
                a0, a1 = max(f0, int(o["vis_win"][0])), min(f1, int(o["vis_win"][1]) - 1)
                if a0 > a1:
                    a0, a1 = 10 ** 6, 10 ** 6   # never on inside its actor's range
            for f, hide in ((0, True), (a0 - margin, False), (a1 + 1 + margin, True)):
                o.hide_render = hide; o.hide_viewport = hide
                o.keyframe_insert("hide_render", frame=max(0, f)); o.keyframe_insert("hide_viewport", frame=max(0, f))
            for fc in _fcurves(o):
                if fc.data_path in ("hide_render", "hide_viewport"):
                    for kp in fc.keyframe_points:
                        kp.interpolation = "CONSTANT"


def remove_actor(root):
    """take a built actor out again (used to rebuild one once its partner's hands are known)"""
    names = {root.name} | {c.name for c in root.children_recursive}
    objs = [root] + list(root.children_recursive)
    objs += [o for o in bpy.data.objects if o.get("hang_owner") in names and o not in objs]
    ALL[:] = [e for e in ALL if e[0] not in objs]
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)


def fist_world(arm, side, frame):
    """world centre of a fist at a (global) frame"""
    bpy.context.scene.frame_set(frame); bpy.context.view_layer.update()
    return V.tunnel(arm, side)[0]


def to_local(P, x, y, yaw):
    """a world point in the frame of an actor standing at x, y facing yaw (as grip_at / hug_at take it)"""
    F = Matrix.Rotation(math.radians(yaw), 3, "Z")
    return tuple(F.transposed() @ (P - Vector((x, y, support_z(x, y)))))
