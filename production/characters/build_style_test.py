"""Sandbox 06 style test: painterly low-poly island diorama (original designs).
Builds the scene procedurally. Usage:
  python build_style_test.py --shot day|lineup|night [--out DIR] [--samples N] [--res 1600x900] [--engine CYCLES|BLENDER_EEVEE]
Saves the .blend next to the render.
"""
import argparse, math, os, random, sys
import bpy, bmesh
from mathutils import Vector, Euler, Matrix, noise

R = random.Random(6)

# ------------------------------------------------------------------ palette (channel brand: navy / amber / orange / mint)
PAL = dict(
    sand=(0.86, 0.74, 0.52), sand_dark=(0.70, 0.56, 0.36), grass=(0.30, 0.52, 0.16), grass_light=(0.52, 0.66, 0.20),
    rock=(0.45, 0.42, 0.40), seabed=(0.10, 0.55, 0.55), deep=(0.03, 0.12, 0.25), water=(0.10, 0.45, 0.55),
    wood=(0.45, 0.28, 0.15), wood_light=(0.62, 0.42, 0.24), roof_forest=(0.80, 0.52, 0.16), roof_fish=(0.16, 0.42, 0.62),
    roof_garden=(0.82, 0.36, 0.20), leaf=(0.20, 0.42, 0.18), leaf2=(0.30, 0.50, 0.20), pine=(0.12, 0.33, 0.20),
    palm=(0.35, 0.58, 0.22), grain=(0.85, 0.70, 0.40), shell=(0.45, 1.0, 0.80), cloth_fish=(0.18, 0.45, 0.70),
    cloth_fish2=(0.25, 0.62, 0.66), cloth_garden=(0.85, 0.42, 0.20), cloth_garden2=(0.70, 0.25, 0.20),
    cloth_forest=(0.80, 0.55, 0.15), cloth_forest2=(0.30, 0.42, 0.18), hat=(0.88, 0.78, 0.50), fruit=(0.95, 0.35, 0.15),
    torch=(1.0, 0.30, 0.04), metal=(0.55, 0.55, 0.58),
)
SKINS = [(0.92, 0.74, 0.60), (0.78, 0.56, 0.40), (0.58, 0.40, 0.27), (0.40, 0.26, 0.17), (0.86, 0.66, 0.50)]

_mats = {}


def mat(name, color, rough=0.85, emit=0.0, painted=True, metallic=0.0):
    key = (name, color, emit)
    if key in _mats:
        return _mats[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if painted:
        # hand-painted feel: subtle large-scale value variation + slight top-light gradient
        tex = nt.nodes.new("ShaderNodeTexNoise"); tex.inputs["Scale"].default_value = 1.6; tex.inputs["Detail"].default_value = 1.0
        coord = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(coord.outputs["Object"], tex.inputs["Vector"])
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        c = color
        ramp.color_ramp.elements[0].color = (c[0] * 0.82, c[1] * 0.82, c[2] * 0.82, 1)
        ramp.color_ramp.elements[1].color = (min(1, c[0] * 1.12), min(1, c[1] * 1.12), min(1, c[2] * 1.12), 1)
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*color, 1)
    if 0 < emit < 2:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.02, 0.0, 1)
    if emit > 0:
        bsdf.inputs["Emission Color"].default_value = (*color, 1)
        bsdf.inputs["Emission Strength"].default_value = emit
    _mats[key] = m
    return m


def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def mesh_obj(name, bm, material, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), coll=None, flat=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = not flat
    o = bpy.data.objects.new(name, me)
    o.location = loc; o.rotation_euler = rot; o.scale = scale
    if material:
        o.data.materials.append(material)
    return link(o, coll)


def bm_cube(sx=1, sy=1, sz=1, taper=1.0, z0=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx; v.co.y *= sy; v.co.z = (v.co.z + 0.5) * sz + z0
        if v.co.z > z0 + sz * 0.5:
            v.co.x *= taper; v.co.y *= taper
    return bm


def bm_cone(r1, r2, h, seg=6, z0=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1, radius2=r2, depth=h)
    for v in bm.verts:
        v.co.z += h / 2 + z0
    return bm


def bm_ico(r, sub=1, sx=1, sy=1, sz=1, jitter=0.0):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=r)
    for v in bm.verts:
        v.co.x *= sx; v.co.y *= sy; v.co.z *= sz
        if jitter:
            v.co += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))) * jitter * r
    return bm


def bm_cyl(r, h, seg=6, z0=0.0):
    return bm_cone(r, r, h, seg, z0)


def parent(child, par):
    child.parent = par
    return child


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), coll=None, scale=1.0):
    e = bpy.data.objects.new(name, None)
    e.location = loc; e.rotation_euler = rot; e.scale = (scale, scale, scale)
    return link(e, coll)


# ------------------------------------------------------------------ terrain
def island(name, cx, cy, radius, height, seed, coll):
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=46, y_segments=46, size=radius * 1.45)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        d = math.hypot(x, y) / radius
        n = noise.noise(Vector((x * 0.07 + seed, y * 0.07 - seed, seed)))
        shape = max(0.0, 1.0 - d ** 2.2) + 0.12 * n
        z = height * (shape ** 0.8 if shape > 0 else shape) - 1.2 - 5.0 * max(0.0, d - 1.0)
        z += 0.25 * noise.noise(Vector((x * 0.3, y * 0.3, seed * 2)))
        v.co.z = max(z, -3.4)
        v.co.x += cx; v.co.y += cy
    bmesh.ops.triangulate(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me), coll)
    # height-blended material: seabed -> sand -> grass
    m = bpy.data.materials.new(name + "_mat"); m.use_nodes = True; nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]; bsdf.inputs["Roughness"].default_value = 0.95
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(geo.outputs["Position"], sep.inputs[0])
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.35
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    add = nt.nodes.new("ShaderNodeMath"); add.operation = "MULTIPLY_ADD"
    nt.links.new(nz.outputs["Fac"], add.inputs[0]); add.inputs[1].default_value = 0.6; nt.links.new(sep.outputs["Z"], add.inputs[2])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); cr = ramp.color_ramp
    cr.elements[0].position = 0.0; cr.elements[0].color = (*PAL["deep"], 1)
    e0 = cr.elements.new(0.1); e0.color = (*PAL["seabed"], 1)
    cr.elements[1].position = 0.18; cr.elements[1].color = (*PAL["sand_dark"], 1)
    for pos, col in ((0.24, PAL["sand"]), (0.31, PAL["sand"]), (0.345, PAL["grass_light"]), (0.55, PAL["grass"]), (0.8, (0.26, 0.42, 0.18)), (1.0, PAL["rock"])):
        e = cr.elements.new(pos); e.color = (*col, 1)
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = -2.6; mr.inputs["From Max"].default_value = height
    nt.links.new(add.outputs[0], mr.inputs["Value"]); nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nz2 = nt.nodes.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 0.9; nz2.inputs["Detail"].default_value = 3
    nt.links.new(geo.outputs["Position"], nz2.inputs["Vector"])
    vr = nt.nodes.new("ShaderNodeMapRange"); vr.inputs["From Min"].default_value = 0.35; vr.inputs["From Max"].default_value = 0.65
    vr.inputs["To Min"].default_value = 0.78; vr.inputs["To Max"].default_value = 1.15
    nt.links.new(nz2.outputs["Fac"], vr.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMix"); mul.data_type = "RGBA"; mul.blend_type = "MULTIPLY"; mul.inputs["Factor"].default_value = 1.0
    nt.links.new(ramp.outputs["Color"], mul.inputs[6]); nt.links.new(vr.outputs["Result"], mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    o.data.materials.append(m)
    return o


def ground_z(x, y, islands):
    best = -2.6
    for (cx, cy, radius, height, seed) in islands:
        lx, ly = x - cx, y - cy
        d = math.hypot(lx, ly) / radius
        n = noise.noise(Vector((lx * 0.07 + seed, ly * 0.07 - seed, seed)))
        shape = max(0.0, 1.0 - d ** 2.2) + 0.12 * n
        z = height * (shape ** 0.8 if shape > 0 else shape) - 1.2 - 5.0 * max(0.0, d - 1.0)
        z += 0.25 * noise.noise(Vector((lx * 0.3, ly * 0.3, seed * 2)))
        best = max(best, z)
    return best


def water(coll, size=400):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size)
    m = bpy.data.materials.new("water"); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*PAL["water"], 1)
    b.inputs["Roughness"].default_value = 0.08
    b.inputs["Transmission Weight"].default_value = 0.85
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Alpha"].default_value = 0.9
    o = mesh_obj("Water", bm, m, loc=(0, 0, -0.35), coll=coll, flat=False)
    # deep ocean floor
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size)
    mesh_obj("OceanFloor", bm, mat("deep", PAL["deep"], painted=False), loc=(0, 0, -3.0), coll=coll)
    return o


# ------------------------------------------------------------------ props
def pine(loc, s, coll):
    root = empty("Pine", loc, (0, 0, R.uniform(0, 6.3)), coll, s)
    parent(mesh_obj("trunk", bm_cyl(0.18, 1.2, 5), mat("wood", PAL["wood"]), coll=coll), root)
    z = 0.8
    for i, r in enumerate((1.3, 1.0, 0.7)):
        c = mesh_obj("pinecone", bm_cone(r, 0.05, 1.4, 6, z), mat("pine", PAL["pine"]), coll=coll)
        parent(c, root); z += 0.75
    return root


def broadleaf(loc, s, coll):
    root = empty("Tree", loc, (0, 0, R.uniform(0, 6.3)), coll, s)
    parent(mesh_obj("trunk", bm_cyl(0.16, 1.6, 5), mat("wood", PAL["wood"]), coll=coll), root)
    col = PAL["leaf"] if R.random() < 0.5 else PAL["leaf2"]
    parent(mesh_obj("crown", bm_ico(1.1, 1, 1, 1, 0.85, jitter=0.12), mat("leafm" + str(col), col), loc=(0, 0, 2.0), coll=coll), root)
    parent(mesh_obj("crown2", bm_ico(0.75, 1, jitter=0.12), mat("leafm" + str(col), col), loc=(0.5, 0.3, 2.6), coll=coll), root)
    return root


def palm(loc, s, coll):
    root = empty("Palm", loc, (0, 0, R.uniform(0, 6.3)), coll, s)
    z = 0.0; x = 0.0
    for i in range(5):
        seg = mesh_obj("palmseg", bm_cyl(0.13 - i * 0.012, 0.55, 5), mat("wood_l", PAL["wood_light"]), loc=(x, 0, z), coll=coll)
        parent(seg, root); z += 0.5; x += 0.08 * i
    for k in range(6):
        a = k / 6 * 6.283
        leaf = bm_cone(0.32, 0.02, 1.9, 4)
        lo = mesh_obj("frond", leaf, mat("palm", PAL["palm"]), loc=(x, 0, z + 0.1),
                      rot=(math.radians(110), 0, a), scale=(1, 0.35, 1), coll=coll)
        parent(lo, root)
    return root


def hut(loc, rot, roof_col, coll, size=1.0, stilts=False, big=False):
    s = size * (1.45 if big else 1.0)
    root = empty("Hut", loc, (0, 0, rot), coll)
    base_z = 0.0
    if stilts:
        for dx in (-1, 1):
            for dy in (-1, 1):
                parent(mesh_obj("stilt", bm_cyl(0.09, 1.1, 5, -0.6), mat("wood", PAL["wood"]), loc=(dx * 1.1 * s, dy * 0.9 * s, 0), coll=coll), root)
        base_z = 0.5
        parent(mesh_obj("deck", bm_cube(2.8 * s, 2.4 * s, 0.12), mat("wood_l", PAL["wood_light"]), loc=(0, 0, base_z - 0.12), coll=coll), root)
    parent(mesh_obj("walls", bm_cube(2.2 * s, 1.8 * s, 1.5 * s), mat("wood_l", PAL["wood_light"]), loc=(0, 0, base_z), coll=coll), root)
    roof = bm_cone(1.95 * s, 0.05, 1.3 * s, 4)
    parent(mesh_obj("roof", roof, mat("roof" + str(roof_col), roof_col), loc=(0, 0, base_z + 1.5 * s), rot=(0, 0, math.radians(45)),
                    scale=(1.15, 0.95, 1), coll=coll), root)
    parent(mesh_obj("door", bm_cube(0.5 * s, 0.05, 0.95 * s), mat("door", (0.25, 0.16, 0.09)), loc=(0, -0.91 * s, base_z), coll=coll), root)
    if big:  # rich house: shell trim on the roof edge
        for k in range(10):
            a = k / 10 * 6.283
            parent(mesh_obj("trim", bm_ico(0.09, 0), mat("shell", PAL["shell"], rough=0.3, emit=1.2, painted=False),
                            loc=(math.cos(a) * 1.75 * s, math.sin(a) * 1.45 * s, base_z + 1.55 * s), coll=coll), root)
    return root


def sack(loc, coll, s=1.0):
    return mesh_obj("Sack", bm_ico(0.3, 1, 1, 1, 1.2, jitter=0.08), mat("grain", PAL["grain"]), loc=loc, scale=(s, s, s), coll=coll)


def shell_obj(loc, coll, r=0.12):
    return mesh_obj("Shell", bm_cone(r, 0.0, r * 1.6, 5), mat("shell", PAL["shell"], rough=0.3, emit=1.2, painted=False),
                    loc=loc, rot=(R.uniform(0, 1), R.uniform(0, 1), R.uniform(0, 6)), coll=coll)


def boat(loc, rot, coll):
    root = empty("Boat", loc, (0, 0, rot), coll)
    hull = bm_cube(2.6, 0.9, 0.45, taper=1.0)
    for v in hull.verts:
        if v.co.z < 0.2:
            v.co.y *= 0.55
        if abs(v.co.x) > 1.0:
            v.co.y *= 0.4; v.co.z += 0.12
    parent(mesh_obj("hull", hull, mat("wood", PAL["wood"]), coll=coll), root)
    parent(mesh_obj("mast", bm_cyl(0.05, 1.8, 5), mat("wood_l", PAL["wood_light"]), loc=(0.3, 0, 0.3), coll=coll), root)
    return root


def bush_row(start, end, n, coll):
    for i in range(n):
        t = i / (n - 1)
        p = start.lerp(end, t)
        mesh_obj("Bush", bm_ico(0.38, 1, 1, 1, 0.8, jitter=0.15), mat("leaf2", PAL["leaf2"]), loc=p + Vector((0, 0, 0.25)), coll=coll)
        for k in range(3):
            mesh_obj("Fruit", bm_ico(0.09, 0), mat("fruit", PAL["fruit"]),
                     loc=p + Vector((R.uniform(-0.3, 0.3), R.uniform(-0.3, 0.3), R.uniform(0.35, 0.6))), coll=coll)


# ------------------------------------------------------------------ villagers
HAIRS = [(0.12, 0.08, 0.05), (0.25, 0.15, 0.08), (0.45, 0.30, 0.15), (0.08, 0.06, 0.05), (0.55, 0.50, 0.45)]


def limb(r1, r2, length, seg=7):
    """tapered limb hanging down from origin (along -Z)"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r2, radius2=r1, depth=length)
    for v in bm.verts:
        v.co.z -= length / 2
    return bm


def head_bm(female):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co
        # skull wider at the back, jaw narrowing to a chin, flat-ish face plane
        if z < 0:
            k = 1.0 + z * (0.32 if female else 0.22)
            x *= k; y *= k
        if y < -0.5:
            y = -0.5 - (y + 0.5) * 0.4
        v.co = Vector((x * 0.105, y * 0.12, z * 0.135))
    # nose: a small wedge on the face plane
    n = [bm.verts.new(p) for p in ((0, -0.085, 0.02), (-0.018, -0.058, -0.012), (0.018, -0.058, -0.012), (0, -0.06, 0.045))]
    bm.faces.new((n[0], n[1], n[2])); bm.faces.new((n[0], n[3], n[1])); bm.faces.new((n[0], n[2], n[3]))
    return bm


def villager(job, wealth, pose, loc, rot, coll, skin=None, prop=True, torch=False, female=None):
    """job: fisher|gardener|forester  wealth: 0 poor .. 3 tycoon  pose: neutral|rich|poor|walk|rally"""
    skin = skin or R.choice(SKINS)
    female = (R.random() < 0.4) if female is None else female
    hair = R.choice(HAIRS)
    c1, c2 = {"fisher": (PAL["cloth_fish"], PAL["cloth_fish2"]),
              "gardener": (PAL["cloth_garden"], PAL["cloth_garden2"]),
              "forester": (PAL["cloth_forest"], PAL["cloth_forest2"])}[job]
    if wealth == 0:  # poor: faded, dusty clothes
        c1 = tuple(0.62 * c + 0.38 * 0.55 for c in c1); c2 = tuple(0.62 * c + 0.38 * 0.45 for c in c2)
    m_skin = mat("skin" + str(skin), skin, painted=False, rough=0.7)
    m_c1, m_c2 = mat("c1" + str(c1), c1), mat("c2" + str(c2), c2)
    m_hair = mat("hair" + str(hair), hair, painted=False)
    m_boot = mat("boot", (0.20, 0.13, 0.08)); m_belt = mat("belt", (0.24, 0.15, 0.08))
    sc = 0.94 if female else 1.0
    root = empty("V_" + job, loc, (0, 0, rot), coll, sc)

    P = dict(lean=0, neck=0, stride=0, knee=(0, 0),
             arms=((4, 9, 0, -14), (2, 9, 0, -10)))  # per arm: (fwd/back X, out Y, twist Z, elbow X)
    if pose == "poor":
        P.update(lean=22, neck=22, knee=(12, 12), arms=((-16, 2, 0, -12), (-12, 2, 0, -8)))
    elif pose == "rich":
        P.update(lean=-7, neck=-10, arms=((8, 42, 0, 0), (8, 42, 0, 0)))  # hands on hips handled below
    elif pose == "walk":
        P.update(lean=5, stride=22, knee=(4, 26), arms=((22, 6, 0, -18), (-22, 6, 0, -24)))
    elif pose == "rally":
        P.update(lean=-4, neck=-14, stride=10, knee=(2, 12), arms=((-158, 12, 0, -12), (-20, 10, 0, -50)))
    if torch:
        P["arms"] = ((-148, 10, 0, -14), P["arms"][1])

    # legs
    for side, sw, kn in ((-1, P["stride"], P["knee"][0]), (1, -P["stride"], P["knee"][1])):
        hipj = parent(empty("hipj", (side * 0.095, 0, 0.88), (math.radians(-sw), 0, 0), coll), root)
        parent(mesh_obj("thigh", limb(0.085, 0.066, 0.44), m_c2, coll=coll), hipj)
        kneej = parent(empty("knee", (0, 0, -0.44), (math.radians(kn + (sw if sw > 0 else 0) * 0.6), 0, 0), coll), hipj)
        parent(mesh_obj("shin", limb(0.064, 0.05, 0.4), m_c2, coll=coll), kneej)
        bootm = m_skin if (wealth == 0 and job == "fisher") else m_boot  # poor fishers go barefoot
        b = bm_cube(0.1, 0.2, 0.09, taper=0.85)
        for v in b.verts:
            if v.co.y < 0 and v.co.z > 0.04:
                v.co.z -= 0.03
        ankle = parent(empty("ankle", (0, 0, -0.4), (math.radians(-(kn + (sw if sw > 0 else 0) * 0.6) + sw), 0, 0), coll), kneej)
        parent(mesh_obj("boot", b, bootm, loc=(0, -0.04, -0.08), coll=coll), ankle)
        if wealth > 0:
            parent(mesh_obj("cuff", limb(0.058, 0.058, 0.06), m_boot, loc=(0, 0, 0.0), coll=coll), ankle)

    # spine
    hips = parent(empty("hips", (0, 0, 0.88), (math.radians(P["lean"]), 0, 0), coll), root)
    belly = 1.0 + 0.08 * max(0, wealth - 1)
    shw = 0.17 if female else 0.2
    # tunic skirt (longer for women), chest, belt
    hem = 0.5 if female else 0.26
    sk = bm_cone(0.165 * belly + 0.03, 0.15 * belly, hem + 0.06, 8, -hem)
    for v in sk.verts:
        v.co.y *= 0.72
    parent(mesh_obj("skirt", sk, m_c1, coll=coll), hips)
    ch = bm_cone(0.145 * belly, shw + 0.02, 0.5, 8, 0.04)
    for v in ch.verts:
        v.co.y *= 0.66 if v.co.z > 0.3 else 0.72 * belly
        if v.co.z > 0.5:
            v.co.x *= 0.78; v.co.y *= 0.85  # sloped shoulders
    parent(mesh_obj("chest", ch, m_c1, coll=coll), hips)
    bl = bm_cyl(0.158 * belly, 0.06, 8, 0.02)
    for v in bl.verts:
        v.co.y *= 0.74 * belly
    parent(mesh_obj("belt", bl, m_belt, coll=coll), hips)
    if wealth >= 2:  # better-off: a sleeveless over-vest in a darker tone
        vs = bm_cone(0.16 * belly, shw + 0.008, 0.38, 8, 0.12)
        for v in vs.verts:
            v.co.y *= 0.69 * (belly if v.co.z < 0.3 else 1)
            if v.co.z > 0.45:
                v.co.x *= 0.8; v.co.y *= 0.86
        parent(mesh_obj("vest", vs, m_c2, coll=coll), hips)
    if wealth == 3:  # tycoon: short shoulder mantle
        mn = bm_cone(shw + 0.07, 0.07, 0.2, 9, 0.44)
        for v in mn.verts:
            v.co.y *= 0.8
        parent(mesh_obj("mantle", mn, mat("mantle", (0.55, 0.18, 0.12)), coll=coll), hips)

    neck = parent(empty("neck", (0, 0, 0.56), (math.radians(P["neck"]), 0, 0), coll), hips)
    parent(mesh_obj("neckm", limb(0.045, 0.05, 0.09), m_skin, loc=(0, 0, 0.08), coll=coll), neck)
    head = parent(empty("head", (0, 0, 0.2), (0, 0, 0), coll), neck)
    parent(mesh_obj("headm", head_bm(female), m_skin, coll=coll), head)
    # hair
    hb = bm_ico(1.0, 1)
    for v in hb.verts:
        x, y, z = v.co
        if z < -0.1 and y > -0.2:
            z = max(z, -0.1 - (0.9 if female else 0.6) * (y + 0.2))
        elif z < 0.1:
            z = max(z, 0.1)
        if y < -0.55:
            y = -0.55
        if y < -0.25:  # hairline sits above the brow, never over the eyes
            z = max(z, 0.42 + 0.25 * abs(x))
        v.co = Vector((x * 0.112, y * 0.126 + 0.008, z * 0.142 + 0.012))
    parent(mesh_obj("hair", hb, m_hair, coll=coll), head)
    if female:
        parent(mesh_obj("bun", bm_ico(0.055, 1), m_hair, loc=(0, 0.11, 0.04), coll=coll), head)
    elif R.random() < 0.45:
        bd = bm_ico(1.0, 1)
        for v in bd.verts:
            v.co = Vector((v.co.x * 0.085, v.co.y * 0.05 - 0.07, v.co.z * 0.07 - 0.075))
        parent(mesh_obj("beard", bd, m_hair, coll=coll), head)
    # headwear by village (silhouette)
    if job == "fisher":
        hat = bm_cone(0.33, 0.02, 0.17, 10, 0.06)
        parent(mesh_obj("hat", hat, mat("hat", PAL["hat"]), coll=coll), head)
    elif job == "gardener":
        sc_ = bm_ico(1.0, 1)
        for v in sc_.verts:
            if v.co.z < -0.05:
                v.co.z = -0.05
            v.co = Vector((v.co.x * 0.118, v.co.y * 0.13 + 0.012, v.co.z * 0.1 + 0.06))
        parent(mesh_obj("scarf", sc_, m_c2, coll=coll), head)
        for tx in (-0.025, 0.025):
            parent(mesh_obj("tail", bm_cube(0.035, 0.012, 0.13, taper=0.6), m_c2, loc=(tx, 0.118, 0.04), rot=(math.radians(170), math.radians(tx * 300), 0), coll=coll), head)
    else:  # forester: soft cap + hood collar
        cap = bm_ico(1.0, 1)
        for v in cap.verts:
            if v.co.z < 0:
                v.co.z = 0
            v.co = Vector((v.co.x * 0.12, v.co.y * 0.13 + 0.01, v.co.z * 0.11 + 0.055))
        parent(mesh_obj("cap", cap, m_c2, coll=coll), head)
        parent(mesh_obj("cowl", bm_cone(shw * 0.95, 0.07, 0.12, 8, 0.47), m_c2, coll=coll), hips)

    # arms
    hands = []
    for i, side in enumerate((-1, 1)):
        ax, ay, az, el = P["arms"][i]
        sh = parent(empty("shoulder", (side * (shw * 0.82 + 0.035), 0, 0.5),
                          (math.radians(ax), math.radians(-ay * side), math.radians(az * side)), coll), hips)
        parent(mesh_obj("upper", limb(0.066, 0.05, 0.3), m_c1, coll=coll), sh)
        elb = parent(empty("elbow", (0, 0, -0.3), (math.radians(el), 0, 0), coll), sh)
        fm = m_c1 if wealth >= 1 else m_skin  # poor: rolled-up sleeves
        parent(mesh_obj("fore", limb(0.045, 0.036, 0.26), fm, coll=coll), elb)
        hb2 = bm_ico(1.0, 1)
        for v in hb2.verts:
            v.co = Vector((v.co.x * 0.04, v.co.y * 0.055, v.co.z * 0.072))
        hand = parent(mesh_obj("hand", hb2, m_skin, loc=(0, 0, -0.3), coll=coll), elb)
        hands.append((sh, elb, hand))
    if pose == "rich":  # fists on hips
        for (sh, elb, hand), side in zip(hands, (-1, 1)):
            elb.rotation_euler = (math.radians(-25), math.radians(105 * side), 0)

    # torch
    if torch:
        sh, elb, hand = hands[0]
        parent(mesh_obj("torchstick", limb(0.025, 0.02, 0.62), mat("wood", PAL["wood"]), loc=(0, 0, -0.24), coll=coll), elb)
        parent(mesh_obj("flame", bm_ico(0.12, 1, 1, 1, 1.7, jitter=0.1), mat("flame", (1.0, 0.22, 0.02), emit=1.4, painted=False),
                        loc=(0, 0, -0.9), coll=coll), elb)
        li = bpy.data.lights.new("torchlight", "POINT"); li.energy = 120; li.color = (1.0, 0.45, 0.15); li.shadow_soft_size = 0.3
        parent(link(bpy.data.objects.new("torchlight", li), coll), elb).location = (0, 0, -1.12)

    # job props
    if prop and not torch:
        if job == "forester":
            ax_ = parent(empty("axe", (-0.12, 0.16, 0.52), (math.radians(-25), math.radians(-40), 0), coll), hips)
            parent(mesh_obj("handle", limb(0.022, 0.02, 0.75), mat("wood_l", PAL["wood_light"]), loc=(0, 0, 0.35), coll=coll), ax_)
            blade = bm_cube(0.16, 0.025, 0.13, taper=1.6)
            parent(mesh_obj("blade", blade, mat("metal", PAL["metal"], rough=0.4, metallic=0.6, painted=False),
                            loc=(0.07, 0, 0.26), rot=(0, math.radians(90), 0), coll=coll), ax_)
            if wealth == 1:
                s = sack((0, 0.2, 0.38), coll, 0.45); parent(s, hips); s.location = (0.02, 0.2, 0.34)
        elif job == "gardener":
            bk = bm_cone(0.15, 0.19, 0.34, 9)
            parent(mesh_obj("basket", bk, mat("basket", (0.62, 0.43, 0.20)), loc=(0, 0.2, 0.12), coll=coll), hips)
            for k in range(4):
                parent(mesh_obj("fruit", bm_ico(0.055, 0), mat("fruit", PAL["fruit"]),
                                loc=(R.uniform(-0.07, 0.07), 0.2 + R.uniform(-0.05, 0.05), 0.48), coll=coll), hips)
            for sx in (-1, 1):
                parent(mesh_obj("strap", bm_cube(0.03, 0.2, 0.42), m_belt, loc=(sx * 0.09, 0.03, 0.12), rot=(math.radians(-8), 0, 0), coll=coll), hips)
        elif job == "fisher":
            sh, elb, hand = hands[1]
            if pose in ("neutral", "walk", "poor"):
                parent(mesh_obj("fish", bm_ico(0.07, 1, 0.35, 1.0, 2.6), mat("fishm", (0.28, 0.42, 0.52), rough=0.4), loc=(0, 0, -0.5), coll=coll), elb)
                parent(mesh_obj("tail", bm_cone(0.07, 0.0, 0.08, 4), mat("fishm", (0.28, 0.42, 0.52), rough=0.4), loc=(0, 0, -0.7),
                                rot=(math.radians(180), 0, 0), scale=(0.3, 1, 1), coll=coll), elb)
            if wealth >= 1:  # net bundle on the back
                parent(mesh_obj("net", bm_ico(0.1, 1, 1, 0.55, 1.2, jitter=0.15), mat("net", (0.72, 0.66, 0.50)), loc=(0, 0.16, 0.3), coll=coll), hips)

    # shell necklace: count = wealth at a glance
    count = [0, 3, 7, 13][wealth]
    m_sh = mat("shell", PAL["shell"], rough=0.3, emit=1.2, painted=False)
    for L in range(2 if wealth == 3 else 1):
        n = count if L == 0 else 9
        for k in range(n):
            a = math.pi * (0.2 + 0.6 * k / max(1, n - 1))
            r = shw * 0.72 + 0.045 * L
            parent(mesh_obj("bead", bm_cone(0.03, 0.0, 0.045, 5), m_sh,
                            loc=(math.cos(a) * r, -math.sin(a) * r * 0.62 - 0.02, 0.5 - 0.05 * L - 0.09 * math.sin(a)),
                            rot=(math.radians(90), 0, 0), coll=coll), hips)
    if wealth == 3:
        parent(mesh_obj("pouch", bm_ico(0.07, 1, 1, 0.75, 1.15), mat("pouch", (0.40, 0.25, 0.12)), loc=(0.16, -0.08, -0.04), coll=coll), hips)
        parent(mesh_obj("pouchshell", bm_cone(0.03, 0.0, 0.045, 5), m_sh, loc=(0.16, -0.135, -0.02), rot=(math.radians(90), 0, 0), coll=coll), hips)
    return root



# ------------------------------------------------------------------ scene setup
def setup_render(engine, samples, res, night=False):
    s = bpy.context.scene
    s.render.engine = engine
    w, h = map(int, res.split("x"))
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.film_transparent = False
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Punchy"
    if engine == "CYCLES":
        s.cycles.samples = samples
        s.cycles.use_denoising = True
        s.cycles.max_bounces = 4
        s.cycles.transmission_bounces = 4
        s.cycles.device = "CPU"
    else:
        s.eevee.taa_render_samples = max(32, samples)
        s.eevee.use_raytracing = True
        s.eevee.use_shadows = True
    world = bpy.data.worlds.new("World"); s.world = world; world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    if night:
        bg.inputs["Color"].default_value = (0.015, 0.03, 0.09, 1); bg.inputs["Strength"].default_value = 0.8
    else:
        sky = world.node_tree.nodes.new("ShaderNodeTexSky")
        try:
            sky.sky_type = "PREETHAM"
        except Exception:
            pass
        world.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.45


def sun(rot, energy, color, coll):
    l = bpy.data.lights.new("Sun", "SUN"); l.energy = energy; l.color = color; l.angle = math.radians(4)
    o = link(bpy.data.objects.new("Sun", l), coll); o.rotation_euler = rot
    return o


def camera(loc, look_at, lens, coll, dof_dist=None, fstop=2.0):
    c = bpy.data.cameras.new("Cam"); c.lens = lens
    o = link(bpy.data.objects.new("Cam", c), coll); o.location = loc
    d = Vector(look_at) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if dof_dist:
        c.dof.use_dof = True; c.dof.focus_distance = dof_dist; c.dof.aperture_fstop = fstop
    bpy.context.scene.camera = o
    return o


ISL = [(0, 0, 26, 7.0, 1.3), (44, -6, 22, 5.5, 4.1), (20, 34, 20, 6.0, 7.7)]  # forest, fishing, garden


def build_world(coll, night=False, clear=()):
    for i, (cx, cy, r, h, sd) in enumerate(ISL):
        island(f"Island{i}", cx, cy, r, h, sd, coll)
    water(coll)
    # bridge forest -> fishing island
    for k in range(14):
        x = 19 + k * 1.3
        mesh_obj("plank", bm_cube(1.2, 2.2, 0.12), mat("wood_l", PAL["wood_light"]), loc=(x, -3 + k * -0.1, 0.25), coll=coll)
        if k % 3 == 0:
            for side in (-1, 1):
                mesh_obj("post", bm_cyl(0.08, 2.4, 5, -1.6), mat("wood", PAL["wood"]), loc=(x, -3 + k * -0.1 + side * 1.1, 0.25), coll=coll)
    # forest island: pines + broadleaf, village clearing near the east shore
    for k in range(70):
        a = R.uniform(0, 6.283); d = R.uniform(4, 21)
        x, y = math.cos(a) * d, math.sin(a) * d
        if x > 4 and abs(y + 2) < 9:
            continue  # clearing
        if any(x0 <= x <= x1 and y0 <= y <= y1 for (x0, y0, x1, y1) in clear):
            continue
        z = ground_z(x, y, ISL)
        if z < 0.4:
            continue
        (pine if R.random() < 0.6 else broadleaf)((x, y, z - 0.1), R.uniform(0.8, 1.3), coll)
    forest_huts = [(8, -6, 0.4, False), (11, 2, 2.6, True), (6, 4, -0.5, False), (13, -9, 1.2, False), (4, -10, 0.2, False)]
    for (x, y, r, big) in forest_huts:
        hut((x, y, ground_z(x, y, ISL) - 0.05), r, PAL["roof_forest"], coll, 1.0, big=big)
    for k in range(9):
        x, y = 13.5 + R.uniform(-1.5, 1.5), 4.5 + R.uniform(-1.2, 1.2)
        sack((x, y, ground_z(x, y, ISL) + 0.2), coll, R.uniform(0.8, 1.1))  # the rich house's grain store
    # fishing island: palms, stilt huts, boats
    for k in range(26):
        a = R.uniform(0, 6.283); d = R.uniform(4, 17)
        x, y = 44 + math.cos(a) * d, -6 + math.sin(a) * d
        z = ground_z(x, y, ISL)
        if z < 0.3 or (x < 40 and abs(y + 4) < 6):
            continue
        palm((x, y, z - 0.1), R.uniform(0.9, 1.3), coll)
    for (x, y, r) in [(33, -12, 0.3), (36, 2, -0.4), (31, -6, 0.1), (40, -16, 0.8)]:
        hut((x, y, max(ground_z(x, y, ISL), -0.4)), r, PAL["roof_fish"], coll, 0.9, stilts=True)
    for (x, y, r) in [(28, -14, 0.4), (30, 6, 1.9), (25, -18, 2.5)]:
        boat((x, y, -0.3), r, coll)
    # garden island (background): fields + huts
    for row in range(5):
        bush_row(Vector((12 + row * 2.2, 26, 0)) + Vector((0, 0, ground_z(12 + row * 2.2, 26, ISL))),
                 Vector((12 + row * 2.2, 33, 0)) + Vector((0, 0, ground_z(12 + row * 2.2, 33, ISL))), 5, coll)
    for (x, y, r) in [(24, 28, 0.2), (27, 36, -0.6), (19, 40, 0.9)]:
        hut((x, y, ground_z(x, y, ISL) - 0.05), r, PAL["roof_garden"], coll, 0.95)
    # reef shells (south of forest island)
    for k in range(40):
        x, y = R.uniform(2, 18), R.uniform(-30, -24)
        shell_obj((x, y, ground_z(x, y, ISL) + 0.05), coll, R.uniform(0.15, 0.3))
    for k in range(10):
        x, y = R.uniform(2, 18), R.uniform(-30, -24)
        mesh_obj("coral", bm_ico(0.6, 1, 1, 1, 0.6, jitter=0.25), mat("coral", (0.95, 0.45, 0.45)), loc=(x, y, ground_z(x, y, ISL) + 0.2), coll=coll)


def crowd(coll, n, center, spread, jobs, poses, wealth_choices, torches=False):
    out = []
    for i in range(n):
        x = center[0] + R.uniform(-spread, spread); y = center[1] + R.uniform(-spread, spread)
        z = ground_z(x, y, ISL)
        out.append(villager(R.choice(jobs), R.choice(wealth_choices), R.choice(poses), (x, y, z), R.uniform(0, 6.283), coll,
                            torch=torches))
    return out


# ------------------------------------------------------------------ shots
def shot_day(args, coll):
    setup_render(args.engine, args.samples, args.res)
    build_world(coll)
    sun((math.radians(52), 0, math.radians(-35)), 3.2, (1.0, 0.92, 0.78), coll)
    # villagers: market on the forest shore + traffic on the bridge
    crowd(coll, 16, (10, -2), 4.5, ["forester"], ["neutral", "walk", "rich"], [1, 2, 2, 3])
    crowd(coll, 6, (16, -3), 2.5, ["fisher", "gardener"], ["walk", "poor"], [0, 1])
    for k in range(6):
        x = 20 + k * 2.6; y = -3.2 - k * 0.25
        villager(R.choice(["fisher", "forester", "gardener"]), R.choice([0, 1, 2]), "walk", (x, y, 0.32), math.radians(90 if k % 2 else -90), coll)
    crowd(coll, 10, (34, -6), 4, ["fisher"], ["walk", "neutral", "poor"], [0, 0, 1])
    # divers near the reef
    for k in range(3):
        villager("fisher", 0, "poor", (6 + k * 3, -23.5, ground_z(6 + k * 3, -23.5, ISL)), math.radians(180), coll)
    camera((-14, -62, 36), (20, 2, 0), 42, coll, dof_dist=62, fstop=1.6)


def shot_lineup(args, coll):
    setup_render(args.engine, args.samples, args.res)
    build_world(coll, clear=[(2, -30, 22, -10.5)])
    sun((math.radians(48), 0, math.radians(-25)), 3.0, (1.0, 0.93, 0.80), coll)
    # six villagers on the forest shore: poor and rich of each village
    spots = [("fisher", 0, "poor", False), ("fisher", 2, "neutral", True), ("gardener", 0, "poor", True), ("gardener", 2, "neutral", False),
             ("forester", 1, "walk", False), ("forester", 3, "rich", False)]
    xs = [8.6 + i * 1.0 for i in range(6)]
    for i, ((job, w, p, fem), x) in enumerate(zip(spots, xs)):
        y = -12.0
        villager(job, w, p, (x, y, ground_z(x, y, ISL)), math.radians(-18 if i < 3 else 18), coll, skin=SKINS[i % len(SKINS)], female=fem)
    camera((11.1, -19.4, ground_z(11, -12, ISL) + 1.45), (11.1, -12, ground_z(11, -12, ISL) + 0.9), 40, coll, dof_dist=7.4, fstop=4.0)
    rim = sun((math.radians(70), 0, math.radians(160)), 2.2, (0.75, 0.85, 1.0), coll)


def shot_night(args, coll):
    setup_render(args.engine, args.samples, args.res, night=True)
    build_world(coll, night=True)
    moon = sun((math.radians(60), 0, math.radians(120)), 1.0, (0.35, 0.5, 1.0), coll)
    # the rich forester's house (big hut at (11,2)) lit from inside, crowd of fishers with torches coming up from the bridge
    li = bpy.data.lights.new("window", "POINT"); li.energy = 300; li.color = (1.0, 0.75, 0.4)
    link(bpy.data.objects.new("window", li), coll).location = (11, 2, ground_z(11, 2, ISL) + 1.2)
    villager("forester", 3, "rich", (11.2, -0.4, ground_z(11.2, -0.4, ISL)), math.radians(180), coll)
    for i in range(22):
        x = 15 + R.uniform(-3.5, 4) + i * 0.15; y = -4 + R.uniform(-3, 3)
        lead = i == 0
        villager("fisher" if i % 4 else "gardener", 0, "rally" if lead or R.random() < 0.3 else "walk",
                 (x, y, ground_z(x, y, ISL)), math.radians(R.uniform(60, 120)), coll, torch=(i % 2 == 0 or lead))
    camera((32, -26, 16), (12, -1, 1), 50, coll, dof_dist=27, fstop=2.4)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--shot", default="day", choices=["day", "lineup", "night"])
    ap.add_argument("--out", default="renders")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", default="1600x900")
    ap.add_argument("--engine", default="CYCLES")
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coll = bpy.context.scene.collection
    {"day": shot_day, "lineup": shot_lineup, "night": shot_night}[a.shot](a, coll)
    os.makedirs(a.out, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(os.path.join(a.out, f"style_{a.shot}.blend")))
    if not a.no_render:
        bpy.context.scene.render.filepath = os.path.abspath(os.path.join(a.out, f"style_{a.shot}.png"))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
