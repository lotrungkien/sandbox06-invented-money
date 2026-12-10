"""Sandbox 06 villagers built on the user's 'Bill' low-poly characters (UE skeleton).
- tribe = shorts colour, lighter skin tones, per-villager body size
- poses made in code by aiming bones (anatomical directions, independent of bone axes)
- props (shell necklace, pouch, axe, torch, basket, fish, shell in hand) placed by ray-casting the posed body
  and parented to bones, so they move with the skeleton
"""
import bpy, bmesh, glob, math, os, random
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

# character FBX files (not in the repo): set S06_CHAR_DIR or put them in assets/characters
SRC = os.environ.get("S06_CHAR_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "characters"))
MODELS = ["Bill01", "Bill02", "Bill03", "Bill04", "Bill05", "Bill08", "Bill09", "Bill11", "Bill12"]
TRIBES = {  # shorts colour, darker accent (bands)
    "fisher": ((0.10, 0.36, 0.62), (0.05, 0.18, 0.32)),
    "gardener": ((0.70, 0.12, 0.08), (0.38, 0.06, 0.04)),
    "forester": ((0.26, 0.46, 0.14), (0.13, 0.24, 0.07)),
}
SKINS = [(0.78, 0.50, 0.32), (0.70, 0.43, 0.26), (0.84, 0.57, 0.38), (0.60, 0.36, 0.21), (0.74, 0.47, 0.30), (0.66, 0.40, 0.24)]
SHELL = (0.45, 1.0, 0.80)
_mat_cache = {}


def flat_mat(name, color, rough=0.75, emit=0.0, metallic=0.0):
    key = (name, tuple(round(c, 3) for c in color), emit)
    if key in _mat_cache:
        return _mat_cache[key]
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    _mat_cache[key] = m
    return m


def load(model):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=glob.glob(f"{SRC}/*SKM_{model}_1*")[0])
    new = set(bpy.data.objects) - before
    for o in list(new):
        if o.type == "MESH" and "LOD1" in o.name:
            new.discard(o); bpy.data.objects.remove(o)
    root = [o for o in new if o.parent is None][0]
    arm = [o for o in new if o.type == "ARMATURE"][0]
    mesh = [o for o in new if o.type == "MESH"][0]
    return root, arm, mesh


def recolor(mesh, tribe, skin, rng):
    shorts, accent = TRIBES[tribe]
    jitter = lambda c, k: tuple(min(1, max(0, x * (1 + rng.uniform(-k, k)))) for x in c)
    mw = mesh.matrix_world
    for i, slot in enumerate(mesh.material_slots):
        nm = slot.material.name
        zs = [(mw @ p.center).z for p in mesh.data.polygons if p.material_index == i]
        if not zs:
            continue
        lo, hi = min(zs), max(zs)
        if nm.startswith("MI_002_2"):
            slot.material = flat_mat("skin", skin, rough=0.65)
        elif hi < 1.2 and hi - lo > 0.25:
            slot.material = flat_mat("shorts_" + tribe, jitter(shorts, 0.08), rough=0.9)
        elif hi < 0.5:
            slot.material = flat_mat("band_" + tribe, accent, rough=0.9)
        elif nm.startswith("MI_008_11") and lo > 1.5:  # headband in shorts colour
            slot.material = flat_mat("band_" + tribe, accent, rough=0.9)
        # hair / brows keep their own colours


# ------------------------------------------------------------------ posing
def upd():
    bpy.context.view_layer.update()


def head_w(arm, name):
    return arm.matrix_world @ arm.pose.bones[name].head


def rot_world(arm, name, R):
    """rotate a pose bone in world space about its own head"""
    pb = arm.pose.bones[name]
    Mw = arm.matrix_world @ pb.matrix
    h = Mw.translation.copy()
    new = Matrix.Translation(h) @ R.to_matrix().to_4x4() @ Matrix.Translation(-h) @ Mw
    pb.matrix = arm.matrix_world.inverted() @ new
    pb.scale = (1.0, 1.0, 1.0)   # rotations only: never let rounding creep into bone scale
    upd()


def aim(arm, name, child, target_dir, front_frame):
    d = (head_w(arm, child) - head_w(arm, name)).normalized()
    t = (front_frame @ Vector(target_dir)).normalized()
    rot_world(arm, name, d.rotation_difference(t))


def bend(arm, name, axis, deg, front_frame):
    rot_world(arm, name, Quaternion((front_frame @ Vector(axis)).normalized(), math.radians(deg)))


def palm_normal(arm, side):
    h = head_w(arm, f"hand_{side}"); m = head_w(arm, f"middle_01_{side}")
    across = head_w(arm, f"index_01_{side}") - head_w(arm, f"pinky_01_{side}")
    n = across.cross(m - h).normalized()
    return n if side == "r" else -n


def palm_to(arm, side, want):
    """twist the forearm about its own axis so the palm faces 'want'"""
    f = (head_w(arm, f"hand_{side}") - head_w(arm, f"lowerarm_{side}")).normalized()
    n = palm_normal(arm, side)
    a = (n - f * n.dot(f)).normalized(); b = (want - f * want.dot(f)).normalized()
    ang = math.atan2(f.dot(a.cross(b)), a.dot(b))
    rot_world(arm, f"lowerarm_{side}", Quaternion(f, ang))


def fist(arm, side, amount=1.0):
    n = palm_normal(arm, side)
    for f in ("index", "middle", "ring", "pinky"):
        for k, ang in ((1, 70), (2, 80), (3, 60)):
            nm = f"{f}_0{k}_{side}"; ch = f"{f}_0{k + 1}_{side}" if k < 3 else None
            if nm not in arm.pose.bones:
                continue
            a = head_w(arm, nm)
            b = head_w(arm, ch) if ch else a + (a - head_w(arm, f"{f}_0{k - 1}_{side}"))
            d = (b - a).normalized()
            rot_world(arm, nm, Quaternion(d.cross(n).normalized(), math.radians(ang * amount)))
    for k, ang in ((2, 35), (3, 30)):
        nm = f"thumb_0{k}_{side}"
        a = head_w(arm, nm); b = head_w(arm, f"thumb_0{k + 1}_{side}") if k < 3 else a + (a - head_w(arm, "thumb_02_" + side))
        rot_world(arm, nm, Quaternion((b - a).normalized().cross(n).normalized(), math.radians(ang * amount)))


def pose(arm, kind, frame):
    """character-local frame: x = character's left, -y = front, z = up"""
    F = frame
    A = lambda bone, child, d: aim(arm, bone, child, d, F)
    B = lambda bone, ax, deg: bend(arm, bone, ax, deg, F)
    arms_down = lambda sx=0.2, fwd=0.02: (A("upperarm_l", "lowerarm_l", (sx, fwd, -1)), A("upperarm_r", "lowerarm_r", (-sx, fwd, -1)),
                                           A("lowerarm_l", "hand_l", (0.12, -0.12, -1)), A("lowerarm_r", "hand_r", (-0.12, -0.12, -1)))
    if kind == "idle":
        arms_down(); fist(arm, "l", 0.35); fist(arm, "r", 0.35)
    elif kind == "poor":  # hunched, head down, arms hanging in front
        for b, deg in (("spine_02", 6), ("spine_03", 8), ("spine_04", 8), ("spine_05", 6), ("neck_01", 10), ("head", 14)):
            B(b, (1, 0, 0), deg)
        for s, sx in (("l", 0.05), ("r", -0.05)):
            A(f"upperarm_{s}", f"lowerarm_{s}", (sx, -0.35, -1)); A(f"lowerarm_{s}", f"hand_{s}", (sx * 0.5, -0.45, -1))
        for s in ("l", "r"):
            A(f"thigh_{s}", f"calf_{s}", (0, -0.12, -1)); A(f"calf_{s}", f"foot_{s}", (0, 0.1, -1))
        fist(arm, "l", 0.25); fist(arm, "r", 0.25)
    elif kind == "rich":  # chest out, chin up, fists on hips
        for b, deg in (("spine_03", -4), ("spine_04", -5), ("spine_05", -3), ("neck_01", -6), ("head", -6)):
            B(b, (1, 0, 0), deg)
        A("upperarm_l", "lowerarm_l", (0.75, 0.25, -0.65)); A("upperarm_r", "lowerarm_r", (-0.75, 0.25, -0.65))
        upd()
        for s, sx in (("l", 1), ("r", -1)):
            hip = head_w(arm, f"thigh_{s}") + F @ Vector((sx * 0.07, -0.01, 0.12))
            d = hip - head_w(arm, f"lowerarm_{s}")
            aim(arm, f"lowerarm_{s}", f"hand_{s}", F.inverted() @ d, F)
        fist(arm, "l"); fist(arm, "r")
    elif kind == "rally":  # right fist raised, weight forward
        B("spine_04", (1, 0, 0), -4)
        A("upperarm_r", "lowerarm_r", (-0.2, -0.15, 1)); A("lowerarm_r", "hand_r", (-0.05, -0.1, 1))
        A("upperarm_l", "lowerarm_l", (0.35, -0.3, -0.9)); A("lowerarm_l", "hand_l", (0.2, -0.9, -0.3))
        A("thigh_l", "calf_l", (0.05, -0.35, -1)); A("calf_l", "foot_l", (0, 0.05, -1))
        A("thigh_r", "calf_r", (-0.05, 0.15, -1))
        B("head", (1, 0, 0), -10)
        fist(arm, "l"); fist(arm, "r")
    elif kind == "chop":  # axe swung up over the right shoulder, both hands
        B("spine_04", (1, 0, 0), -6); B("spine_03", (0, 0, 1), 12)
        A("upperarm_r", "lowerarm_r", (-0.35, -0.2, 0.9)); A("lowerarm_r", "hand_r", (0.1, 0.2, 1))
        A("upperarm_l", "lowerarm_l", (0.05, -0.55, 0.7)); A("lowerarm_l", "hand_l", (-0.45, 0.0, 0.9))
        A("thigh_l", "calf_l", (0.12, -0.25, -1)); A("thigh_r", "calf_r", (-0.12, 0.15, -1))
        fist(arm, "l"); fist(arm, "r")
    elif kind == "carry":  # hands gripping the basket straps at the chest
        for s, sx in (("l", 1), ("r", -1)):
            A(f"upperarm_{s}", f"lowerarm_{s}", (sx * 0.25, -0.15, -1)); A(f"lowerarm_{s}", f"hand_{s}", (-sx * 0.25, -0.75, 0.75))
        B("spine_03", (1, 0, 0), 6)
        fist(arm, "l"); fist(arm, "r")
    elif kind == "offer":  # right arm held out, palm up, with a shell
        A("upperarm_r", "lowerarm_r", (-0.25, -0.75, -0.55)); A("lowerarm_r", "hand_r", (0.05, -1, -0.05))
        palm_to(arm, "r", Vector((0, 0, 1)))
        A("upperarm_l", "lowerarm_l", (0.12, -0.05, -1)); A("lowerarm_l", "hand_l", (0.05, -0.25, -1))
        B("spine_04", (1, 0, 0), 4); B("head", (1, 0, 0), 6)
        fist(arm, "r", 0.3); fist(arm, "l", 0.35)
    elif kind == "torch":  # torch held up and forward, leading the crowd
        B("spine_04", (1, 0, 0), -4); B("head", (1, 0, 0), -8)
        A("upperarm_r", "lowerarm_r", (-0.35, -0.5, 0.6)); A("lowerarm_r", "hand_r", (0.05, -0.85, 0.45))
        A("upperarm_l", "lowerarm_l", (0.35, -0.3, -0.9)); A("lowerarm_l", "hand_l", (0.2, -0.9, -0.3))
        A("thigh_l", "calf_l", (0.05, -0.35, -1)); A("calf_l", "foot_l", (0, 0.05, -1))
        A("thigh_r", "calf_r", (-0.05, 0.15, -1))
        fist(arm, "l"); fist(arm, "r")


# ------------------------------------------------------------------ props
def body_bvh(mesh):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = mesh.evaluated_get(dg)
    me = ev.to_mesh()
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(mesh.matrix_world)
    t = BVHTree.FromBMesh(bm); bm.free(); ev.to_mesh_clear()
    return t


def surface(bvh, origin, direction):
    hit = bvh.ray_cast(origin, direction.normalized())
    return hit[0], hit[1]


def bone_parent(obj, arm, bone):
    upd()
    mw = obj.matrix_world.copy()
    obj.parent = arm; obj.parent_type = "BONE"; obj.parent_bone = bone
    upd(); obj.matrix_world = mw


def new_obj(name, bm, material, coll):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); o.data.materials.append(material); coll.objects.link(o)
    return o


def shell_bm(bm, loc, normal, size=0.022):
    """little cone shell sitting on the surface, tip pointing out"""
    ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=5, radius1=size, radius2=0.0, depth=size * 1.3)
    q = Vector((0, 0, 1)).rotation_difference(normal)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(loc + normal * size * 0.75) @ q.to_matrix().to_4x4(), verts=ret["verts"])


def necklace(arm, mesh, bvh, wealth, coll, F):
    counts = [0, 3, 7, 13]
    if wealth == 0:
        return
    neck = head_w(arm, "neck_01"); chest = head_w(arm, "spine_05")
    up = (neck - chest).normalized()
    # lay the loop out in the chest's own frame (the pose may lean or twist the chest away from the feet's yaw)
    pb = arm.pose.bones["spine_05"]
    R = arm.matrix_world.to_3x3()
    turn = (R @ pb.matrix.to_3x3()).normalized() @ (R @ pb.bone.matrix_local.to_3x3()).normalized().inverted()
    F = (turn @ F).normalized()
    neck = neck + F @ Vector((0, -0.01, 0)) * 0
    m_sh = flat_mat("shell", SHELL, rough=0.3, emit=0.35)
    rows = [(counts[wealth], 0.0)] + ([(9, 0.055)] if wealth == 3 else [])
    bm = bmesh.new()
    axis_dir = up

    def on_chest(a, z):
        """the skin point nearest to a spot on a U-shaped loop laid in front of the chest"""
        target = neck + up * z
        outdir = F @ Vector((math.sin(a), -math.cos(a), 0))
        q = target + outdir * 0.13
        loc, nrm, _, dist = bvh.find_nearest(q, 0.12)
        if loc is None:
            return None
        if nrm.dot(outdir) < 0:
            nrm = -nrm
        return loc, (nrm + outdir).normalized()

    for n, drop in rows:
        span = min(110, 20 * (n - 1))
        half = [(k, math.radians(-span / 2 + span * k / max(1, n - 1))) for k in range(n)]
        for k, a in half:
            if a > 1e-6:
                continue                   # placed together with its mirror below
            z = -0.05 - drop - 0.09 * math.cos(a) ** 2      # a U-shaped loop: lower at the centre of the chest
            pts = [on_chest(a, z)] + ([on_chest(-a, z)] if abs(a) > 1e-6 else [])
            if any(p is None for p in pts):
                continue                   # keep the loop symmetric: drop the pair rather than one side
            for loc, nrm in pts:
                shell_bm(bm, loc, nrm, 0.016 + 0.003 * (wealth == 3))
    o = new_obj("necklace", bm, m_sh, coll)
    bone_parent(o, arm, "spine_05")


def pouch(arm, mesh, bvh, coll, F):
    p = head_w(arm, "thigh_l") + Vector((0, 0, 0.1))
    d = F @ Vector((1, -0.3, 0))
    loc, nrm = surface(bvh, p + d * 0.5, -d)
    bm = bmesh.new(); r = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.055)
    bmesh.ops.scale(bm, vec=(0.8, 0.8, 1.1), verts=r["verts"])
    bmesh.ops.translate(bm, vec=loc + nrm * 0.05 - Vector((0, 0, 0.05)), verts=r["verts"])
    o = new_obj("pouch", bm, flat_mat("pouch", (0.40, 0.25, 0.12)), coll); bone_parent(o, arm, "pelvis")
    bm = bmesh.new(); shell_bm(bm, loc + nrm * 0.1 - Vector((0, 0, 0.05)), nrm, 0.02)
    o2 = new_obj("pouchshell", bm, flat_mat("shell", SHELL, rough=0.3, emit=0.35), coll); bone_parent(o2, arm, "pelvis")


def grip(arm, side):
    """centre of the closed fist and the axis a held stick runs along"""
    h = head_w(arm, f"hand_{side}"); m = head_w(arm, f"middle_01_{side}")
    n = palm_normal(arm, side)
    centre = m + n * 0.028 + (m - h).normalized() * 0.01
    axis = (head_w(arm, f"index_01_{side}") - head_w(arm, f"pinky_01_{side}")).normalized()
    return centre, axis


def stick(bm, centre, axis, below, above, r):
    ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=r, radius2=r * 0.85, depth=below + above)
    q = Vector((0, 0, 1)).rotation_difference(axis)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(centre + axis * (above - below) / 2) @ q.to_matrix().to_4x4(), verts=ret["verts"])


def held_axis(arm, side, want):
    f = (head_w(arm, f"hand_{side}") - head_w(arm, f"lowerarm_{side}")).normalized()
    a = want - f * want.dot(f)
    return a.normalized()


def axe_in_hand(arm, side, coll, want, front):
    c, _ = grip(arm, side)
    ax = held_axis(arm, side, want)
    bm = bmesh.new(); stick(bm, c, ax, 0.12, 0.55, 0.016)
    o = new_obj("axe_handle", bm, flat_mat("wood_light", (0.62, 0.42, 0.24)), coll); bone_parent(o, arm, f"hand_{side}")
    out = Vector((0, 0, 1)) + front
    side_v = (out - ax * out.dot(ax)).normalized()  # blade sticks out in the swing plane
    bm = bmesh.new(); r = bmesh.ops.create_cube(bm, size=1.0)
    for v in r["verts"]:
        v.co = Vector((v.co.x * 0.2 * (1.3 if v.co.x > 0 else 1.0), v.co.y * 0.025, v.co.z * (0.2 if v.co.x > 0 else 0.08)))
    m = Matrix((side_v, ax.cross(side_v), ax)).transposed().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(c + ax * 0.5 + side_v * 0.09) @ m, verts=r["verts"])
    o = new_obj("axe_blade", bm, flat_mat("iron", (0.55, 0.56, 0.60), rough=0.4, metallic=0.6), coll); bone_parent(o, arm, f"hand_{side}")


def torch_in_hand(arm, side, coll):
    c, _ = grip(arm, side)
    ax = held_axis(arm, side, Vector((0, 0, 1)))
    bm = bmesh.new(); stick(bm, c, ax, 0.12, 0.42, 0.02)
    o = new_obj("torch", bm, flat_mat("wood", (0.40, 0.25, 0.13)), coll); bone_parent(o, arm, f"hand_{side}")
    bm = bmesh.new()
    q = Vector((0, 0, 1)).rotation_difference(ax).to_matrix().to_4x4()
    rr = random.Random(int(c.x * 1000))
    r = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.075)
    for v in r["verts"]:
        v.co = Vector((v.co.x, v.co.y, v.co.z * 1.1 if v.co.z < 0 else v.co.z * 2.6)) + Vector([rr.uniform(-0.012, 0.012) for _ in range(3)])
    bmesh.ops.transform(bm, matrix=Matrix.Translation(c + ax * 0.5) @ q, verts=r["verts"])
    fl = flat_mat("flame", (1.0, 0.24, 0.0), emit=1.1)
    fl.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.0
    fl.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.02, 0, 1)
    o = new_obj("flame", bm, fl, coll); bone_parent(o, arm, f"hand_{side}")
    li = bpy.data.lights.new("torchlight", "POINT"); li.energy = 60; li.color = (1.0, 0.45, 0.15); li.shadow_soft_size = 0.15
    lo = bpy.data.objects.new("torchlight", li); coll.objects.link(lo); lo.location = c + ax * 0.82
    bone_parent(lo, arm, f"hand_{side}")


def fish_in_hand(arm, side, coll):
    c, ax = grip(arm, side)
    bm = bmesh.new(); r = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    bmesh.ops.scale(bm, vec=(0.03, 0.08, 0.24), verts=r["verts"])
    bmesh.ops.translate(bm, vec=c - Vector((0, 0, 0.28)), verts=r["verts"])
    t = bmesh.ops.create_cone(bm, cap_ends=True, segments=3, radius1=0.06, radius2=0.0, depth=0.07)
    bmesh.ops.scale(bm, vec=(0.3, 1, 1), verts=t["verts"]); bmesh.ops.translate(bm, vec=c - Vector((0, 0, 0.02)), verts=t["verts"])
    o = new_obj("fish", bm, flat_mat("fish", (0.30, 0.45, 0.55), rough=0.35), coll); bone_parent(o, arm, f"hand_{side}")


def shell_in_hand(arm, side, coll):
    h = head_w(arm, f"hand_{side}"); m = head_w(arm, f"middle_01_{side}")
    n = palm_normal(arm, side)
    bm = bmesh.new(); shell_bm(bm, m + n * 0.04 - (m - h) * 0.4, n, 0.045)
    o = new_obj("trade_shell", bm, flat_mat("shell", SHELL, rough=0.3, emit=0.35), coll); bone_parent(o, arm, f"hand_{side}")


def basket(arm, mesh, bvh, coll, F):
    s3 = head_w(arm, "spine_04"); back = F @ Vector((0, 1, 0))
    loc, nrm = surface(bvh, s3 + back * 0.5, -back)
    centre = loc + back * 0.15 - Vector((0, 0, 0.02))
    bm = bmesh.new(); r = bmesh.ops.create_cone(bm, cap_ends=True, segments=9, radius1=0.12, radius2=0.16, depth=0.36)
    bmesh.ops.translate(bm, vec=centre, verts=r["verts"])
    for k in range(4):
        f = bmesh.ops.create_icosphere(bm, subdivisions=0, radius=0.045)
        bmesh.ops.translate(bm, vec=centre + Vector((random.uniform(-0.06, 0.06), random.uniform(-0.06, 0.06), 0.19)), verts=f["verts"])
    o = new_obj("basket", bm, flat_mat("basket", (0.62, 0.43, 0.20)), coll); bone_parent(o, arm, "spine_04")
    # straps follow the body surface over each shoulder (ray-cast samples, lifted off the skin)
    for sx in (-1, 1):
        pts = []
        s_ = "l" if sx > 0 else "r"
        # the strap rides on the top of the shoulder, half-way between the neck and the shoulder joint
        # (rays aimed at this point never reach the head, which sits well inside it)
        top = head_w(arm, f"clavicle_{s_}").lerp(head_w(arm, f"upperarm_{s_}"), 0.6)
        p = top + Vector((0, 0, -0.04))
        for t in [i / 10 for i in range(11)]:
            ang = math.pi * t  # from back (0) over the top to the front (pi)
            d = F @ Vector((0, math.cos(ang), math.sin(ang) * 0.9))
            d.normalize()
            l2, n2 = surface(bvh, p + d * 0.3, -d)
            if l2 is not None and (l2 - p).length < 0.2:
                pts.append(l2 + n2 * 0.012)
        if len(pts) > 2:
            cu = bpy.data.curves.new("strap", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.009
            sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
            for i, p in enumerate(pts):
                sp.points[i].co = (*p, 1)
            so = bpy.data.objects.new("strap", cu); so.data.materials.append(flat_mat("strap", (0.30, 0.19, 0.10))); coll.objects.link(so)
            bone_parent(so, arm, "spine_05")


def villager(model, tribe, wealth, kind, loc, rot_deg, coll, seed=0, size=None, props=None):
    rng = random.Random(seed)
    root, arm, mesh = load(model)
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(rot_deg))
    upd()
    F = Matrix.Rotation(math.radians(rot_deg), 3, "Z")
    recolor(mesh, tribe, SKINS[seed % len(SKINS)], rng)
    pose(arm, kind, F)
    h, w = size or (rng.uniform(0.93, 1.07), rng.uniform(0.92, 1.1))
    base = root.scale.x
    root.scale = (base * w, base * w, base * h)
    upd()
    bvh = body_bvh(mesh)
    necklace(arm, mesh, bvh, wealth, coll, F)
    if wealth == 3:
        pouch(arm, mesh, bvh, coll, F)
    for p in (props or []):
        if p == "axe":
            axe_in_hand(arm, "r", coll, F @ (Vector((0, 1, 0.35)) if kind == "chop" else Vector((0, 0, 1))), F @ Vector((0, -1, 0)))
        elif p == "torch":
            torch_in_hand(arm, "r", coll)
        elif p == "fish":
            fish_in_hand(arm, "l", coll)
        elif p == "shell":
            shell_in_hand(arm, "r", coll)
        elif p == "basket":
            basket(arm, mesh, bvh, coll, F)
    return root, arm, mesh
