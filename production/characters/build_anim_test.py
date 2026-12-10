"""Sandbox 06 · animation test file.
Rows of villagers, each looping one animation, with a label above it.
  python build_anim_test.py --out DIR [--rows loco_m,loco_f,daily,work,revolt,ground]
Saves DIR/sandbox06_anim_test.blend and prints a ground-contact / pose-check report.
"""
import argparse, math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_style_test as B
import ue_villager as U
import ue_villager2 as V
import ue_anim as A

REPORT = []
GAP = 2.0       # metres between villagers in a row
ROW = 12.0      # metres between rows (row cameras must not see the next row)
LABELS = []


def scene_setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    B._mats.clear(); U._mat_cache.clear(); A._anim_cache.clear()
    sc = bpy.context.scene
    sc.render.fps = 30
    sc.frame_start, sc.frame_end = 1, 240
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    world = bpy.data.worlds.new("World"); sc.world = world; world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.32, 0.42, 0.55, 1); bg.inputs["Strength"].default_value = 0.6
    coll = sc.collection
    g = bmesh.new(); bmesh.ops.create_grid(g, x_segments=1, y_segments=1, size=80)
    B.mesh_obj("Ground", g, B.mat("ground", (0.36, 0.48, 0.28), painted=False, rough=1.0), coll=coll)
    B.sun((math.radians(50), 0, math.radians(-35)), 3.0, (1.0, 0.93, 0.80), coll)
    B.sun((math.radians(70), 0, math.radians(150)), 1.2, (0.6, 0.75, 1.0), coll)
    return coll


def label(text, x, y, coll, sub=None):
    cu = bpy.data.curves.new("label", "FONT"); cu.body = text; cu.size = 0.22; cu.align_x = "CENTER"
    o = bpy.data.objects.new("LABEL " + text, cu); coll.objects.link(o)
    o.location = (x, y + 0.6, 2.35); o.rotation_euler = (math.radians(80), 0, 0)
    o.data.materials.append(B.mat("label", (1.0, 0.75, 0.3), painted=False, emit=1.0))
    if sub:
        cu2 = bpy.data.curves.new("sub", "FONT"); cu2.body = sub; cu2.size = 0.13; cu2.align_x = "CENTER"
        o2 = bpy.data.objects.new("LABEL " + text + " sub", cu2); coll.objects.link(o2)
        o2.location = (x, y + 0.6, 2.12); o2.rotation_euler = (math.radians(80), 0, 0)
        o2.data.materials.append(B.mat("label2", (0.55, 1.0, 0.8), painted=False, emit=0.8))


def row_title(text, y, coll, x0):
    cu = bpy.data.curves.new("row", "FONT"); cu.body = text; cu.size = 0.4; cu.align_x = "RIGHT"
    o = bpy.data.objects.new("ROW " + text, cu); coll.objects.link(o)
    o.location = (x0 - 1.2, y, 1.0); o.rotation_euler = (math.radians(80), 0, 0)
    o.data.materials.append(B.mat("rowlabel", (1.0, 1.0, 1.0), painted=False, emit=1.2))


def villager(model, tribe, wealth, x, y, yaw=20, seed=1):
    root, arm, mesh = U.load(model)
    root.location = (x, y, 0); root.rotation_euler = (0, 0, math.radians(yaw)); A.upd()
    V.recolor(mesh, tribe, U.SKINS[seed % len(U.SKINS)], __import__("random").Random(seed))
    F = Matrix.Rotation(math.radians(yaw), 3, "Z")
    return root, arm, mesh, F


def necklace(arm, mesh, wealth, F, coll):
    bvh = V.body_bvh(mesh)
    V.necklace(arm, mesh, bvh, wealth, coll, F)
    if wealth == 3:
        V.pouch(arm, mesh, bvh, coll, F)


def loco(model, tribe, clip, x, y, coll, yaw=20, seed=1, wealth=1, lift=True, chain=None):
    root, arm, mesh, F = villager(model, tribe, wealth, x, y, yaw, seed)
    n = A.bake_loco(root, arm, clip)
    if chain:   # e.g. jump followed by land
        n += A.bake_loco(root, arm, chain, start=n + 1)
    A.loop_action(arm)
    # contact: lift the whole body by the deepest dip so no frame sinks into the ground
    low = min_z(mesh, range(1, n + 1, 2))
    if lift and low < -0.08:
        clamp_ground_keys(root, mesh, 1, n)
        REPORT.append(f"{model}/{clip}: deep dip {low:+.3f} m -> height keyed per frame")
        low = 0.0
    elif lift and low < -0.004:
        root.location.z = -low
    REPORT.append(f"{model}/{clip}{'+' + chain if chain else ''}: {n} frames, lowest {low:+.3f} m" + (f" -> lifted {-low:.3f} m" if lift and low < -0.004 else ""))
    bpy.context.scene.frame_set(1)
    necklace(arm, mesh, wealth, F, coll)
    return root, arm, mesh, F


def lowest_at(mesh):
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh()
    z = min((mesh.matrix_world @ v.co).z for v in me.vertices); ev.to_mesh_clear()
    return z


def clamp_ground_keys(root, mesh, f0, f1):
    """key the villager's height on every frame so no part of the body goes below the ground"""
    sc = bpy.context.scene
    zs = {}
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        zs[f] = root.location.z - min(0.0, lowest_at(mesh))
    cb = A.channelbag(root)
    if cb:
        for fc in list(cb.fcurves):
            if fc.data_path == "location" and fc.array_index == 2:
                cb.fcurves.remove(fc)
    for f, z in zs.items():
        root.location.z = z
        root.keyframe_insert("location", index=2, frame=f)
    A.set_interp(root, "LINEAR"); A.loop_action(root)


def min_z(mesh, frames):
    sc = bpy.context.scene
    worst = 9
    for f in frames:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh()
        worst = min(worst, min((mesh.matrix_world @ v.co).z for v in me.vertices)); ev.to_mesh_clear()
    return worst


def coded(model, tribe, wealth, seq, x, y, coll, yaw=20, seed=1, props=(), prop_frame=None, root_rot=None, check=True):
    """seq = [(frame, kind, extra_fn)]; props built from the holds of prop_frame's pose"""
    root, arm, mesh, F = villager(model, tribe, wealth, x, y, yaw, seed)
    holds_at = A.key_sequence(root, arm, mesh, F, seq)
    sc = bpy.context.scene
    pf = prop_frame or seq[0][0]
    sc.frame_set(pf); A.upd()
    for h in holds_at.get(pf, []):
        k, s, c, ax, r = h
        if k in ("torch", "club", "spear", "axe", "axe2", "axe_up", "fish", "fruit"):
            c, ax, r = V.tunnel(arm, s)
        V.build_hold(arm, (k, s, c, ax, r), coll, F)
    if "basket" in props:
        V.basket(arm, mesh, V.body_bvh(mesh), coll, F)
    necklace(arm, mesh, wealth, F, coll)
    if root_rot:
        root.rotation_euler = root_rot
    if check:
        frames = range(seq[0][0], seq[-1][0] + 1, 3)
        low = min_z(mesh, frames)
        if low < -0.01:
            clamp_ground_keys(root, mesh, seq[0][0], seq[-1][0])
            low2 = min_z(mesh, range(seq[0][0], seq[-1][0] + 1))
            REPORT.append(f"{model}/{'→'.join(k or 'rest' for _, k, _ in seq)}: dipped {low:+.3f} m in transition -> height keyed per frame, now {low2:+.3f} m")
        else:
            REPORT.append(f"{model}/{'→'.join(k or 'rest' for _, k, _ in seq)}: lowest {low:+.3f} m over the loop")
    return root, arm, mesh, F


def overlay_walk(model, tribe, clip, x, y, coll, upper, prop_kind=None, yaw=20, seed=1, wealth=1, basket=False, sack=False,
                 crouch=0.0, lean=0.0, head=0.0, slow=1.0):
    """walk cycle on the legs + a code pose on the arms, re-solved every frame.
    crouch/lean: lower the pelvis and bend forward while every foot stays exactly where the walk put it."""
    root, arm, mesh, F = loco(model, tribe, clip, x, y, coll, yaw, seed, wealth)
    sc = bpy.context.scene
    act = arm.animation_data.action
    n = int(act.frame_range[1])
    prev = {}
    arm_bones = [pb.name for pb in arm.pose.bones if any(t in pb.name for t in ("clavicle", "upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"))]
    key_bones = [pb.name for pb in arm.pose.bones] if (crouch or lean or head) else arm_bones
    for f in range(1, n + 1):
        sc.frame_set(f)
        for pb in arm.pose.bones:
            pb.scale = (1.0, 1.0, 1.0)
        A.upd()
        if crouch or lean or head:
            feet = {}
            for s in ("l", "r"):
                feet[s] = (V.head_w(arm, f"foot_{s}"), (arm.matrix_world @ arm.pose.bones[f"foot_{s}"].matrix).to_3x3().normalized().to_quaternion(),
                           (arm.matrix_world @ arm.pose.bones[f"ball_{s}"].matrix).to_3x3().normalized().to_quaternion(), V.head_w(arm, f"calf_{s}") - V.head_w(arm, f"thigh_{s}"))
            if crouch:
                V.pelvis_drop(arm, crouch)
            for s in ("l", "r"):
                ank, qf, qb, kdir = feet[s]
                sx = 1 if s == "l" else -1
                V.leg_ik(arm, s, ank, F @ Vector((sx * 0.35, -1, 0)))   # knees forward and a little out (no knock-knees)
                for b, q in ((f"foot_{s}", qf), (f"ball_{s}", qb)):
                    pb = arm.pose.bones[b]
                    cur = arm.matrix_world @ pb.matrix
                    M = q.to_matrix().to_4x4(); M.translation = cur.translation
                    sc_ = cur.to_scale(); M = M @ Matrix.Diagonal((*sc_, 1.0))
                    pb.matrix = arm.matrix_world.inverted() @ M; pb.scale = (1.0, 1.0, 1.0); A.upd()
            if lean:
                V.spine_bend(arm, lean, F)
            if head:
                V.head_tilt(arm, head, F)
        upper(arm, F)
        A.upd()
        for name in key_bones:
            pb = arm.pose.bones[name]
            loc, rot, _ = pb.matrix_basis.decompose()
            if name in prev and prev[name].dot(rot) < 0:
                rot.negate()
            prev[name] = rot.copy()
            pb.rotation_quaternion = rot; pb.location = loc
            pb.keyframe_insert("rotation_quaternion", frame=f, group=name)
            pb.keyframe_insert("location", frame=f, group=name)
    A.loop_action(arm)
    if slow != 1.0:   # stretch the cycle in time (creeping)
        cb = A.channelbag(arm)
        for fc in cb.fcurves:
            for kp in fc.keyframe_points:
                for attr in ("co", "handle_left", "handle_right"):
                    v = getattr(kp, attr); v.x = 1 + (v.x - 1) * slow
            fc.update()
        REPORT.append(f"{model}: {clip} slowed x{slow} -> {round((n - 1) * slow) + 1} frame cycle")
    sc.frame_set(1); A.upd()
    if prop_kind:
        c, ax, r = V.tunnel(arm, "r")
        V.build_hold(arm, (prop_kind, "r", c, ax, r), coll, F)
    if basket:
        V.basket(arm, mesh, V.body_bvh(mesh), coll, F)
    if sack:
        grain_sack(arm, F, coll)
    return root, arm, mesh, F


def grain_sack(arm, F, coll):
    """grain sack on the left shoulder: the full body hangs down the back, the gathered mouth runs over the
    top of the shoulder and down the chest into the left fist (frame 1 pose; everything rides on spine_05)"""
    sh = V.head_w(arm, "upperarm_l"); cl = V.head_w(arm, "clavicle_l")
    top = cl.lerp(sh, 0.6)                       # point on the shoulder between neck and shoulder joint
    c, ax, r = V.tunnel(arm, "l")               # the fist that holds the mouth
    body_c = top + F @ Vector((0.0, 0.21, -0.2))
    bm = bmesh.new(); sp = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in sp["verts"]:
        z = v.co.z
        # pear shape: fuller at the bottom, tapering into the neck at the top
        w = 1.0 + 0.15 * (-z) if z < 0 else 1.0 - 0.45 * z
        v.co = Vector((v.co.x * 0.16 * w, v.co.y * 0.12 * w, z * 0.25))
    bmesh.ops.rotate(bm, cent=Vector(), matrix=(F @ Matrix.Rotation(math.radians(-12), 3, "X")).to_4x4(), verts=bm.verts[:])
    bmesh.ops.translate(bm, vec=body_c, verts=bm.verts[:])
    o = V.new_obj("sack", bm, V.flat_mat("grain", (0.85, 0.70, 0.40)), coll); V.bone_parent(o, arm, "spine_05")
    # the mouth: a tapering cloth tube from the top of the sack, over the shoulder, to the fist
    up = Vector((0, 0, 1))
    pts = [body_c + F @ Vector((0, -0.02, 0.2)),
           top + F @ Vector((0, 0.07, 0.07)),
           top + up * 0.085,
           top + F @ Vector((0.0, -0.08, 0.05)),
           c + (top - c) * 0.35 + F @ Vector((0, -0.03, 0)),
           c]
    radii = [0.07, 0.05, 0.042, 0.038, 0.034, 0.03]
    cu = bpy.data.curves.new("sack_mouth", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 1.0; cu.bevel_resolution = 2
    spl = cu.splines.new("BEZIER"); spl.bezier_points.add(len(pts) - 1)
    for bp, p, rad in zip(spl.bezier_points, pts, radii):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"; bp.radius = rad
    so = bpy.data.objects.new("sack_mouth", cu); coll.objects.link(so)
    so.data.materials.append(V.flat_mat("grain", (0.85, 0.70, 0.40)))
    V.bone_parent(so, arm, "spine_05")
    # a knot where the fist closes
    bm = bmesh.new(); k = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.035)
    bmesh.ops.translate(bm, vec=c + ax * 0.05, verts=k["verts"])
    ko = V.new_obj("sack_knot", bm, V.flat_mat("grain", (0.85, 0.70, 0.40)), coll); V.bone_parent(ko, arm, "hand_l")


# ---------- upper-body layers for walking
def up_carry(arm, F):
    for s, sx in (("l", 1), ("r", -1)):
        sh = V.head_w(arm, f"upperarm_{s}")
        V.fist(arm, s, 0.9)
        V.place_hand(arm, s, sh + F @ Vector((-sx * 0.07, -0.16, -0.14)), F @ Vector((sx * 0.6, 0.6, -1)))


def up_torch(arm, F):
    sh = V.head_w(arm, "upperarm_r")
    V.fist(arm, "r")
    V.place_fist(arm, "r", sh + F @ Vector((-0.24, -0.3, 0.08)), F @ Vector((0, -0.1, 1)), F @ Vector((-0.3, 0.6, -1)))


def up_sack(arm, F):
    sh = V.head_w(arm, "upperarm_l")
    V.fist(arm, "l", 1.0)
    # fist at the front of the chest below the shoulder, knuckles forward, elbow down and a little out
    V.place_fist(arm, "l", sh + F @ Vector((-0.04, -0.17, -0.16)), F @ Vector((0.1, 0.2, 1)), F @ Vector((0.5, -0.2, -1)))
    V.hang_arm(arm, "r", F)


def up_sneak(arm, F):
    """thief creeping: one hand reaching forward low, the other held back for balance"""
    sr = V.head_w(arm, "upperarm_r"); sl = V.head_w(arm, "upperarm_l")
    # both hands raised in front of the chest, wrists loose, elbows out: the cartoon tip-toe creep
    for side, sx, sh in (("r", -1, sr), ("l", 1, sl)):
        V.place_hand(arm, side, sh + F @ Vector((-sx * 0.03, -0.3, -0.2)), F @ Vector((sx * 1, 0.4, -0.5)))
        V.palm_to(arm, side, F @ Vector((0, 0.3, -1)))
        V.fist(arm, side, 0.5)


# ---------- custom extras
def cheer_mid(arm, F):
    """in-between for the cheer: fists come up in front of the chest, elbows out-down,
    so the arms rise through the front instead of swinging out sideways (no T-pose)"""
    V.spine_bend(arm, -3, F)
    for s, sx in (("l", 1), ("r", -1)):
        sh = V.head_w(arm, f"upperarm_{s}")
        V.arm_ik(arm, s, sh + F @ Vector((sx * 0.1, -0.36, -0.12)), F @ Vector((sx * 1, 0.2, -1)))
        V.fist(arm, s, 1.0)


def cheer_high(arm, F):
    """second in-between: fists rise in front of the forehead, still forward of the body"""
    V.spine_bend(arm, -5, F)
    for s, sx in (("l", 1), ("r", -1)):
        sh = V.head_w(arm, f"upperarm_{s}")
        V.arm_ik(arm, s, sh + F @ Vector((sx * 0.14, -0.3, 0.36)), F @ Vector((sx * 1, 0.3, -0.5)))
        V.fist(arm, s, 1.0)



def hands_out(arm, F):
    """in-between for sit <-> collapse: hands come off the knees and move out past the thighs,
    so the arms never cut through the legs on the way to (or from) the ground"""
    for s, sx in (("l", 1), ("r", -1)):
        hip = V.head_w(arm, f"thigh_{s}"); knee = V.head_w(arm, f"calf_{s}")
        tgt = hip.lerp(knee, 0.45) + F @ Vector((sx * 0.3, 0, 0))
        tgt.z = max(tgt.z, 0.3)
        V.place_hand(arm, s, tgt, F @ Vector((sx * 1, 0.5, -0.3)))
        V.fist(arm, s, 0.3)


def look(deg):
    def f(arm, F):
        V.rot_world(arm, "head", __import__("mathutils").Quaternion(Vector((0, 0, 1)), math.radians(deg)))
    return f


def shell_hand_off(x, y, coll):
    """two villagers: one offers a shell, the other takes it (the shell changes hands at frame 45)"""
    gx, tx = x - 0.5, x + 0.5
    giver = coded("Bill04", "gardener", 1, [(1, "idle", None), (20, "offer", None), (55, "offer", None), (75, "idle", None)],
                  gx, y, coll, yaw=90, seed=3, check=False)
    groot, garm, gmesh, gF = giver
    sc = bpy.context.scene
    sc.frame_set(40); A.upd()
    n = V.palm_normal(garm, "r"); m = V.head_w(garm, "middle_01_r"); h = V.head_w(garm, "hand_r")
    shell_pos = m - (m - h) * 0.35 + n * 0.03
    bm = bmesh.new(); V.shell_bm(bm, shell_pos, n, 0.04)
    s1 = V.new_obj("shell_on_giver", bm, V.flat_mat("shell", U.SHELL, rough=0.3, emit=0.35), coll); V.bone_parent(s1, garm, "hand_r")

    def take(arm, F):
        V.spine_bend(arm, 7, F)
        V.fist(arm, "r", 0.4)
        V.place_hand(arm, "r", shell_pos + Vector((0, 0, 0.05)), F @ Vector((-1, 0.4, -0.6)))
        V.palm_to(arm, "r", Vector((0, 0, -1)))
        V.hang_arm(arm, "l", F)   # the free arm rests at the side (not the rig's T-pose)
    taker = coded("Bill11", "fisher", 0, [(1, "idle", None), (25, "idle", None), (42, "idle", take), (58, "idle", take), (75, "idle", None)],
                  tx, y, coll, yaw=-90, seed=7, check=False)
    troot, tarm, tmesh, tF = taker
    sc.frame_set(45); A.upd()
    n2 = V.palm_normal(tarm, "r"); m2 = V.head_w(tarm, "middle_01_r")
    bm = bmesh.new(); V.shell_bm(bm, m2 + n2 * 0.035, n2, 0.04)
    s2 = V.new_obj("shell_on_taker", bm, V.flat_mat("shell", U.SHELL, rough=0.3, emit=0.35), coll); V.bone_parent(s2, tarm, "hand_r")
    # visibility switch, looping with the 75-frame cycle
    for obj, vis in ((s1, ((1, True), (44, True), (45, False), (74, False), (75, True))), (s2, ((1, False), (44, False), (45, True), (74, True), (75, False)))):
        for fr, on in vis:
            obj.hide_viewport = not on; obj.hide_render = not on
            obj.keyframe_insert("hide_viewport", frame=fr); obj.keyframe_insert("hide_render", frame=fr)
        A.set_interp(obj, "CONSTANT"); A.loop_action(obj)
    REPORT.append("shell hand-off: shell switches from giver to taker at frame 45 (loops every 74 frames)")


def axe_log_under_blade(arm, coll, F, strike_frame=11):
    """an upright round of firewood standing where the blade lands: its top is the blade's lowest point at the strike"""
    sc = bpy.context.scene
    head = next(o for o in bpy.data.objects if o.name.startswith("axe_head") and o.parent == arm)
    sc.frame_set(strike_frame); A.upd()
    dg = bpy.context.evaluated_depsgraph_get(); ev = head.evaluated_get(dg)
    pts = [ev.matrix_world @ v.co for v in ev.data.vertices]
    low = min(pts, key=lambda p: p.z)
    h = max(0.22, low.z + 0.015)    # blade bites 1.5 cm into the top
    R = 0.15
    bm = bmesh.new(); r = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=R, radius2=R * 0.96, depth=h)
    bmesh.ops.translate(bm, vec=Vector((0, 0, h / 2)), verts=r["verts"])
    o = V.new_obj("firewood", bm, V.flat_mat("bark", (0.33, 0.21, 0.11)), coll)
    o.data.materials.append(V.flat_mat("end_grain", (0.80, 0.62, 0.38)))
    for fc in o.data.polygons:
        if fc.normal.z > 0.9:
            fc.material_index = 1
    o.location = (low.x, low.y, 0)
    # clearance between the round and the legs over the whole swing
    gap = 9
    for f in range(1, 47, 3):
        sc.frame_set(f); A.upd()
        for b in ("calf_l", "calf_r", "foot_l", "foot_r", "ball_l", "ball_r"):
            p = V.head_w(arm, b); gap = min(gap, (Vector((p.x, p.y)) - Vector((low.x, low.y))).length - R)
    REPORT.append(f"chop: closest leg joint to the firewood surface {gap:.2f} m")
    sc.frame_set(1)
    REPORT.append(f"chop: blade lowest point at the strike z={low.z:.2f} m -> firewood round {h:.2f} m tall under it")


# ---------- rows
def build(rows):
    coll = scene_setup()
    y = 0.0
    cams = []
    xrow = [0.0]

    def nextrow(title, items):
        x0 = xrow[0]
        row_title(title, y, coll, x0)
        for i, (lab, sub, fn) in enumerate(items):
            x = x0 + i * GAP
            fn(x, y)
            label(lab, x, y, coll, sub)
        cams.append((title, x0, len(items)))
        xrow[0] += len(items) * GAP + 24.0

    def swim(x, y):
        r = coded("Bill03", "fisher", 0, [(1, "swim", None), (9, "swim_out", None), (16, "swim_in", None), (21, "swim_kick", None), (26, "swim", None), (40, "swim", None)], x, y, coll, yaw=0, seed=4, check=False)
        root = r[0]
        cb = A.channelbag(root)
        if cb:
            for fc in list(cb.fcurves):
                if fc.data_path == "location":
                    cb.fcurves.remove(fc)
        root.location = (x, y + 0.9, 0.35)  # placed by coded() at x
        root.rotation_euler = (math.radians(90), 0, 0)
        REPORT.append("swim: body horizontal at 0.35 m (shown above the ground for review; the reef scene puts it under water)")

    if "loco_m" in rows:
        nextrow("Men · locomotion (UE clips)", [
            ("Idle", "MM_Idle", lambda x, y: loco("Bill09", "forester", "MM_Idle", x, y, coll, seed=1, wealth=2)),
            ("Walk", "MM_Walk_InPlace", lambda x, y: loco("Bill01", "forester", "MM_Walk_InPlace", x, y, coll, yaw=60, seed=2)),
            ("Walk fwd", "MM_Walk_Fwd", lambda x, y: loco("Bill02", "fisher", "MM_Walk_Fwd", x, y, coll, yaw=60, seed=3, wealth=0)),
            ("Run", "MM_Run_Fwd", lambda x, y: loco("Bill04", "gardener", "MM_Run_Fwd", x, y, coll, yaw=60, seed=4)),
            ("Jump + land", "MM_Jump → MM_Land", lambda x, y: loco("Bill05", "fisher", "MM_Jump", x, y, coll, yaw=40, seed=5, chain="MM_Land")),
        ])
    if "loco_f" in rows:
        nextrow("Women · locomotion (UE clips)", [
            ("Idle", "MF_Idle", lambda x, y: loco("BillW02", "gardener", "MF_Idle", x, y, coll, seed=1, wealth=2)),
            ("Walk", "MF_Walk_Fwd", lambda x, y: loco("BillW01", "fisher", "MF_Walk_Fwd", x, y, coll, yaw=60, seed=2)),
            ("Run", "MF_Run_Fwd", lambda x, y: loco("BillW03", "forester", "MF_Run_Fwd", x, y, coll, yaw=60, seed=3)),
            ("Walk + basket", "MF walk · arms by code", lambda x, y: overlay_walk("BillW04", "gardener", "MF_Walk_Fwd", x, y, coll, up_carry, yaw=60, seed=4, basket=True)),
        ])
    if "daily" in rows:
        def give_take(x, y):
            shell_hand_off(x, y, coll)
        nextrow("Daily life · code poses", [
            ("Hunger slump", "stand → poor → stand", lambda x, y: coded("Bill03", "fisher", 0, [(1, "idle", None), (30, "poor", None), (80, "poor", None), (110, "idle", None)], x, y, coll, seed=1)),
            ("Rich stance", "stand → fists on hips", lambda x, y: coded("Bill09", "forester", 3, [(1, "idle", None), (25, "rich", None), (85, "rich", None), (110, "idle", None)], x, y, coll, seed=2)),
            ("Eat", "fruit to mouth, loop", lambda x, y: coded("Bill08", "fisher", 1, [(1, "eat_low", None), (14, "eat", None), (30, "eat", None), (44, "eat_low", None), (70, "eat_low", None)], x, y, coll, seed=3, prop_frame=14)),
            ("Point", "stand → point", lambda x, y: coded("Bill05", "forester", 2, [(1, "idle", None), (20, "point", None), (70, "point", None), (90, "idle", None)], x, y, coll, seed=4)),
            ("Cheer", "arms up and down", lambda x, y: coded("BillW03", "gardener", 1, [(1, "idle", None), (6, "idle", cheer_mid), (10, "idle", cheer_high), (15, "cheer", None), (20, "idle", cheer_high), (24, "idle", cheer_mid), (29, "idle", None), (34, "idle", cheer_mid), (38, "idle", cheer_high), (44, "cheer", None), (52, "idle", cheer_high), (58, "idle", cheer_mid), (70, "idle", None)], x, y, coll, seed=5)),
            ("Give / take", "a shell changes hands", give_take),
        ])
    if "work" in rows:
        def chop(x, y):
            r = coded("Bill02", "forester", 1, [(1, "chop", None), (7, "chop_high", None), (11, "chop_strike", None), (22, "chop_strike", None), (33, "chop_mid", None), (46, "chop", None)],
                      x, y, coll, yaw=35, seed=1, prop_frame=1)
            axe_log_under_blade(r[1], coll, r[3])
        nextrow("Work · code poses", [
            ("Split firewood", "wind-up → strike, loop", chop),
            ("Guard", "spear, looks around", lambda x, y: coded("Bill12", "forester", 1, [(1, "guard", None), (30, "guard", look(35)), (60, "guard", None), (90, "guard", look(-35)), (120, "guard", None)], x, y, coll, seed=2, prop_frame=1)),
            ("Axe at rest", "hand axe, idle", lambda x, y: coded("Bill01", "forester", 2, [(1, "axe_rest", None), (60, "axe_rest", look(20)), (120, "axe_rest", None)], x, y, coll, seed=3, prop_frame=1)),
            ("Walk + basket", "MM_Walk_Fwd · arms by code", lambda x, y: overlay_walk("Bill08", "gardener", "MM_Walk_Fwd", x, y, coll, up_carry, yaw=60, seed=4, basket=True)),
            ("Walk + sack", "MM_Walk_Fwd · arm by code", lambda x, y: overlay_walk("Bill03", "forester", "MM_Walk_Fwd", x, y, coll, up_sack, yaw=60, seed=5, sack=True)),
        ])
    if "revolt" in rows:
        nextrow("Revolt · code poses", [
            ("Rally", "fist pumps", lambda x, y: coded("Bill05", "fisher", 0, [(1, "rally_low", None), (10, "rally", None), (20, "rally_low", None), (30, "rally", None), (40, "rally_low", None)], x, y, coll, seed=1)),
            ("Torch walk", "MM_Walk_Fwd · torch by code", lambda x, y: overlay_walk("Bill12", "fisher", "MM_Walk_Fwd", x, y, coll, up_torch, prop_kind="torch", yaw=60, seed=2, wealth=0)),
            ("Torch run", "MM run · torch by code", lambda x, y: overlay_walk("Bill11", "gardener", "MM_Run_Fwd", x, y, coll, up_torch, prop_kind="torch", yaw=60, seed=3, wealth=0)),
            ("Sneak (thief)", "MM_Walk_Fwd crouched, slowed", lambda x, y: overlay_walk("Bill04", "fisher", "MM_Walk_Fwd", x, y, coll, up_sneak, yaw=60, seed=4, wealth=0, crouch=0.16, lean=26, head=-22, slow=1.6)),
            ("Torch (woman)", "MF walk · torch by code", lambda x, y: overlay_walk("BillW02", "fisher", "MF_Walk_Fwd", x, y, coll, up_torch, prop_kind="torch", yaw=60, seed=5, wealth=0)),
        ])
    if "ground" in rows:
        nextrow("Ground · code poses", [
            ("Sit down", "stand → sit → stand", lambda x, y: coded("Bill09", "fisher", 1, [(1, "idle", None), (35, "sit", None), (90, "sit", None), (125, "idle", None)], x, y, coll, yaw=40, seed=1)),
            ("Kneel", "stand → kneel → stand", lambda x, y: coded("Bill11", "gardener", 1, [(1, "idle", None), (35, "kneel", None), (90, "kneel", None), (125, "idle", None)], x, y, coll, yaw=60, seed=2)),
            ("Starving", "sit → collapse", lambda x, y: coded("Bill04", "fisher", 0, [(1, "sit", None), (14, "sit", hands_out), (35, "collapse", None), (95, "collapse", None), (112, "sit", hands_out), (125, "sit", None)], x, y, coll, yaw=40, seed=3)),
            ("Swim", "breaststroke · arms + frog kick", lambda x, y: swim(x, y)),
        ])

    # cameras: one per row + an overview
    for title, x0, n in cams:
        c = bpy.data.cameras.new("Cam " + title); c.lens = 35
        o = bpy.data.objects.new("CAM · " + title, c); coll.objects.link(o)
        cx = x0 + (n - 1) * GAP / 2
        dist = 3.2 + n * GAP * 0.75
        o.location = (cx, -dist, 2.3); o.rotation_euler = (math.radians(84), 0, 0)
    total_w = xrow[0]
    c = bpy.data.cameras.new("Cam overview"); c.type = "ORTHO"; c.ortho_scale = total_w
    o = bpy.data.objects.new("CAM · Overview", c); coll.objects.link(o)
    o.location = (total_w / 2 - 12, -30, 25); o.rotation_euler = (math.radians(50), 0, 0)
    bpy.context.scene.camera = bpy.data.objects["CAM · " + cams[0][0]]
    # hide the helper rigs that carry the UE clips
    for ob in bpy.data.objects:
        if ob.name.startswith("ANIMSRC_") or (ob.type == "ARMATURE" and ob.parent and ob.parent.name.startswith("ANIMSRC_")):
            ob.hide_viewport = True; ob.hide_render = True
    bpy.context.scene.frame_set(1)


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="anim_test")
    ap.add_argument("--rows", default="loco_m,loco_f,daily,work,revolt,ground")
    a = ap.parse_args(argv)
    build(a.rows.split(","))
    os.makedirs(a.out, exist_ok=True)
    path = os.path.abspath(os.path.join(a.out, "sandbox06_anim_test.blend"))
    import review_cut; review_cut.apply()
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("SAVED", path)
    print("REPORT\n" + "\n".join(REPORT))
