"""Sandbox 06 villagers v2: IK-placed hands, real fist grips, more poses, female models.
Reuses loading / colours / necklace / basket from ue_villager.
Held props: the hand is placed by two-bone IK, the fingers close into a fist, the forearm twists and the
wrist bends so the fist's tunnel lines up with the handle, and the handle is built through that tunnel.
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Quaternion
import ue_villager as U
from ue_villager import (flat_mat, upd, head_w, rot_world, palm_normal, body_bvh, surface, bone_parent, new_obj,
                         shell_bm, necklace, pouch, basket, SHELL, SKINS, TRIBES)

MODELS_M = U.MODELS
MODELS_F = ["BillW01", "BillW02", "BillW03", "BillW04"]
FINGERS = ("index", "middle", "ring", "pinky")


def recolor(mesh, tribe, skin, rng):
    shorts, accent = TRIBES[tribe]
    jit = lambda c, k: tuple(min(1, max(0, x * (1 + rng.uniform(-k, k)))) for x in c)
    mw = mesh.matrix_world
    for i, slot in enumerate(mesh.material_slots):
        nm = slot.material.name
        zs = [(mw @ p.center).z for p in mesh.data.polygons if p.material_index == i]
        if not zs:
            continue
        lo, hi = min(zs), max(zs)
        if nm.startswith("MI_002_2"):
            slot.material = flat_mat("skin", skin, rough=0.65)
        elif hi < 1.2 and lo > 0.4 and hi - lo > 0.15:           # shorts / skirt
            slot.material = flat_mat("shorts_" + tribe, jit(shorts, 0.08), rough=0.9)
        elif nm.startswith("MI_008_11") and lo > 1.15 and hi < 1.45:  # women's chest wrap
            slot.material = flat_mat("wrap_" + tribe, jit(shorts, 0.08), rough=0.9)
        elif hi < 0.5:
            slot.material = flat_mat("band_" + tribe, accent, rough=0.9)
        elif nm.startswith("MI_008_11") and lo > 1.5:
            slot.material = flat_mat("band_" + tribe, accent, rough=0.9)


# ------------------------------------------------------------------ bone helpers (world space)
def aim_w(arm, bone, child, d):
    cur = (head_w(arm, child) - head_w(arm, bone)).normalized()
    rot_world(arm, bone, cur.rotation_difference(d.normalized()))


def move_w(arm, bone, delta):
    pb = arm.pose.bones[bone]
    Mw = arm.matrix_world @ pb.matrix
    pb.matrix = arm.matrix_world.inverted() @ (Matrix.Translation(delta) @ Mw)
    pb.scale = (1.0, 1.0, 1.0)
    upd()


def ik(arm, b1, b2, b3, target, pole):
    """two-bone IK: b1 (upper) b2 (lower) ending at b3 head = target, bending toward pole"""
    S = head_w(arm, b1)
    L1 = (head_w(arm, b2) - S).length
    L2 = (head_w(arm, b3) - head_w(arm, b2)).length
    D = target - S
    d = min(max(D.length, abs(L1 - L2) + 1e-3), (L1 + L2) * 0.999)
    u = D.normalized()
    v = pole - u * pole.dot(u)
    v = v.normalized() if v.length > 1e-6 else u.orthogonal().normalized()
    a = math.acos(max(-1, min(1, (L1 * L1 + d * d - L2 * L2) / (2 * L1 * d))))
    E = S + L1 * (math.cos(a) * u + math.sin(a) * v)
    aim_w(arm, b1, b2, E - S)
    aim_w(arm, b2, b3, (S + u * d) - head_w(arm, b2))


def arm_ik(arm, side, target, pole):
    ik(arm, f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}", target, pole)


def leg_ik(arm, side, target, pole):
    ik(arm, f"thigh_{side}", f"calf_{side}", f"foot_{side}", target, pole)


def joints(arm, side, fingers=FINGERS):
    pts = []
    for f in fingers:
        for k in (1, 2, 3):
            pts.append(head_w(arm, f"{f}_0{k}_{side}"))
    return pts


def fist(arm, side, amount=1.0, fingers=FINGERS):
    n = palm_normal(arm, side)
    hdir = (head_w(arm, f"middle_01_{side}") - head_w(arm, f"hand_{side}")).normalized()
    # one fixed hinge axis per finger (taken before any rotation), so every joint keeps curling the same way
    hinge = hdir.cross(n).normalized()
    for f in fingers:
        for k, ang in ((1, 80), (2, 95), (3, 60)):
            rot_world(arm, f"{f}_0{k}_{side}", Quaternion(hinge, math.radians(ang * amount)))
    if fingers == FINGERS:  # thumb closes over the fingers
        tdir = (head_w(arm, f"thumb_02_{side}") - head_w(arm, f"thumb_01_{side}")).normalized()
        th = tdir.cross(n).normalized()
        for k, ang in ((1, 10), (2, 30), (3, 30)):
            rot_world(arm, f"thumb_0{k}_{side}", Quaternion(th, math.radians(ang * amount)))


def tunnel(arm, side):
    """centre and axis of the hole inside a closed fist (index side = +axis)"""
    pts = joints(arm, side, ("index", "middle", "ring", "pinky"))
    tip = lambda f: head_w(arm, f"{f}_03_{side}") + (head_w(arm, f"{f}_03_{side}") - head_w(arm, f"{f}_02_{side}")) * 0.9
    pts += [tip(f) for f in FINGERS]
    c = sum(pts, Vector()) / len(pts)
    ix = sum(joints(arm, side, ("index",)), Vector()) / 3
    px = sum(joints(arm, side, ("pinky",)), Vector()) / 3
    r = sum(((p - c) - ((p - c).dot((ix - px).normalized())) * (ix - px).normalized()).length for p in pts) / len(pts)
    return c, (ix - px).normalized(), r


def forearm_twist(arm, side, ang):
    """pronation/supination the way a real forearm does it: the wrist turns fully, the forearm skin
    follows gradually through the twist bones, and the elbow itself does not turn"""
    f = (head_w(arm, f"hand_{side}") - head_w(arm, f"lowerarm_{side}")).normalized()
    for b, k in ((f"lowerarm_twist_02_{side}", 0.33), (f"lowerarm_twist_01_{side}", 0.66), (f"hand_{side}", 1.0)):
        if b in arm.pose.bones:
            rot_world(arm, b, Quaternion(f, ang * k))


def palm_to(arm, side, want):
    f = (head_w(arm, f"hand_{side}") - head_w(arm, f"lowerarm_{side}")).normalized()
    n = palm_normal(arm, side)
    a = (n - f * n.dot(f)).normalized(); b = (want - f * want.dot(f)).normalized()
    forearm_twist(arm, side, math.atan2(f.dot(a.cross(b)), a.dot(b)))


def align_grip(arm, side, want):
    """twist the forearm then bend the wrist so the fist tunnel points along 'want'; returns wrist bend (deg)"""
    want = want.normalized()
    f = (head_w(arm, f"hand_{side}") - head_w(arm, f"lowerarm_{side}")).normalized()
    _, t, _ = tunnel(arm, side)
    a = (t - f * t.dot(f)); b = (want - f * want.dot(f))
    if a.length > 1e-4 and b.length > 1e-4:
        a.normalize(); b.normalize()
        ang = math.atan2(f.dot(a.cross(b)), a.dot(b))
        ang = max(-math.radians(90), min(math.radians(90), ang))
        forearm_twist(arm, side, ang)
        TWIST[side] = TWIST.get(side, 0) + math.degrees(ang)
    _, t, _ = tunnel(arm, side)
    q = t.rotation_difference(want)
    rot_world(arm, f"hand_{side}", q)
    return math.degrees(q.angle)


def place_fist(arm, side, centre, axis, pole, iters=4):
    """put the fist tunnel centre at 'centre' with its axis along 'axis'"""
    target = centre.copy()
    bend = 0
    for _ in range(iters):
        arm_ik(arm, side, target, pole)
        bend = align_grip(arm, side, axis)
        c, _, _ = tunnel(arm, side)
        target = target + (centre - c)
    return bend


def place_hand(arm, side, point, pole, iters=3):
    """put the middle knuckle area at 'point' (open hand)"""
    target = point.copy()
    for _ in range(iters):
        arm_ik(arm, side, target, pole)
        c = head_w(arm, f"middle_01_{side}")
        target = target + (point - c)


def spine_bend(arm, deg_fwd, F, bones=("spine_02", "spine_03", "spine_04", "spine_05")):
    ax = F @ Vector((1, 0, 0))
    for b in bones:
        rot_world(arm, b, Quaternion(ax, math.radians(deg_fwd / len(bones))))


def head_tilt(arm, deg, F):
    rot_world(arm, "neck_01", Quaternion(F @ Vector((1, 0, 0)), math.radians(deg * 0.4)))
    rot_world(arm, "head", Quaternion(F @ Vector((1, 0, 0)), math.radians(deg * 0.6)))


def relax_hands(arm, amt=0.35):
    fist(arm, "l", amt); fist(arm, "r", amt)


def ground_feet(arm, F, spread=0.11, fwd=(0.0, 0.0)):
    for s, sx, fw in (("l", 1, fwd[0]), ("r", -1, fwd[1])):
        hip = head_w(arm, f"thigh_{s}")
        tgt = Vector((hip.x, hip.y, 0)) + F @ Vector((sx * 0.02, fw, 0)) + Vector((0, 0, ANKLE_Z))
        leg_ik(arm, s, tgt, F @ Vector((0, -1, 0)))
        foot_flat(arm, s, F)


# ------------------------------------------------------------------ poses
HOLDS = {}  # villager id -> list of (prop, side, centre, axis)
ANKLE_Z = 0.081  # ankle height of a flat-standing foot (rest pose)
TWIST = {}
KNEEL_TOES = []  # (side, direction) toe fixes that need the mesh  # accumulated forearm twist per side for the current villager (deg)


EAT = ((0.0, -0.07, -0.03), (0.55, 0.0, 0.85), (-0.6, 0.1, -1))   # forearm comes up from below, wrist straight   # fist offset from the mouth, tunnel axis, elbow pole

# handle angle from vertical (deg, + = forward), knob offset from mid-shoulders, pelvis drop, spine bend, head tilt, elbow pole y
CHOP = {
    "chop":        (-40, (0.0, -0.06, 0.40), 0.07, -6, -8, -0.4),   # wind-up: axe behind the head
    "chop_high":   (35, (0.0, -0.30, 0.22), 0.09, 6, 4, -0.1),      # coming over the top
    "chop_strike": (116, (0.0, -0.46, -0.50), 0.16, 36, 22, 0.3),   # blade lands on the log in front of the feet
    "chop_mid":    (20, (0.0, -0.30, -0.22), 0.10, 10, 6, 0.3),     # recovery: axe lifted in front of the chest
}


def P(F, x, y, z):
    return F @ Vector((x, y, z))


def pose(arm, kind, F):
    """character frame: +x = character's left, -y = front, z = up. Returns held-prop specs."""
    sh_r, sh_l = head_w(arm, "upperarm_r"), head_w(arm, "upperarm_l")
    pole_down_l, pole_down_r = P(F, 0.3, 1, -0.2), P(F, -0.3, 1, -0.2)  # elbows point back
    holds = []
    hang = lambda: (hang_arm(arm, "l", F), hang_arm(arm, "r", F))
    if kind == "idle":
        hang(); relax_hands(arm)
    elif kind == "poor":
        spine_bend(arm, 26, F); head_tilt(arm, 26, F)
        for s, sx in (("l", 1), ("r", -1)):
            # clavicles stay put (no rolled-in shoulders); arms hang out-and-forward under gravity
            sh = head_w(arm, f"upperarm_{s}")
            arm_ik(arm, s, sh + P(F, sx * 0.17, -0.16, -0.5), P(F, sx * 0.4, 1, -0.2))
            palm_to(arm, s, P(F, -sx, 0.2, 0))
        pelvis_drop(arm, 0.03); ground_feet(arm, F)
        relax_hands(arm, 0.25)
    elif kind == "poor_fish":
        pose(arm, "poor", F)
        fist(arm, "l", 0.7)
        c, ax, r = tunnel(arm, "l")
        holds.append(("fish", "l", c, ax, r))
    elif kind == "rich":
        spine_bend(arm, -10, F); head_tilt(arm, -12, F)
        for s, sx in (("l", 1), ("r", -1)):
            hip = head_w(arm, f"thigh_{s}") + P(F, sx * 0.1, 0.0, 0.1)
            fist(arm, s, 0.9)
            place_hand(arm, s, hip, P(F, sx * 1, 0.4, 0))
    elif kind == "offer":
        spine_bend(arm, 6, F); head_tilt(arm, 8, F)
        place_hand(arm, "r", sh_r + P(F, 0.05, -0.5, -0.22), P(F, -0.6, 0.3, -1))
        palm_to(arm, "r", Vector((0, 0, 1)))
        fist(arm, "r", 0.25)
        hang_arm(arm, "l", F)
        n = palm_normal(arm, "r"); m = head_w(arm, "middle_01_r"); h = head_w(arm, "hand_r")
        holds.append(("shell", "r", m - (m - h) * 0.35 + n * 0.03, n, 0))
    elif kind in ("hold_fruit", "offer_fruit"):  # a fruit sitting in the open, half-curled hand, clearly shown
        if kind == "offer_fruit":
            spine_bend(arm, 6, F); head_tilt(arm, 8, F)
            place_hand(arm, "r", sh_r + P(F, 0.05, -0.5, -0.22), P(F, -0.6, 0.3, -1))
        else:
            head_tilt(arm, 4, F)
            place_hand(arm, "r", sh_r + P(F, 0.02, -0.36, -0.4), P(F, -0.7, 0.4, -1))
        palm_to(arm, "r", Vector((0, 0, 1)))
        fist(arm, "r", 0.42)
        hang_arm(arm, "l", F)
        c, n = fruit_centre(arm, "r")
        holds.append(("fruit_palm", "r", c, n, 0))
    elif kind == "offer_fish":  # holds a fish up by the tail towards someone
        spine_bend(arm, 5, F); head_tilt(arm, 6, F)
        fist(arm, "r", 0.85)
        place_fist(arm, "r", sh_r + P(F, 0.02, -0.46, -0.1), P(F, 0, 0, 1), P(F, -1, 0.3, -1))
        hang_arm(arm, "l", F)
        c, ax, r = tunnel(arm, "r")
        holds.append(("fish", "r", c, ax, r))
    elif kind == "receive":  # both hands cupped in front, waiting
        spine_bend(arm, 10, F); head_tilt(arm, 14, F)
        for s, sx in (("l", 1), ("r", -1)):
            sh = head_w(arm, f"upperarm_{s}")
            place_hand(arm, s, sh + P(F, -sx * 0.1, -0.4, -0.3), P(F, sx * 0.8, 0.4, -1))
            palm_to(arm, s, Vector((0, 0, 1))); fist(arm, s, 0.25)
    elif kind == "eat":   # the fruit from the open palm brought up to the mouth for a bite (same fruit as hold_fruit)
        head_tilt(arm, 5, F)
        mouth = head_w(arm, "head") + P(F, 0, -0.13, -0.05)
        fruit_to(arm, F, mouth + P(F, 0.0, -(FRUIT_R + 0.012), -0.012), P(F, 0, 0.75, 0.66).normalized(), P(F, -0.8, 0.2, -1))
        hang_arm(arm, "l", F)
        c, n = fruit_centre(arm, "r")
        holds.append(("fruit_palm", "r", c, n, 0))
    elif kind == "point":
        spine_bend(arm, -3, F)
        place_hand(arm, "r", sh_r + P(F, -0.25, -0.62, 0.05), P(F, -0.5, 0.2, -1))
        palm_to(arm, "r", P(F, 1, 0, -0.2))
        fist(arm, "r", 1.0, ("middle", "ring", "pinky"))
        hang_arm(arm, "l", F)
    elif kind == "cheer":
        spine_bend(arm, -6, F); head_tilt(arm, -16, F)
        for s, sx in (("l", 1), ("r", -1)):
            sh = head_w(arm, f"upperarm_{s}")
            arm_ik(arm, s, sh + P(F, sx * 0.28, -0.05, 0.5), P(F, sx * 1, 0.3, -0.2))
            fist(arm, s, 1.0)
    elif kind == "rally":
        spine_bend(arm, -4, F); head_tilt(arm, -10, F)
        arm_ik(arm, "r", sh_r + P(F, -0.12, -0.12, 0.58), P(F, -1, 0.2, -0.2)); fist(arm, "r")
        arm_ik(arm, "l", sh_l + P(F, 0.12, -0.25, -0.35), P(F, 1, 0.5, -0.5)); fist(arm, "l")
        stride(arm, F, 0.22)
    elif kind == "torch":
        spine_bend(arm, -4, F); head_tilt(arm, -8, F)
        fist(arm, "r")
        c = sh_r + P(F, -0.32, -0.24, 0.1)   # held out front-right at shoulder height, thumb up, clear of the face
        place_fist(arm, "r", c, P(F, 0, -0.1, 1), P(F, -0.3, 0.6, -1))
        arm_ik(arm, "l", sh_l + P(F, 0.1, -0.2, -0.4), P(F, 1, 0.5, -0.5)); fist(arm, "l")
        stride(arm, F, 0.22)
        c, ax, r = tunnel(arm, "r")
        holds.append(("torch", "r", c, ax, r))
    elif kind == "guard":  # club planted upright, chest out, same neutral grip
        spine_bend(arm, -6, F); head_tilt(arm, -6, F)
        fist(arm, "r")
        c = sh_r + P(F, -0.07, -0.26, -0.34)
        place_fist(arm, "r", c, P(F, 0, 0, 1), P(F, -0.2, 1, -0.6))
        hang_arm(arm, "l", F, 0.8)
        c, ax, r = tunnel(arm, "r")
        holds.append(("spear", "r", c, ax, r))
    elif kind == "axe_rest":  # axe stood upright beside him, head up, forearm forward, thumb up (neutral wrist)
        fist(arm, "r")
        c = sh_r + P(F, -0.07, -0.26, -0.34)
        place_fist(arm, "r", c, P(F, 0, 0, 1), P(F, -0.2, 1, -0.6))
        hang_arm(arm, "l", F)
        c, ax, r = tunnel(arm, "r")
        holds.append(("axe_up", "r", c, ax, r))
    elif kind in CHOP:  # splitting firewood: crouched, both hands on one rigid handle
        phi, kn, drop, bend, tilt, pole_y = CHOP[kind]
        pelvis_drop(arm, drop)
        for s, sx, fw in (("l", 1, -0.17), ("r", -1, 0.17)):   # wide, flat-footed stance
            hip = head_w(arm, f"thigh_{s}")
            tgt = Vector((hip.x, hip.y, 0)) + P(F, sx * 0.07, fw, 0) + Vector((0, 0, ANKLE_Z))
            leg_ik(arm, s, tgt, P(F, sx * 0.35, -1, 0))
            foot_flat(arm, s, F)
        spine_bend(arm, bend, F); head_tilt(arm, tilt, F)
        fist(arm, "l"); fist(arm, "r")
        C = (head_w(arm, "upperarm_l") + head_w(arm, "upperarm_r")) / 2
        a = math.radians(phi)
        d = P(F, 0, -math.sin(a), math.cos(a))
        knob = C + P(F, *kn)
        for _ in range(2):   # left hand at the end of the handle, right hand 12 cm up the same handle
            place_fist(arm, "l", knob, d, P(F, 1, pole_y, -0.6))
            c, ax, r = tunnel(arm, "l")
            place_fist(arm, "r", c + ax * 0.12, ax, P(F, -1, pole_y, -0.6))
        c, ax, r = tunnel(arm, "l")
        holds.append(("axe2", "l", c, ax, r))
    elif kind == "rally_low":  # fist pulled down to the shoulder between pumps
        spine_bend(arm, -2, F); head_tilt(arm, -6, F)
        arm_ik(arm, "r", sh_r + P(F, -0.14, -0.2, 0.02), P(F, -1, 0.3, -0.6)); fist(arm, "r")
        arm_ik(arm, "l", sh_l + P(F, 0.12, -0.25, -0.35), P(F, 1, 0.5, -0.5)); fist(arm, "l")
        stride(arm, F, 0.22)
    elif kind == "eat_low":  # chewing: the fruit lowered to the chest between bites, palm up
        head_tilt(arm, 2, F)
        fruit_to(arm, F, sh_r + P(F, 0.1, -0.3, -0.26), P(F, 0, 0.3, 1).normalized(), P(F, -0.8, 0.3, -1))
        hang_arm(arm, "l", F)
        c, n = fruit_centre(arm, "r")
        holds.append(("fruit_palm", "r", c, n, 0))
    elif kind == "sneak2":  # the other step of the creep
        pose(arm, "sneak", F)
        stride(arm, F, -0.36)
    elif kind == "swim_out":  # arms swept out to the sides (breaststroke); knees start to draw up
        for s, sx in (("l", 1), ("r", -1)):
            sh = head_w(arm, f"upperarm_{s}")
            arm_ik(arm, s, sh + P(F, sx * 0.5, -0.08, 0.12), P(F, sx * 0.3, 1, 0)); fist(arm, s, 0.2)
        head_tilt(arm, -25, F)
        swim_legs(arm, F, 0.45)
    elif kind == "swim_in":  # hands pulled in under the chin, knees drawn up and out (frog kick loaded)
        for s, sx in (("l", 1), ("r", -1)):
            sh = head_w(arm, f"upperarm_{s}")
            arm_ik(arm, s, sh + P(F, -sx * 0.1, -0.26, 0.06), P(F, sx * 1, 0.3, -0.4)); fist(arm, s, 0.2)
            palm_to(arm, s, P(F, -sx * 0.3, -0.2, 1))
        head_tilt(arm, -32, F)
        swim_legs(arm, F, 1.0)
    elif kind == "carry":  # hands on the basket straps
        for s, sx in (("l", 1), ("r", -1)):
            sh = head_w(arm, f"upperarm_{s}")
            fist(arm, s, 0.9)
            place_hand(arm, s, sh + P(F, -sx * 0.07, -0.16, -0.14), P(F, sx * 0.6, 0.6, -1))
        spine_bend(arm, 8, F)
    elif kind == "sack":  # sack on the left shoulder, steadied with the left hand
        spine_bend(arm, 4, F); rot_world(arm, "spine_03", Quaternion(F @ Vector((0, 1, 0)), math.radians(-6)))
        sh_l = head_w(arm, "upperarm_l")
        c = sh_l + P(F, -0.03, 0.06, SACK_R[2] + 0.06)          # sack lying fore-aft on top of the shoulder
        front = c + P(F, 0.0, -(SACK_R[1] + 0.035), -0.03)     # palm flat against its front end
        place_hand(arm, "l", front, P(F, 1, 0.2, -0.6))
        palm_to(arm, "l", P(F, 0, 1, 0.25).normalized()); fist(arm, "l", 0.3)
        hang_arm(arm, "r", F)
        holds.append(("sack", "l", c, None, 0))
    elif kind == "sit":  # sitting on the ground, knees up, forearms on the knees
        pelvis_drop(arm, head_w(arm, "pelvis").z - 0.19 + SEAT_DZ)
        for s, sx in (("l", 1), ("r", -1)):
            hip = head_w(arm, f"thigh_{s}")
            leg_ik(arm, s, Vector((hip.x, hip.y, 0.0)) + P(F, sx * 0.1, -0.58, ANKLE_Z + 0.006 + LEG_DZ), P(F, sx * 0.2, -1, 0.6))
            foot_flat(arm, s)
        spine_bend(arm, 18, F); head_tilt(arm, -6, F)
        for s, sx in (("l", 1), ("r", -1)):
            knee = head_w(arm, f"calf_{s}")
            place_hand(arm, s, knee + P(F, -sx * 0.02, -0.16, -0.04), P(F, sx * 1, 0.3, -0.6))
            fist(arm, s, 0.35)
    elif kind == "kneel":  # right knee on the ground, right foot on its toes, left foot flat in front
        L1 = (head_w(arm, "calf_r") - head_w(arm, "thigh_r")).length
        L2 = (head_w(arm, "foot_r") - head_w(arm, "calf_r")).length
        knee_z = 0.07
        pelvis_drop(arm, head_w(arm, "thigh_r").z - (knee_z + math.sqrt(L1 * L1 - 0.06 ** 2)))
        hipl, hipr = head_w(arm, "thigh_l"), head_w(arm, "thigh_r")
        # back leg: knee under the hip, shin rising slightly to the heel, foot vertical, toes bent forward on the ground
        knee = Vector((hipr.x, hipr.y, 0)) + P(F, 0, 0.06, 0) + Vector((0, 0, knee_z))
        heel_z = 0.15
        ankle = knee + P(F, 0, math.sqrt(max(0.01, L2 * L2 - (heel_z - knee_z) ** 2)), 0) + Vector((0, 0, heel_z - knee_z))
        leg_ik(arm, "r", ankle, knee - (hipr + ankle) / 2)
        aim_w(arm, "foot_r", "ball_r", P(F, 0, -0.05, -1))
        KNEEL_TOES.append(("r", P(F, 0, -1, -0.02)))
        # front leg: shin vertical, whole sole on the ground
        leg_ik(arm, "l", Vector((hipl.x, hipl.y, 0)) + P(F, 0.02, -L1 * 0.97, 0) + Vector((0, 0, ANKLE_Z)), P(F, 0, -1, 0.5))
        foot_flat(arm, "l")
        spine_bend(arm, 18, F); head_tilt(arm, 16, F)
        knee_l = head_w(arm, "calf_l")
        place_hand(arm, "l", knee_l + P(F, 0.02, 0.02, 0.06), P(F, 1, 0.5, -0.3)); palm_to(arm, "l", Vector((0, 0, -1))); fist(arm, "l", 0.3)
        sh = head_w(arm, "upperarm_r")
        place_hand(arm, "r", Vector((sh.x, sh.y, 0)) + P(F, -0.04, -0.34, 0.05), P(F, -1, 0.5, 0)); palm_to(arm, "r", Vector((0, 0, -1))); fist(arm, "r", 0.3)
    elif kind == "sneak":  # thief: leaning in, one step forward, hand reaching low; the other arm back for balance
        stride(arm, F, 0.36)
        spine_bend(arm, 28, F); head_tilt(arm, -20, F)
        sr = head_w(arm, "upperarm_r"); sl = head_w(arm, "upperarm_l")
        place_hand(arm, "r", sr + P(F, 0.02, -0.42, -0.42), P(F, -1, 0.4, -0.4)); fist(arm, "r", 0.45)
        arm_ik(arm, "l", sl + P(F, 0.14, 0.2, -0.42), P(F, 1, -0.3, -0.4)); fist(arm, "l", 0.4)
    elif kind == "collapse":  # starved: legs slid out, torso slumped, arms limp with the hands on the ground beside the hips
        pelvis_drop(arm, head_w(arm, "pelvis").z - 0.17 + SEAT_DZ)
        for s, sx in (("l", 1), ("r", -1)):
            hip = head_w(arm, f"thigh_{s}")
            ank = Vector((hip.x, hip.y, 0)) + P(F, sx * 0.17, -0.7, 0.1 + LEG_DZ)
            leg_ik(arm, s, ank, P(F, sx * 0.5, -1, 1))   # knees soft and falling outwards
            aim_w(arm, f"foot_{s}", f"ball_{s}", P(F, sx * 0.4, -0.5, 1))   # heels on the ground, toes up and out
        spine_bend(arm, 30, F); head_tilt(arm, 38, F)
        for s, sx in (("l", 1), ("r", -1)):
            hip = head_w(arm, f"thigh_{s}")
            hip, knee = head_w(arm, f"thigh_{s}"), head_w(arm, f"calf_{s}")
            on_thigh = hip.lerp(knee, 0.93) + Vector((0, 0, 0.07 + HAND_DZ)) + P(F, sx * 0.02, 0, 0)
            place_hand(arm, s, on_thigh, P(F, sx * 0.45, 0.35, -1))   # limp hands lying on the thighs, palms down
            palm_to(arm, s, Vector((0, 0, -1))); fist(arm, s, 0.25)
    elif kind == "swim":  # glide: horizontal, arms forward, legs kicked straight and together (root rotated by the caller)
        for s, sx in (("l", 1), ("r", -1)):
            sh = head_w(arm, f"upperarm_{s}")
            arm_ik(arm, s, sh + P(F, sx * 0.08, -0.12, 0.56), P(F, sx * 1, 0.5, 0)); fist(arm, s, 0.2)
        head_tilt(arm, -25, F)
        swim_legs(arm, F, 0.0)
    elif kind == "swim_kick":  # legs whipping together and straight, arms already forward
        pose(arm, "swim", F)
        swim_legs(arm, F, 0.2, spread=0.28)
    return holds


def swim_legs(arm, F, k, spread=0.0):
    """breaststroke legs: k=0 straight and together (toes pointed), k=1 knees drawn up and out, heels near the seat"""
    for s, sx in (("l", 1), ("r", -1)):
        hip = head_w(arm, f"thigh_{s}")
        L = (head_w(arm, f"calf_{s}") - hip).length + (head_w(arm, f"foot_{s}") - head_w(arm, f"calf_{s}")).length
        straight = hip + P(F, sx * (0.04 + spread), 0.06, -L * 0.98)
        frog = hip + P(F, sx * 0.3, 0.2, -L * 0.48)
        leg_ik(arm, s, straight.lerp(frog, k), P(F, sx * (0.2 + 0.8 * k), -1, 0))
        # toes pointed (along the leg) when straight, flexed outwards when loaded
        leg = (head_w(arm, f"foot_{s}") - head_w(arm, f"calf_{s}")).normalized()
        aim_w(arm, f"foot_{s}", f"ball_{s}", leg.lerp(P(F, sx * 0.8, 0.2, -0.3).normalized(), k))


def hang_arm(arm, side, F, grip=0.3):
    """relaxed arm: hand beside the thigh, a little out and forward, elbow softly bent backwards"""
    sx = 1 if side == "l" else -1
    sh = head_w(arm, f"upperarm_{side}")
    hip = head_w(arm, f"thigh_{side}")
    # put the wrist outside the hip/thigh surface by a clear margin
    tgt = Vector((0, 0, 0)) + sh + F @ Vector((sx * 0.2, -0.06, -0.5))
    side_out = F @ Vector((sx, 0, 0))
    lateral = (tgt - hip).dot(side_out)
    if lateral < 0.2:
        tgt += side_out * (0.2 - lateral)
    arm_ik(arm, side, tgt, F @ Vector((sx * 0.25, 1, -0.3)))
    palm_to(arm, side, F @ Vector((-sx, 0.15, 0)))   # palm towards the thigh, like a relaxed hand
    fist(arm, side, grip)


def rest_orient(arm, bone):
    """give a pose bone the world orientation it has in the rest pose (feet stand flat there)"""
    pb = arm.pose.bones[bone]
    cur = arm.matrix_world @ pb.matrix
    rest = arm.matrix_world @ arm.data.bones[bone].matrix_local
    new = rest.copy(); new.translation = cur.translation
    pb.matrix = arm.matrix_world.inverted() @ new
    upd()


def foot_flat(arm, side, F=None):
    """whole sole on the ground: foot and toes back to their rest (standing) orientation"""
    rest_orient(arm, f"foot_{side}")
    rest_orient(arm, f"ball_{side}")


def toes_to(arm, mesh, side, d):
    """turn the toe bone so the toes (mean of their skin) point along d"""
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh()
    gi = mesh.vertex_groups[f"ball_{side}"].index
    pts = [mesh.matrix_world @ me.vertices[i].co for i, v in enumerate(mesh.data.vertices) if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
    ev.to_mesh_clear()
    if not pts:
        return
    h = head_w(arm, f"ball_{side}")
    cur = (sum(pts, Vector()) / len(pts) - h).normalized()
    rot_world(arm, f"ball_{side}", cur.rotation_difference(d.normalized()))


def ground_clamp(root, mesh):
    """raise the whole villager if any part of the body is below the ground"""
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh()
    mz = min((mesh.matrix_world @ v.co).z for v in me.vertices); ev.to_mesh_clear()
    if mz < -0.003:
        root.location.z -= mz
        upd()
    return mz


FRUIT_R = 0.062               # the one fruit size used for eating, holding and offering


def fruit_centre(arm, side):
    """where a fruit sits in the open palm: (centre, stalk direction - out over the little-finger side, away from the face)"""
    n = palm_normal(arm, side); m = head_w(arm, f"middle_01_{side}"); h = head_w(arm, f"hand_{side}")
    lat = (head_w(arm, f"index_01_{side}") - head_w(arm, f"pinky_01_{side}")).normalized()
    return m - (m - h) * 0.3 + n * (FRUIT_R + 0.004), (n * 0.45 - lat).normalized()


def fruit_to(arm, F, want, n_want, pole):
    """open right hand placed so the fruit in its palm sits at 'want', palm facing n_want"""
    tgt = want.copy()
    for _ in range(5):
        place_hand(arm, "r", tgt, pole)
        palm_to(arm, "r", n_want)
        n = palm_normal(arm, "r"); m = head_w(arm, "middle_01_r"); h = head_w(arm, "hand_r")
        tgt = tgt + (want - (m - (m - h) * 0.3 + n * (FRUIT_R + 0.004)))
    fist(arm, "r", 0.42)


SHELL_R = 0.016    # half-thickness of a shell lying in a palm


def palm_item(arm, side, r):
    """centre of a round thing of radius r lying in (or held under) the open palm of 'side'"""
    n = palm_normal(arm, side); m = head_w(arm, f"middle_01_{side}"); h = head_w(arm, f"hand_{side}")
    return m - (m - h) * 0.3 + n * (r + 0.004), n


def palm_at(side, loc, up=True, hold=None, lean=0.0, tag=""):
    """extra fn: open hand of 'side' palm up (an item resting on it) or palm down (closing over an item from above),
    placed so the item's centre is at loc (actor frame). hold: None / "fruit" / "shell" """
    # reference point: the fruit's centre; for a shell its base (it stands on the palm, or hangs under a palm closing over it)
    r = FRUIT_R if hold == "fruit" else (0.0 if up else 0.068)
    def f(arm, F):
        if lean:
            spine_bend(arm, lean, F)
        want = at_local(arm, F, loc)
        sx = 1 if side == "l" else -1
        n_want = Vector((0, 0, 1)) if up else Vector((0, 0, -1))
        pole = F @ Vector((sx * 0.9, 0.3, -1.0))
        tgt = want.copy()
        for _ in range(5):
            place_hand(arm, side, tgt, pole)
            palm_to(arm, side, n_want)
            c, _ = palm_item(arm, side, r)
            tgt = tgt + (want - c)
        fist(arm, side, 0.42 if up else 0.5)
        c, n = palm_item(arm, side, r)
        if hold == "fruit":
            lat = (head_w(arm, f"index_01_{side}") - head_w(arm, f"pinky_01_{side}")).normalized()
            return [("fruit_palm" + (("@" + tag) if tag else ""), side, c, (Vector((0, 0, 1)) * 0.45 - lat).normalized(), 0)]
        if hold == "shell":
            return [("shell" + (("@" + tag) if tag else ""), side, c, Vector((0, 0, 1)), 0)]
        return None
    return f


def item_point(arm, side, kind):
    """world point where 'kind' sits in the hand right now (for a partner to take it from)"""
    if kind in ("fish", "sack"):
        return tunnel(arm, side)[0]
    return palm_item(arm, side, FRUIT_R if kind == "fruit" else 0.0)[0]


def at_local(arm, F, loc):
    """a point given in the actor's own frame (x left, -y forward, z up from its feet)"""
    b = arm.matrix_world.translation
    return Vector((b.x, b.y, b.z)) + F @ Vector(loc)


def _pole(F, side):
    sx = 1 if side == "l" else -1
    return F @ Vector((sx * 1.0, 0.35, -1.0))


def grip_at(side, loc, hold=None, open_hand=False, lean=0.0, drop=0.0, tag=""):
    """extra fn: fist (or half-open hand) of 'side' at a point of the actor's frame, tunnel upright.
    hold: None / "fish" (hanging from the fist, 'drop' m lower than the fist) / "sack" (hanging bag)"""
    def f(arm, F):
        if lean:
            spine_bend(arm, lean, F)
        c = at_local(arm, F, loc)
        fist(arm, side, 0.32 if open_hand else 0.85)
        place_fist(arm, side, c, F @ Vector((0, 0, 1)), _pole(F, side))
        if hold == "fish":
            tc, ax, r = tunnel(arm, side)
            return [("fish_at", side, tc + Vector((0, 0, drop)), ax, -1)]
        if hold == "sack":
            tc, _, _ = tunnel(arm, side)
            return [("sack" + (("@" + tag) if tag else ""), side, tc + Vector((0, 0, drop)) - Vector((0, 0, SACK_R[1] + 0.03)), SACK_UPRIGHT(F), -1)]
        return None
    return f


def SACK_UPRIGHT(F):
    return Matrix(F) @ Matrix.Rotation(math.radians(90), 3, "X")


def hug_at(loc, hold=True, lean=0.0):
    """extra fn: both hands on the sides of an upright sack whose centre is at loc (actor frame)"""
    def f(arm, F):
        if lean:
            spine_bend(arm, lean, F)
        c = at_local(arm, F, loc)
        for sd, sx in (("l", 1), ("r", -1)):
            place_hand(arm, sd, c + F @ Vector((sx * (SACK_R[0] + 0.045), 0.0, -0.04)), F @ Vector((sx * 1, 0.6, -0.8)))
            palm_to(arm, sd, F @ Vector((-sx, 0, 0))); fist(arm, sd, 0.3)
        return [("sack", "r", c, SACK_UPRIGHT(F), 0)] if hold else None
    return f


def both(*fns):
    """run several extra fns; their holds add up"""
    def f(arm, F):
        out = []
        for g in fns:
            r = g(arm, F)
            if r:
                out += r
        return out or None
    return f


SACK_R = (0.12, 0.2, 0.11)   # grain sack half-sizes (across, fore-aft, up) in the body frame
SEAT_DZ = 0.0          # seated poses: extra pelvis drop, hand and ankle height corrections, found by seat_pose
HAND_DZ = 0.0
LEG_DZ = 0.0
SEATED = ("sit", "collapse")
BUTT = ("pelvis", "thigh_l", "thigh_r", "spine_01")


def _low_parts(arm, mesh):
    """lowest seat, hand and other-body points, relative to the root"""
    dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh()
    names = {g.index: g.name for g in mesh.vertex_groups}
    low = {"butt": 9.0, "hand": 9.0, "body": 9.0}
    for v, ov in zip(me.vertices, mesh.data.vertices):
        if not ov.groups:
            continue
        n = names.get(max(ov.groups, key=lambda g: g.weight).group, "")
        part = "butt" if n in BUTT else "hand" if (n.startswith("hand_") or n[:-2].endswith(("_01", "_02", "_03"))) else "body"
        low[part] = min(low[part], (mesh.matrix_world @ v.co).z)
    ev.to_mesh_clear()
    z0 = arm.matrix_world.translation.z
    return {k: v - z0 for k, v in low.items()}


def butt_z(arm, mesh):
    return _low_parts(arm, mesh)["butt"]


def seat_pose(arm, mesh, kind, F):
    """pose(); for seated kinds re-pose until the seat rests on the ground, the hands lie on it and nothing sinks in"""
    global SEAT_DZ, HAND_DZ, LEG_DZ
    SEAT_DZ = HAND_DZ = LEG_DZ = 0.0
    holds = pose(arm, kind, F)
    if kind in SEATED:
        for _ in range(6):
            upd()
            lo = _low_parts(arm, mesh)
            d_seat = lo["butt"] - 0.005
            d_hand = 0.0
            d_leg = max(0.0, 0.002 - lo["body"])
            if abs(d_seat) < 0.004 and abs(d_hand) < 0.006 and d_leg < 0.003:
                break
            SEAT_DZ += d_seat; HAND_DZ -= d_hand; LEG_DZ += d_leg
            for pb in arm.pose.bones:
                pb.matrix_basis = Matrix()
            upd()
            TWIST.clear(); KNEEL_TOES.clear()
            holds = pose(arm, kind, F)
        SEAT_DZ = HAND_DZ = LEG_DZ = 0.0
    return holds


def pelvis_drop(arm, dz):
    move_w(arm, "pelvis", Vector((0, 0, -dz)))


def stride(arm, F, L):
    for s, fw in (("l", -L / 2), ("r", L / 2)):
        hip = head_w(arm, f"thigh_{s}")
        tgt = Vector((hip.x, hip.y, 0)) + F @ Vector((0, fw, 0)) + Vector((0, 0, ANKLE_Z))
        leg_ik(arm, s, tgt, F @ Vector((0, -1, 0)))
        foot_flat(arm, s, F)


# ------------------------------------------------------------------ self-check (no limb inside the body)
def check(arm, mesh, label):
    """sample points along forearms/hands; report any lying inside the torso capsule"""
    issues = []
    spine = [head_w(arm, b) for b in ("pelvis", "spine_02", "spine_04", "spine_05", "neck_01")]
    bvh = body_bvh(mesh)

    def torso_r(p):
        best = None
        for a, b in zip(spine, spine[1:]):
            ab = b - a; t = max(0, min(1, (p - a).dot(ab) / ab.length_squared)); q = a + ab * t
            if best is None or (p - q).length < best[0]:
                best = ((p - q).length, q)
        d, q = best
        out = (p - q); out = out.normalized() if out.length > 1e-6 else Vector((0, -1, 0))
        hit = bvh.ray_cast(q, out, 0.6)   # from the spine outwards: first surface is the torso skin
        return d, (hit[0] - q).length if hit[0] is not None else 0.2

    for s in ("l", "r"):
        ua, ub = head_w(arm, f"upperarm_{s}"), head_w(arm, f"lowerarm_{s}")
        for t in (0.65, 0.8, 0.95):  # skip the shoulder joint itself, where arm and chest always meet
            p = ua.lerp(ub, t); d, r = torso_r(p)
            if d < r * 0.95:
                issues.append(f"{label}: upperarm_{s} pressed into the chest (d={d:.2f}, r={r:.2f})")
                break
        a, b, c = head_w(arm, f"lowerarm_{s}"), head_w(arm, f"hand_{s}"), head_w(arm, f"middle_02_{s}")
        for t in (0.6, 0.8, 1.0):
            p = a.lerp(b, t)
            d, r = torso_r(p)
            if d < r * 0.55:
                issues.append(f"{label}: forearm_{s} inside torso (d={d:.2f}, r={r:.2f})")
        d, r = torso_r(c)
        if d < r * 0.45:
            issues.append(f"{label}: hand_{s} inside torso")
    for s in ("l", "r"):
        hand = head_w(arm, f"middle_01_{s}"); wrist = head_w(arm, f"hand_{s}")
        for leg in ("l", "r"):
            a, b = head_w(arm, f"thigh_{leg}"), head_w(arm, f"calf_{leg}")
            for p in (hand, wrist):
                ab = b - a; t = max(0, min(1, (p - a).dot(ab) / ab.length_squared)); q = a + ab * t
                out = (p - q); dist = out.length
                if dist < 1e-6:
                    continue
                # march from the thigh axis outwards: the first surface met is the thigh's own skin
                hit = bvh.ray_cast(q, out.normalized(), dist + 0.05)
                surf = (hit[0] - q).length if hit[0] is not None else dist + 1
                if dist < surf + 0.015:
                    issues.append(f"{label}: hand_{s} touches/enters thigh_{leg} (gap {dist - surf:+.3f} m)")
    return issues


# ------------------------------------------------------------------ held props
def prop_mats():
    return dict(wood=flat_mat("wood", (0.40, 0.25, 0.13)), wood_l=flat_mat("wood_light", (0.62, 0.42, 0.24)),
                iron=flat_mat("iron", (0.55, 0.56, 0.60), rough=0.4, metallic=0.6), shell=flat_mat("shell", SHELL, rough=0.3, emit=0.35))


def cyl(bm, a, b, r1, r2=None, seg=7):
    ax = (b - a); L = ax.length
    ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2 or r1, depth=L)
    q = Vector((0, 0, 1)).rotation_difference(ax.normalized())
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ q.to_matrix().to_4x4(), verts=ret["verts"])


def axe_head(bm, at, ax, out):
    out = (out - ax * out.dot(ax)).normalized()
    side = ax.cross(out)
    r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        x = v.co.x + 0.5  # 0 at the handle .. 1 at the edge
        v.co = Vector((x * 0.19 - 0.03, v.co.y * (0.03 if x < 0.5 else 0.014), v.co.z * (0.07 + 0.13 * x)))
    M = Matrix((out, side, ax)).transposed().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(at) @ M, verts=r["verts"])


def build_hold(arm, h, coll, F):
    kind, side, c, ax, r = h
    kind = kind.split("@")[0]          # "sack@out": same prop, but its own pose run (rebuilt, not carried over)
    M = prop_mats()
    rr = max(0.012, min(0.026, r * 0.75)) if r else 0.02
    bone = f"hand_{side}"
    objs = []
    if kind in ("torch", "club"):
        top = 0.48 if kind == "torch" else 0.3
        bot = 0.16 if kind == "torch" else 0.52
        bm = bmesh.new(); cyl(bm, c - ax * bot, c + ax * top, rr, rr * (1.0 if kind == "torch" else 1.5))
        objs.append(new_obj(kind, bm, M["wood"], coll))
        if kind == "torch":
            bm = bmesh.new()
            q = Vector((0, 0, 1)).rotation_difference(Vector((0, 0, 1))).to_matrix().to_4x4()
            rnd = random.Random(int(abs(c.x) * 1e4))
            # a cluster of flickering tongues around a fat core
            for k, (rad, up, off) in enumerate(((0.07, 2.0, (0, 0, 0)), (0.045, 2.6, (0.035, 0.01, 0.03)), (0.04, 2.4, (-0.03, -0.02, 0.02)),
                                                (0.035, 2.2, (0.0, 0.035, 0.04)))):
                s = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad)
                for v in s["verts"]:
                    v.co = Vector((v.co.x, v.co.y, v.co.z * (0.9 if v.co.z < 0 else up))) + Vector([rnd.uniform(-0.008, 0.008) for _ in range(3)])
                bmesh.ops.translate(bm, vec=c + ax * (top + 0.05) + Vector(off), verts=s["verts"])
            fl = flat_mat("flame", (1.0, 0.24, 0.0), emit=1.1)
            fl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.02, 0, 1)
            fl.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0
            objs.append(new_obj("flame", bm, fl, coll))
            li = bpy.data.lights.new("torchlight", "POINT"); li.energy = 60; li.color = (1.0, 0.45, 0.15); li.shadow_soft_size = 0.15
            lo = bpy.data.objects.new("torchlight", li); coll.objects.link(lo); lo.location = c + ax * (top + 0.22)
            objs.append(lo)
    elif kind == "axe_up":
        # a hand axe (about 55 cm): short of the ground, head on top
        bm = bmesh.new(); cyl(bm, c - ax * 0.33, c + ax * 0.2, rr, rr * 0.9)
        objs.append(new_obj("axe_handle", bm, M["wood_l"], coll))
        bm = bmesh.new(); axe_head(bm, c + ax * 0.14, ax, F @ Vector((0, -1, 0)))
        objs.append(new_obj("axe_head", bm, M["iron"], coll))
    elif kind in ("axe", "axe2"):
        below, above = (0.1, 0.55) if kind == "axe" else (0.06, 0.6)
        bm = bmesh.new(); cyl(bm, c - ax * below, c + ax * above, rr, rr * 0.9)
        objs.append(new_obj("axe_handle", bm, M["wood_l"], coll))
        bm = bmesh.new()
        # the axe is rigid in the fist: its edge faces the way the knuckles face (wrist -> knuckles, across the handle)
        out = (F @ Vector((0, -1, 0))) if kind == "axe" else (head_w(arm, f"middle_01_{side}") - head_w(arm, f"hand_{side}"))
        axe_head(bm, c + ax * (above - 0.06), ax, out)
        objs.append(new_obj("axe_head", bm, M["iron"], coll))
    elif kind == "spear":
        # long shaft planted on the ground, stone point well above the head
        bot = max(0.03, c.z - 0.02)
        top_z = 2.15
        top = (top_z - c.z) / max(0.3, ax.z)
        bm = bmesh.new(); cyl(bm, c - ax * bot / max(0.3, ax.z), c + ax * top, rr * 0.95, rr * 0.8)
        objs.append(new_obj("spear_shaft", bm, M["wood"], coll))
        bm = bmesh.new()
        tip0 = c + ax * top
        # leaf-shaped flint point: flat cone, widest just above the binding
        r = bmesh.ops.create_cone(bm, cap_ends=True, segments=4, radius1=0.045, radius2=0.0, depth=0.24)
        for v in r["verts"]:
            v.co.x *= 1.0; v.co.y *= 0.35
        q = Vector((0, 0, 1)).rotation_difference(ax)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(tip0 + ax * 0.12) @ q.to_matrix().to_4x4(), verts=r["verts"])
        objs.append(new_obj("spear_point", bm, flat_mat("flint", (0.42, 0.44, 0.48), rough=0.45), coll))
        bm = bmesh.new(); cyl(bm, tip0 - ax * 0.05, tip0 + ax * 0.02, rr * 1.4, rr * 1.4)
        objs.append(new_obj("spear_binding", bm, flat_mat("strap", (0.30, 0.19, 0.10)), coll))
    elif kind in ("fish", "fish_at"):
        bm = bmesh.new()
        s = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        bmesh.ops.scale(bm, vec=(0.04, 0.1, 0.26), verts=s["verts"]); bmesh.ops.translate(bm, vec=c - Vector((0, 0, 0.31)), verts=s["verts"])
        t = bmesh.ops.create_cone(bm, cap_ends=True, segments=3, radius1=0.07, radius2=0.0, depth=0.08)
        bmesh.ops.scale(bm, vec=(0.3, 1, 1), verts=t["verts"]); bmesh.ops.translate(bm, vec=c - Vector((0, 0, 0.03)), verts=t["verts"])
        objs.append(new_obj("fish", bm, flat_mat("fish", (0.30, 0.45, 0.55), rough=0.35), coll))
    elif kind == "fruit":
        bm = bmesh.new(); s = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.06)
        bmesh.ops.translate(bm, vec=c + (head_w(arm, "head") - c).normalized() * 0.04, verts=s["verts"])
        objs.append(new_obj("fruit", bm, flat_mat("fruit", (0.95, 0.35, 0.12)), coll))
    elif kind == "fruit_palm":   # a big ripe fruit with a stalk and a leaf, resting in the palm
        bm = bmesh.new(); s = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=FRUIT_R)
        bmesh.ops.scale(bm, vec=(1.0, 1.0, 0.92), verts=s["verts"])
        bmesh.ops.translate(bm, vec=c, verts=s["verts"])
        objs.append(new_obj("fruit", bm, flat_mat("fruit", (0.95, 0.35, 0.12)), coll))
        bm = bmesh.new(); st = bmesh.ops.create_cone(bm, cap_ends=True, segments=5, radius1=0.008, radius2=0.005, depth=0.04)
        bmesh.ops.translate(bm, vec=c + ax.normalized() * (FRUIT_R + 0.01), verts=st["verts"])
        lf = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.03)
        bmesh.ops.scale(bm, vec=(1.6, 0.6, 0.2), verts=lf["verts"])
        bmesh.ops.translate(bm, vec=c + ax.normalized() * (FRUIT_R + 0.015) + Vector((0.03, 0, 0)), verts=lf["verts"])
        objs.append(new_obj("fruit_stalk", bm, flat_mat("leaf_green", (0.25, 0.5, 0.15)), coll))
    elif kind == "shell":
        bm = bmesh.new(); shell_bm(bm, c, ax, 0.04 if r else 0.05)
        objs.append(new_obj("trade_shell", bm, M["shell"], coll))
    elif kind == "sack":
        bm = bmesh.new(); s = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        bmesh.ops.scale(bm, vec=SACK_R, verts=s["verts"])
        if isinstance(ax, Matrix):            # carried in the arms / hanging: an upright tied bag
            for v in s["verts"]:
                t = v.co.y / SACK_R[1]          # +1 at the mouth (top), -1 at the bottom
                k = 1.0 - 0.28 * max(0.0, t) ** 2 + 0.12 * max(0.0, -t)    # narrower towards the mouth, full bottom
                v.co.x *= k * 1.05; v.co.z *= k * 1.25
                if t < -0.6:
                    v.co.y = -SACK_R[1] * (0.6 + (-t - 0.6) * 0.6)         # flattened base
            nk = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.045, radius2=0.022, depth=0.07)
            bmesh.ops.rotate(bm, cent=Vector(), matrix=Matrix.Rotation(math.radians(-90), 3, "X"), verts=nk["verts"])
            bmesh.ops.translate(bm, vec=Vector((0, SACK_R[1] * 0.86 + 0.03, 0)), verts=nk["verts"])
            bmesh.ops.transform(bm, matrix=ax.to_4x4(), verts=list(bm.verts))
        else:
            for v in s["verts"]:
                v.co.z -= 0.35 * SACK_R[2] * (v.co.y / SACK_R[1]) ** 2   # ends droop over the shoulder
            bmesh.ops.transform(bm, matrix=Matrix(F).to_4x4(), verts=s["verts"])
        bmesh.ops.translate(bm, vec=c, verts=s["verts"])
        objs.append(new_obj("sack", bm, flat_mat("grain", (0.85, 0.70, 0.40)), coll))
        if not isinstance(ax, Matrix):
            bone = "spine_05"          # on the shoulder: rides with the body; in the hands: follows the hand
    if r == -1 and kind in ("fish", "fish_at", "sack"):
        # hanging things: follow the fist's position only, so they keep hanging straight down
        # (bone-parented they would swing with every wrist turn of the interpolated pose)
        upd()
        knuckle = f"middle_01_{side}"
        hw = arm.matrix_world @ arm.pose.bones[knuckle].head
        for o in objs:
            con = o.constraints.new("CHILD_OF"); con.target = arm; con.subtarget = knuckle
            con.use_rotation_x = con.use_rotation_y = con.use_rotation_z = False
            con.use_scale_x = con.use_scale_y = con.use_scale_z = False
            con.inverse_matrix = Matrix.Translation(-hw)
            o["hang_owner"] = arm.name
        return objs
    for o in objs:
        bone_parent(o, arm, bone)


def villager(model, tribe, wealth, kind, loc, rot_deg, coll, seed=0, size=None, props=None, report=None, root_rot=None):
    rng = random.Random(seed)
    root, arm, mesh = U.load(model)
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(rot_deg))
    upd()
    F = Matrix.Rotation(math.radians(rot_deg), 3, "Z")
    recolor(mesh, tribe, SKINS[seed % len(SKINS)], rng)
    TWIST.clear(); KNEEL_TOES.clear()
    holds = seat_pose(arm, mesh, kind, F)
    for sd, d in KNEEL_TOES:
        toes_to(arm, mesh, sd, d)
    if report is not None:
        report.extend(check(arm, mesh, f"{model}/{kind}"))
        for sd, tw in TWIST.items():
            if abs(tw) > 80:
                report.append(f"{model}/{kind}: forearm_{sd} twisted {tw:.0f} deg")
    h, w = size or (rng.uniform(0.93, 1.07), rng.uniform(0.92, 1.1))
    base = root.scale.x
    root.scale = (base * w, base * w, base * h)
    if root_rot:
        root.rotation_euler = root_rot
    upd()
    if not root_rot:
        mz = ground_clamp(root, mesh)
        if report is not None and mz < -0.02:
            report.append(f"{model}/{kind}: body was {-mz:.2f} m under the ground -> raised")
    # re-read the grips after scaling (the specs were taken before)
    holds2 = []
    for hd in holds:
        k, s, c, ax, r = hd
        if k in ("torch", "club", "axe", "axe2", "axe_up", "fish", "fruit"):
            c, ax2, r = tunnel(arm, s)
            ax = ax2
        elif k == "shell":
            n = palm_normal(arm, s); m = head_w(arm, f"middle_01_{s}"); hh = head_w(arm, f"hand_{s}")
            c, ax = m - (m - hh) * 0.35 + n * 0.03, n
        elif k == "sack":
            sh = head_w(arm, "upperarm_l"); c = sh + F @ Vector((-0.03, 0.06, SACK_R[2] + 0.06))
        holds2.append((k, s, c, ax, r))
    bvh = body_bvh(mesh)
    necklace(arm, mesh, bvh, wealth, coll, F)
    if wealth == 3:
        pouch(arm, mesh, bvh, coll, F)
    for hd in holds2:
        build_hold(arm, hd, coll, F)
    if props and "basket" in props:
        basket(arm, mesh, bvh, coll, F)
    return root, arm, mesh
