"""Sandbox 06 world: three islands (forest / garden / fisher), detailed low-poly villages, sea, reef, sky and looks.

Everything is code-built (no external assets) and deterministic (fixed seeds), so every shot file shows the same world.
Coordinates in metres, +z up.  Sea level z = 0.
"""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix, Euler, noise

R = random.Random(6)

# ------------------------------------------------------------------ islands
# name: (centre, radius, peak height)
ISL = {
    "forest": (Vector((0.0, 0.0)), 54.0, 3.4),
    "garden": (Vector((-20.0, 84.0)), 38.0, 2.8),
    "fisher": (Vector((78.0, 30.0)), 40.0, 2.2),
}
# village centres (flattened ground)
VIL = {
    "forest": Vector((8.0, 6.0)),
    "garden": Vector((-16.0, 80.0)),
    "fisher": Vector((62.0, 18.0)),
    "market": Vector((40.0, 17.0)),
}
FLAT = [(VIL["forest"], 20.0), (VIL["garden"], 16.0), (VIL["fisher"], 15.0), (VIL["market"], 9.0),
        (Vector((-22.0, -16.0)), 16.0)]   # grain fields
FIELD = (Vector((-22.0, -16.0)), 26.0, 15.0, math.radians(-12))   # centre, length, width, angle
ORCHARD = (Vector((-28.0, 98.0)), 22.0, 12.0, math.radians(8))
REEF = Vector((112.0, -6.0))


def _coast(name, p):
    c, r, h = ISL[name]
    d = p - c
    ang = math.atan2(d.y, d.x)
    wob = 1.0 + 0.10 * math.sin(3 * ang + len(name)) + 0.06 * math.sin(7 * ang + 1.3) + 0.04 * noise.noise(Vector((p.x * 0.05, p.y * 0.05, 3.0)))
    return d.length / (r * wob)


def height(x, y):
    p = Vector((x, y))
    best = -9.0
    for name, (c, r, h) in ISL.items():
        s = 1.0 - _coast(name, p)            # >0 on land
        if s > 0:
            z = h * (s ** 0.55) * (0.75 + 0.25 * (1 + noise.noise(Vector((x * 0.03, y * 0.03, 1.0)))) * 0.5)
            z += 0.45 * noise.noise(Vector((x * 0.09, y * 0.09, 7.0))) * min(1.0, s * 4)
            z = max(z, 0.08 + s * 0.6)
        else:
            z = max(-7.0, s * 14.0)          # sandy shelf falling to the deep
        best = max(best, z)
    # sandbars linking the islands (walkable at low tide: just under the surface)
    for a, b in (("forest", "garden"), ("forest", "fisher")):
        ca, cb = ISL[a][0], ISL[b][0]
        ab = cb - ca; t = max(0.0, min(1.0, (p - ca).dot(ab) / ab.length_squared))
        dd = (p - (ca + ab * t)).length
        if dd < 6.0:
            best = max(best, -0.35 - dd * 0.12 + 0.1 * noise.noise(Vector((x * 0.2, y * 0.2, 2.0))))
    # flatten villages / fields
    for c, rad in FLAT:
        d = (p - c).length
        if d < rad and best > 0:
            w = 1.0 - (d / rad) ** 2
            zc = _flat_height(c)
            best = best * (1 - w * 0.85) + zc * w * 0.85
    # reef bump
    d = (p - REEF).length
    if d < 14:
        best = max(best, -1.6 - d * 0.08 + 0.3 * noise.noise(Vector((x * 0.4, y * 0.4, 5.0))))
    return best


_FH = {}


def _flat_height(c):
    k = (round(c.x, 2), round(c.y, 2))
    if k not in _FH:
        x, y = c
        z = -9
        for name, (cc, r, h) in ISL.items():
            s = 1.0 - _coast(name, Vector((x, y)))
            if s > 0:
                z = max(z, h * (s ** 0.55) * 0.85)
        _FH[k] = max(0.5, z)
    return _FH[k]


def ground_z(x, y):
    return height(x, y)


# ------------------------------------------------------------------ materials
_M = {}


def mat(name, color, rough=0.85, emit=0.0, var=0.0, metallic=0.0, alpha=1.0):
    """flat painted material; var>0 adds large-scale tone variation (thatch, grass, wood)"""
    if name in _M:
        return _M[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if var:
        tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 0.6; nz.inputs["Detail"].default_value = 1.0
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
        dark = tuple(c * (1 - var) for c in color); light = tuple(min(1, c * (1 + var * 0.6)) for c in color)
        mix.inputs[6].default_value = (*dark, 1); mix.inputs[7].default_value = (*light, 1)
        nt.links.new(nz.outputs["Fac"], mix.inputs[0])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*color, 1)
    _M[name] = m
    return m


def vcol_mat(name="terrain"):
    if name in _M:
        return _M[name]
    m = bpy.data.materials.new(name)
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_name = "Col"
    nt.links.new(a.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.92
    _M[name] = m
    return m


def P():   # palette
    return dict(
        thatch=mat("thatch", (0.80, 0.60, 0.30), var=0.32), thatch_d=mat("thatch_dark", (0.66, 0.50, 0.26), var=0.2),
        wood=mat("wood", (0.56, 0.38, 0.21), var=0.15), wood_d=mat("wood_dark", (0.36, 0.23, 0.13), var=0.1),
        log=mat("log", (0.66, 0.46, 0.27), var=0.18), plank=mat("plank", (0.72, 0.55, 0.35), var=0.18),
        stone=mat("stone", (0.52, 0.51, 0.48), var=0.25), mud=mat("mud_wall", (0.70, 0.54, 0.37), var=0.15),
        dark=mat("doorway", (0.05, 0.035, 0.025), rough=1.0),
        pine=mat("pine", (0.13, 0.33, 0.24), var=0.2), leaf=mat("leaf", (0.27, 0.48, 0.20), var=0.25),
        leaf2=mat("leaf_light", (0.42, 0.58, 0.22), var=0.2), palm=mat("palm_leaf", (0.33, 0.56, 0.22), var=0.2),
        bark=mat("bark", (0.36, 0.24, 0.15), var=0.15), palm_bark=mat("palm_bark", (0.52, 0.40, 0.27), var=0.15),
        wheat=mat("wheat", (0.86, 0.68, 0.30), var=0.15), stalk=mat("stalk", (0.62, 0.58, 0.28)),
        grass=mat("grass_tuft", (0.30, 0.50, 0.18), var=0.3), rock=mat("rock", (0.48, 0.47, 0.44), var=0.3),
        fruit_r=mat("fruit_red", (0.82, 0.20, 0.10), rough=0.5), fruit_o=mat("fruit_orange", (0.95, 0.55, 0.12), rough=0.5),
        fruit_y=mat("fruit_yellow", (0.95, 0.80, 0.25), rough=0.5), veg=mat("veg", (0.25, 0.55, 0.18)),
        fish=mat("fish", (0.55, 0.62, 0.66), rough=0.35, metallic=0.3), sack=mat("sack", (0.80, 0.66, 0.42), var=0.1),
        clay=mat("clay", (0.66, 0.38, 0.22), var=0.1), shell=mat("shell", (0.96, 0.92, 0.84), rough=0.35),
        blue=mat("cloth_blue", (0.12, 0.35, 0.62), var=0.1), red=mat("cloth_red", (0.55, 0.10, 0.08), var=0.1),
        green=mat("cloth_green", (0.17, 0.40, 0.16), var=0.1), rope=mat("rope", (0.62, 0.50, 0.33)),
        flame=mat("flame", (1.0, 0.42, 0.10), emit=7.0), ember=mat("ember", (1.0, 0.25, 0.05), emit=6.0),
        coral1=mat("coral_pink", (0.90, 0.42, 0.45), rough=0.6), coral2=mat("coral_orange", (0.95, 0.55, 0.25), rough=0.6),
        coral3=mat("coral_purple", (0.55, 0.35, 0.70), rough=0.6), cloud=mat("cloud", (1.0, 1.0, 1.0), rough=1.0),
        flower_w=mat("flower_white", (0.95, 0.95, 0.88)), flower_y=mat("flower_yellow", (0.98, 0.82, 0.20)),
        flower_p=mat("flower_purple", (0.62, 0.40, 0.80)),
    )


# ------------------------------------------------------------------ mesh builder
class MB:
    """one mesh with several materials"""

    def __init__(self):
        self.bm = bmesh.new(); self.mats = []

    def _mi(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def _tag(self, verts, m):
        i = self._mi(m)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = i

    def box(self, c, s, m, rot=None, taper=1.0, top_shift=(0, 0)):
        r = bmesh.ops.create_cube(self.bm, size=1.0)
        vs = r["verts"]
        for v in vs:
            if v.co.z > 0:
                v.co.x = v.co.x * taper + top_shift[0] / s[0]; v.co.y = v.co.y * taper + top_shift[1] / s[1]
            v.co = Vector((v.co.x * s[0], v.co.y * s[1], v.co.z * s[2]))
            if rot is not None:
                v.co = rot @ v.co
            v.co += Vector(c)
        self._tag(vs, m); return vs

    def cyl(self, p0, p1, r0, r1, m, seg=7, cap=True):
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0; L = d.length
        r = bmesh.ops.create_cone(self.bm, cap_ends=cap, cap_tris=False, segments=seg, radius1=r0, radius2=r1, depth=L)
        q = Vector((0, 0, 1)).rotation_difference(d.normalized())
        for v in r["verts"]:
            v.co = q @ v.co + (p0 + p1) / 2
        self._tag(r["verts"], m); return r["verts"]

    def ico(self, c, rad, m, sub=1, sc=(1, 1, 1), jit=0.0, rng=R):
        r = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=rad)
        for v in r["verts"]:
            v.co = Vector((v.co.x * sc[0], v.co.y * sc[1], v.co.z * sc[2]))
            if jit:
                v.co += Vector((rng.uniform(-jit, jit), rng.uniform(-jit, jit), rng.uniform(-jit, jit))) * rad
            v.co += Vector(c)
        self._tag(r["verts"], m); return r["verts"]

    def tri_strip(self, pts_l, pts_r, m):
        vl = [self.bm.verts.new(p) for p in pts_l]; vr = [self.bm.verts.new(p) for p in pts_r]
        for i in range(len(vl) - 1):
            f = self.bm.faces.new((vl[i], vl[i + 1], vr[i + 1], vr[i]))
            f.material_index = self._mi(m)
        return vl + vr

    def poly(self, pts, m):
        vs = [self.bm.verts.new(p) for p in pts]
        f = self.bm.faces.new(vs); f.material_index = self._mi(m)
        return vs

    def mesh(self, name):
        me = bpy.data.meshes.new(name)
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts[:], dist=0.0005)
        self.bm.to_mesh(me); self.bm.free()
        for m in self.mats:
            me.materials.append(m)
        for p in me.polygons:
            p.use_smooth = False
        return me


def place(me, loc, rot_z=0.0, coll=None, scale=1.0, name=None, tilt=(0, 0)):
    o = bpy.data.objects.new(name or me.name, me)
    o.location = loc; o.rotation_euler = (tilt[0], tilt[1], rot_z)
    o.scale = (scale, scale, scale) if not isinstance(scale, tuple) else scale
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def Rz(a):
    return Matrix.Rotation(a, 3, "Z")


# ------------------------------------------------------------------ terrain + sea
def terrain(coll, x0=-90, x1=175, y0=-80, y1=140, step=1.3):
    nx, ny = int((x1 - x0) / step), int((y1 - y0) / step)
    bm = bmesh.new()
    rng = random.Random(3)
    grid = []
    for j in range(ny + 1):
        row = []
        for i in range(nx + 1):
            x = x0 + i * step + (rng.uniform(-0.3, 0.3) * step if 0 < i < nx else 0)
            y = y0 + j * step + (rng.uniform(-0.3, 0.3) * step if 0 < j < ny else 0)
            row.append(bm.verts.new((x, y, height(x, y))))
        grid.append(row)
    for j in range(ny):
        for i in range(nx):
            a, b, c, d = grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]
            if rng.random() < 0.5:
                bm.faces.new((a, b, c)); bm.faces.new((a, c, d))
            else:
                bm.faces.new((a, b, d)); bm.faces.new((b, c, d))
    bm.normal_update()
    col = bm.loops.layers.color.new("Col")
    paths = village_paths()
    for f in bm.faces:
        c = f.calc_center_median(); z = c.z
        nrm = f.normal
        n1 = noise.noise(Vector((c.x * 0.08, c.y * 0.08, 0.5)))
        n2 = noise.noise(Vector((c.x * 0.35, c.y * 0.35, 9.5)))
        if z < -2.5:
            k = min(1.0, (-z - 2.5) / 4.0)
            rgb = Vector((0.55, 0.62, 0.50)).lerp(Vector((0.10, 0.22, 0.28)), k)
        elif z < -0.05:
            rgb = Vector((0.83, 0.76, 0.58)).lerp(Vector((0.55, 0.62, 0.50)), min(1, (-z) / 2.5))
        elif z < 0.55 + 0.25 * n1:
            rgb = Vector((0.90, 0.82, 0.62)) * (0.96 + 0.06 * n2)      # beach sand
        else:
            g = Vector((0.36, 0.55, 0.21)).lerp(Vector((0.27, 0.45, 0.17)), 0.5 + 0.5 * n1)
            g = g.lerp(Vector((0.50, 0.60, 0.26)), max(0, n2) * 0.5)
            if nrm.z < 0.82:
                g = g.lerp(Vector((0.47, 0.44, 0.38)), min(1, (0.82 - nrm.z) * 4))   # rocky slope
            p2 = Vector((c.x, c.y))
            dp = min((_seg_dist(p2, a, b) for a, b in paths), default=9)
            if dp < 1.1:
                g = g.lerp(Vector((0.62, 0.50, 0.34)), 1.0 if dp < 0.7 else (1.1 - dp) / 0.4)   # dirt path
            for vc, rad in ((VIL["forest"], 9.0), (VIL["garden"], 6.5), (VIL["fisher"], 6.0), (VIL["market"], 7.0)):
                dv = (p2 - vc).length
                if dv < rad:
                    g = g.lerp(Vector((0.60, 0.49, 0.33)), min(1.0, (rad - dv) / 2.0) * 0.9)   # trodden plaza
            if _in_rect(p2, FIELD, pad=0.6):
                g = Vector((0.52, 0.40, 0.24)) * (0.95 + 0.08 * n2)     # tilled field soil
            rgb = g
        for l in f.loops:
            l[col] = (*rgb, 1.0)
    me = bpy.data.meshes.new("terrain"); bm.to_mesh(me); bm.free()
    me.materials.append(vcol_mat())
    o = place(me, (0, 0, 0), coll=coll, name="terrain")
    return o


def _seg_dist(p, a, b):
    ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / max(1e-9, ab.length_squared)))
    return (p - (a + ab * t)).length


def _in_rect(p, rect, pad=0.0):
    c, L, W, ang = rect
    d = Rz(-ang) @ Vector((p.x - c.x, p.y - c.y, 0))
    return abs(d.x) < L / 2 + pad and abs(d.y) < W / 2 + pad


def village_paths():
    F, G, S, M = VIL["forest"], VIL["garden"], VIL["fisher"], VIL["market"]
    V = lambda x, y: Vector((x, y))
    return [(F, V(-6, -10)), (F, V(26, 12)), (V(26, 12), M), (F, V(0, 30)), (V(0, 30), V(-10, 52)),
            (G, V(-12, 60)), (G, V(-24, 94)), (S, V(48, 12)), (S, V(70, 34)), (M, V(47, 15))]


def sea(coll):
    m = bpy.data.materials.new("sea"); nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.03, 0.20, 0.28, 1)
    b.inputs["Roughness"].default_value = 0.06
    b.inputs["Alpha"].default_value = 0.78
    b.inputs["IOR"].default_value = 1.33
    # ripples
    tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise"); bp = nt.nodes.new("ShaderNodeBump")
    nz.inputs["Scale"].default_value = 0.35; nz.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    bp.inputs["Strength"].default_value = 0.12
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = False
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=1400)
    me = bpy.data.meshes.new("sea"); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = place(me, (40, 30, 0.0), coll=coll, name="sea")
    return o


# ------------------------------------------------------------------ vegetation
def pine_mesh(v):
    rng = random.Random(100 + v); pal = P(); mb = MB()
    h = rng.uniform(5.5, 8.5)
    mb.cyl((0, 0, -0.3), (0, 0, h * 0.45), 0.22, 0.14, pal["bark"], seg=6)
    tiers = 4 + v % 2
    for t in range(tiers):
        z0 = h * (0.22 + 0.62 * t / tiers); rr = (1.0 - t / tiers) * rng.uniform(1.7, 2.1) + 0.35
        vs = mb.cyl((0, 0, z0), (0, 0, z0 + h * 0.36), rr, 0.05, pal["pine"], seg=7)
        for vv in vs:
            if vv.co.z < z0 + 0.1:
                vv.co.z -= rng.uniform(0, 0.25)
            vv.co.x += rng.uniform(-0.12, 0.12); vv.co.y += rng.uniform(-0.12, 0.12)
    return mb.mesh(f"pine_{v}")


def broadleaf_mesh(v, fruit=None):
    rng = random.Random(200 + v); pal = P(); mb = MB()
    h = rng.uniform(3.2, 4.6) if fruit else rng.uniform(4.5, 6.5)
    top = Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), h * 0.62))
    mb.cyl((0, 0, -0.3), top, 0.24, 0.15, pal["bark"], seg=6)
    for k in range(2):  # two limbs
        a = rng.uniform(0, 6.28) + k * 3.1
        mb.cyl(top - Vector((0, 0, 0.4)), top + Vector((math.cos(a) * 0.9, math.sin(a) * 0.9, 0.7)), 0.1, 0.05, pal["bark"], seg=5)
    lm = pal["leaf"] if v % 3 else pal["leaf2"]
    blobs = []
    for k in range(rng.randint(4, 6)):
        a = rng.uniform(0, 6.28); rr = rng.uniform(0.0, 1.1)
        c = top + Vector((math.cos(a) * rr, math.sin(a) * rr, rng.uniform(0.4, 1.6)))
        s = rng.uniform(1.1, 1.6) * (0.8 if fruit else 1.0)
        mb.ico(c, s, lm, sub=1, sc=(1, 1, 0.82), jit=0.12, rng=rng); blobs.append((c, s))
    if fruit:
        fm = pal[fruit]
        for k in range(18):
            c, s = rng.choice(blobs)
            d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 0.5))).normalized()
            mb.ico(c + Vector((d.x * s, d.y * s, d.z * s * 0.82)) * 0.97, 0.12, fm, sub=1)
    return mb.mesh(f"broadleaf_{v}{'_' + fruit if fruit else ''}")


def palm_mesh(v):
    rng = random.Random(300 + v); pal = P(); mb = MB()
    h = rng.uniform(5.0, 7.5); lean = rng.uniform(0.6, 1.6)
    pts = [Vector((lean * (t / 6) ** 1.8, 0, h * t / 6)) for t in range(7)]
    for i in range(6):
        mb.cyl(pts[i] - Vector((0, 0, 0.3 if i == 0 else 0)), pts[i + 1], 0.2 - i * 0.015, 0.17 - i * 0.015, pal["palm_bark"], seg=6)
        mb.cyl(pts[i + 1] - Vector((0, 0, 0.06)), pts[i + 1] + Vector((0, 0, 0.04)), 0.21 - i * 0.015, 0.2 - i * 0.015, pal["bark"], seg=6)
    crown = pts[-1]
    for k in range(8):
        a = k * 6.283 / 8 + rng.uniform(-0.2, 0.2)
        L = rng.uniform(2.6, 3.4); d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        left, right = [], []
        for s in range(6):
            t = s / 5
            p = crown + d * (L * t) + Vector((0, 0, 0.9 * math.sin(t * 2.2) - 1.6 * t * t))
            w = 0.45 * math.sin(math.pi * min(1, t * 1.1 + 0.05))
            left.append(p + side * w + Vector((0, 0, -0.12 * w))); right.append(p - side * w + Vector((0, 0, -0.12 * w)))
        mb.tri_strip(left, [p for p in [crown + d * (L * s / 5) + Vector((0, 0, 0.9 * math.sin(s / 5 * 2.2) - 1.6 * (s / 5) ** 2 + 0.06)) for s in range(6)]], pal["palm"])
        mb.tri_strip([crown + d * (L * s / 5) + Vector((0, 0, 0.9 * math.sin(s / 5 * 2.2) - 1.6 * (s / 5) ** 2 + 0.06)) for s in range(6)], right, pal["palm"])
    for k in range(4):
        a = k * 1.57 + 0.4
        mb.ico(crown + Vector((math.cos(a) * 0.25, math.sin(a) * 0.25, -0.25)), 0.16, pal["wood_d"], sub=1)
    return mb.mesh(f"palm_{v}")


def bush_mesh(v):
    rng = random.Random(400 + v); pal = P(); mb = MB()
    for k in range(rng.randint(2, 4)):
        mb.ico((rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5), 0.35), rng.uniform(0.45, 0.75),
               pal["leaf"] if v % 2 else pal["pine"], sub=1, sc=(1, 1, 0.75), jit=0.15, rng=rng)
    return mb.mesh(f"bush_{v}")


def rock_mesh(v):
    rng = random.Random(500 + v); pal = P(); mb = MB()
    mb.ico((0, 0, 0.1), 0.7, pal["rock"], sub=1, sc=(1.2, 0.9, 0.6), jit=0.22, rng=rng)
    return mb.mesh(f"rock_{v}")


def cloud_mesh(v):
    rng = random.Random(600 + v); pal = P(); mb = MB()
    for k in range(rng.randint(5, 8)):
        mb.ico((rng.uniform(-9, 9), rng.uniform(-4, 4), rng.uniform(0, 2)), rng.uniform(2.5, 4.5), pal["cloud"], sub=1, sc=(1.4, 1, 0.6), jit=0.1, rng=rng)
    return mb.mesh(f"cloud_{v}")


def scatter_ground_detail(coll, rng_seed=7):
    """grass tufts and wild flowers merged into a few big meshes (cheap), only on grass, off paths/plazas/fields"""
    rng = random.Random(rng_seed); pal = P()
    paths = village_paths()
    mbs = {k: MB() for k in ("forest", "garden", "fisher")}
    for name, (c, r, h) in ISL.items():
        mb = mbs[name]; n = int(r * r * 1.6)
        for _ in range(n):
            a = rng.uniform(0, 6.283); d = r * math.sqrt(rng.random()) * 0.95
            x, y = c.x + math.cos(a) * d, c.y + math.sin(a) * d
            z = height(x, y)
            if z < 0.7:
                continue
            p2 = Vector((x, y))
            if min(_seg_dist(p2, aa, bb) for aa, bb in paths) < 1.2 or _in_rect(p2, FIELD, 1.0):
                continue
            if any((p2 - vc).length < 8 for vc in VIL.values()):
                continue
            if rng.random() < 0.06:   # flower clump
                fm = rng.choice([pal["flower_w"], pal["flower_y"], pal["flower_p"]])
                for k in range(3):
                    mb.ico((x + rng.uniform(-0.2, 0.2), y + rng.uniform(-0.2, 0.2), z + 0.18), 0.06, fm, sub=0)
                continue
            hh = rng.uniform(0.25, 0.5)
            for k in range(3):
                a2 = rng.uniform(0, 6.283); ox, oy = math.cos(a2) * 0.06, math.sin(a2) * 0.06
                tip = (x + ox * 3 + rng.uniform(-0.05, 0.05), y + oy * 3, z + hh)
                mb.poly([(x - oy, y + ox, z - 0.05), (x + oy, y - ox, z - 0.05), tip], pal["grass"])
    for k, mb in mbs.items():
        place(mb.mesh(f"grass_{k}"), (0, 0, 0), coll=coll, name=f"grass_{k}")


# ------------------------------------------------------------------ buildings
def thatch_roof(mb, cx, cy, z, w, d, pitch, over, pal, mat=None, hip=False, rng=R):
    """gable roof along x: two thick thatch slabs in 3 overlapping courses + ridge"""
    tm = mat or pal["thatch"]
    hw = w / 2 + over; hd = d / 2 + over
    rise = (d / 2) * math.tan(pitch)
    for side in (-1, 1):
        for k in range(3):     # courses: lower ones stick out further, each a thick slab
            t0, t1 = k / 3.0, (k + 1) / 3.0 + 0.08
            y0 = side * hd * (1 - t0); y1 = side * hd * (1 - min(1, t1))
            z0 = z - over * math.tan(pitch) + (rise + over * math.tan(pitch)) * t0 - 0.05 * k
            z1 = z - over * math.tan(pitch) + (rise + over * math.tan(pitch)) * min(1, t1)
            ex = hw + 0.08 * (2 - k)
            th = 0.22
            pts = [Vector((-ex, y0, z0)), Vector((ex, y0, z0)), Vector((ex, y1, z1)), Vector((-ex, y1, z1))]
            if hip:
                sh = (1 - t0) * 0.0
            top = [p + Vector((0, 0, th)) for p in pts]
            vs = [mb.bm.verts.new(p + Vector((cx, cy, 0))) for p in pts + top]
            for q in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
                try:
                    f = mb.bm.faces.new([vs[i] for i in q]); f.material_index = mb._mi(tm)
                except ValueError:
                    pass
            for vv in vs:
                vv.co += Vector((rng.uniform(-0.04, 0.04), rng.uniform(-0.04, 0.04), rng.uniform(-0.05, 0.05)))
    mb.cyl((cx - hw - 0.1, cy, z + rise + 0.22), (cx + hw + 0.1, cy, z + rise + 0.22), 0.2, 0.2, pal["thatch_d"], seg=6)
    return rise


def longhouse_mesh(v, big=False):
    """forest longhouse: stone footing, log walls (log-cabin corners), plank gables, thatched gable roof"""
    rng = random.Random(700 + v); pal = P(); mb = MB()
    w, d, h = (10.0, 6.0, 2.6) if big else (rng.uniform(6.0, 7.5), rng.uniform(4.2, 5.0), 2.15)
    base = 0.55 if big else 0.32
    mb.box((0, 0, base / 2 - 0.15), (w + 0.5, d + 0.5, base + 0.3), pal["stone"])
    for sx in (-1, 1):  # corner boulders
        for sy in (-1, 1):
            mb.ico((sx * (w / 2 + 0.25), sy * (d / 2 + 0.25), 0.15), 0.35, pal["stone"], sub=1, jit=0.2, rng=rng)
    n = int(h / 0.3); rlog = 0.155
    door_w = 1.5 if big else 1.15; door_h = 2.0 if big else 1.75
    for i in range(n):
        zc = base + rlog + i * 0.3
        mb.cyl((-w / 2 - 0.3, d / 2, zc), (w / 2 + 0.3, d / 2, zc), rlog, rlog, pal["log"], seg=6)    # back wall
        if zc - base < door_h:   # front wall with a door gap
            mb.cyl((-w / 2 - 0.3, -d / 2, zc), (-door_w / 2, -d / 2, zc), rlog, rlog, pal["log"], seg=6)
            mb.cyl((door_w / 2, -d / 2, zc), (w / 2 + 0.3, -d / 2, zc), rlog, rlog, pal["log"], seg=6)
        else:
            mb.cyl((-w / 2 - 0.3, -d / 2, zc), (w / 2 + 0.3, -d / 2, zc), rlog, rlog, pal["log"], seg=6)
        for sx in (-1, 1):
            mb.cyl((sx * w / 2, -d / 2 - 0.3, zc + 0.15), (sx * w / 2, d / 2 + 0.3, zc + 0.15), rlog, rlog, pal["log"], seg=6)
    # door: dark opening, frame, lintel
    mb.box((0, -d / 2 + 0.05, base + door_h / 2), (door_w, 0.25, door_h), pal["dark"])
    for sx in (-1, 1):
        mb.box((sx * (door_w / 2 + 0.08), -d / 2 - 0.12, base + door_h / 2), (0.16, 0.16, door_h + 0.1), pal["wood_d"])
    mb.box((0, -d / 2 - 0.12, base + door_h + 0.08), (door_w + 0.5, 0.2, 0.18), pal["wood_d"])
    # small windows with shutters on the sides
    for sx in (-1, 1):
        mb.box((sx * (w / 2 + 0.02), 0, base + 1.3), (0.2, 0.6, 0.45), pal["dark"])
        mb.box((sx * (w / 2 + 0.12), 0.42, base + 1.3), (0.06, 0.3, 0.5), pal["plank"])
    top = base + n * 0.3 + 0.1
    pitch = math.radians(42)
    # gable infill (planks) on both short ends
    rise = (d / 2) * math.tan(pitch)
    for sx in (-1, 1):
        x = sx * (w / 2 + 0.05)
        for k in range(6):
            y = -d / 2 + d * (k + 0.5) / 6
            zz = top + rise * (1 - abs(y) / (d / 2))
            mb.box((x, y, (top + zz) / 2), (0.08, d / 6 - 0.03, max(0.05, zz - top)), pal["plank"])
    rise = thatch_roof(mb, 0, 0, top, w, d, pitch, 0.75, pal, rng=rng)
    # smoke hole cap on the ridge
    mb.box((w * 0.2, 0, top + rise + 0.45), (0.7, 0.7, 0.35), pal["thatch_d"], taper=0.6)
    if big:
        # porch: raised deck, posts, lean-to roof, steps
        mb.box((0, -d / 2 - 1.4, base - 0.05), (w * 0.8, 2.6, 0.2), pal["plank"])
        for k in range(4):
            x = -w * 0.4 + w * 0.8 * k / 3
            mb.cyl((x, -d / 2 - 2.5, base), (x, -d / 2 - 2.5, base + 2.4), 0.13, 0.12, pal["wood"], seg=6)
            mb.box((x, -d / 2 - 2.5, base + 1.6), (0.3, 0.3, 0.12), pal["green"])   # tribe-colour bands on the posts
        # porch lean-to: two thatch courses with ragged edges and a ridge pole
        for k, (yy, zz, dd) in enumerate(((-d / 2 - 2.35, base + 2.42, 1.9), (-d / 2 - 1.05, base + 2.78, 2.0))):
            vs = mb.box((0, yy, zz), (w * 0.88 + 0.1 * k, dd, 0.24), pal["thatch"], rot=Matrix.Rotation(math.radians(-16), 3, "X"))
            for vv in vs:
                vv.co += Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.06, 0.06), rng.uniform(-0.06, 0.06)))
        mb.cyl((-w * 0.45, -d / 2 - 3.2, base + 2.2), (w * 0.45, -d / 2 - 3.2, base + 2.2), 0.1, 0.1, pal["wood_d"], seg=6)
        for k in range(3):
            mb.box((0, -d / 2 - 2.9 - k * 0.35, base - 0.15 - k * 0.15), (2.2, 0.4, 0.15), pal["stone"])
        # strings of shells hanging under the porch eaves: this house is rich
        for k in range(9):
            x = -w * 0.38 + w * 0.76 * k / 8
            for j in range(5):
                mb.ico((x, -d / 2 - 2.6, base + 2.25 - j * 0.14), 0.045, pal["shell"], sub=1, sc=(1, 0.6, 1.2))
    return mb.mesh(f"longhouse_{'big' if big else v}")


def roundhouse_mesh(v):
    """garden roundhouse: stone ring, wattle wall of stakes, two-course conical thatch, finial"""
    rng = random.Random(800 + v); pal = P(); mb = MB()
    r = rng.uniform(2.0, 2.6); h = 1.8
    mb.cyl((0, 0, -0.2), (0, 0, 0.3), r + 0.25, r + 0.2, pal["stone"], seg=12)
    mb.cyl((0, 0, 0.3), (0, 0, h), r, r * 0.98, pal["mud"], seg=14)
    for k in range(20):   # stakes
        a = k * 6.283 / 20
        if abs(math.atan2(math.sin(a + 1.5708), math.cos(a + 1.5708))) < 0.35:
            continue
        p = Vector((math.cos(a) * (r + 0.04), math.sin(a) * (r + 0.04), 0))
        mb.cyl(p + Vector((0, 0, 0.25)), p + Vector((0, 0, h + 0.05)), 0.06, 0.05, pal["wood"], seg=5)
    mb.box((0, -r + 0.05, 0.3 + 0.8), (0.95, 0.5, 1.6), pal["dark"])
    for sx in (-1, 1):
        mb.box((sx * 0.55, -r - 0.05, 1.1), (0.14, 0.14, 1.7), pal["wood_d"])
    mb.box((0, -r - 0.08, 1.95), (1.35, 0.18, 0.16), pal["wood_d"])
    for k, (rb, zb, hh) in enumerate(((r + 0.9, h - 0.25, 1.4), (r * 0.72, h + 0.95, 1.45))):
        vs = mb.cyl((0, 0, zb), (0, 0, zb + hh), rb, 0.08 if k else rb * 0.42, pal["thatch"], seg=14)
        for vv in vs:
            if vv.co.z < zb + 0.05:
                vv.co.z += rng.uniform(-0.12, 0.08)
    mb.cyl((0, 0, h + 2.3), (0, 0, h + 2.9), 0.09, 0.03, pal["wood_d"], seg=5)
    mb.box((0, 0, h + 2.32), (0.5, 0.5, 0.1), pal["red"])
    return mb.mesh(f"roundhouse_{v}")


def stilthouse_mesh(v):
    """fisher stilt house: poles, plank deck, plank walls, thatched gable roof, ladder, blue ridge cloth"""
    rng = random.Random(900 + v); pal = P(); mb = MB()
    w, d = rng.uniform(4.5, 5.5), rng.uniform(3.6, 4.2); lift = 1.5; h = 1.9
    for ix in range(3):
        for iy in range(3):
            x = -w / 2 + w * ix / 2; y = -d / 2 - 1.0 + (d + 1.0) * iy / 2
            mb.cyl((x, y, -1.2), (x, y, lift), 0.12, 0.11, pal["wood_d"], seg=6)
    for k in range(int((d + 1.2) / 0.32)):  # deck planks with gaps (incl. a front porch)
        y = -d / 2 - 1.1 + k * 0.32 + 0.14
        mb.box((0, y, lift + 0.06), (w + 0.3, 0.27, 0.1), pal["plank"])
    for k in range(int(w / 0.35)):   # plank walls
        x = -w / 2 + 0.17 + k * 0.35
        if abs(x) > 0.55:
            mb.box((x, -d / 2 + 0.05, lift + h / 2), (0.32, 0.1, h), pal["plank"])
        mb.box((x, d / 2 - 0.05, lift + h / 2), (0.32, 0.1, h), pal["plank"])
    for sx in (-1, 1):
        mb.box((sx * (w / 2 - 0.05), 0, lift + h / 2), (0.1, d, h), pal["plank"])
    mb.box((0, -d / 2 + 0.1, lift + 0.85), (1.0, 0.2, 1.6), pal["dark"])
    pitch = math.radians(38)
    rise = thatch_roof(mb, 0, 0, lift + h, w, d, pitch, 0.6, pal, rng=rng)
    mb.box((0, 0, lift + h + rise + 0.33), (w + 1.4, 0.5, 0.06), pal["blue"])
    # ladder down from the porch
    for sx in (-1, 1):
        mb.cyl((sx * 0.32, -d / 2 - 1.2, lift + 0.1), (sx * 0.32, -d / 2 - 2.3, -0.1), 0.05, 0.05, pal["wood"], seg=5)
    for k in range(5):
        t = (k + 0.5) / 5
        p = Vector((0, -d / 2 - 1.2 - 1.1 * t, lift + 0.1 - (lift + 0.2) * t))
        mb.cyl(p - Vector((0.32, 0, 0)), p + Vector((0.32, 0, 0)), 0.035, 0.035, pal["wood"], seg=5)
    # porch rail
    for x in (-w / 2, -w / 4, w / 4, w / 2):
        mb.cyl((x, -d / 2 - 1.05, lift), (x, -d / 2 - 1.05, lift + 0.8), 0.05, 0.05, pal["wood"], seg=5)
    mb.cyl((-w / 2, -d / 2 - 1.05, lift + 0.8), (-0.45, -d / 2 - 1.05, lift + 0.8), 0.04, 0.04, pal["wood"], seg=5)
    mb.cyl((0.45, -d / 2 - 1.05, lift + 0.8), (w / 2, -d / 2 - 1.05, lift + 0.8), 0.04, 0.04, pal["wood"], seg=5)
    return mb.mesh(f"stilthouse_{v}")


def granary_mesh():
    pal = P(); mb = MB(); rng = random.Random(5)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.cyl((sx * 0.9, sy * 0.9, -0.2), (sx * 0.9, sy * 0.9, 1.0), 0.12, 0.1, pal["wood_d"], seg=6)
            mb.cyl((sx * 0.9, sy * 0.9, 1.0), (sx * 0.9, sy * 0.9, 1.12), 0.28, 0.28, pal["stone"], seg=7)  # rat guards
    mb.box((0, 0, 1.25), (2.4, 2.4, 0.18), pal["plank"])
    mb.cyl((0, 0, 1.3), (0, 0, 2.6), 1.0, 0.95, pal["mud"], seg=10)
    vs = mb.cyl((0, 0, 2.45), (0, 0, 3.9), 1.55, 0.06, pal["thatch"], seg=10)
    return mb.mesh("granary")


def fence_mesh(points, seed=0):
    pal = P(); mb = MB(); rng = random.Random(seed)
    for a, b in zip(points[:-1], points[1:]):
        a, b = Vector(a), Vector(b); L = (b - a).length; n = max(1, int(L / 0.45))
        for k in range(n + 1):
            p = a.lerp(b, k / n); z = height(p.x, p.y)
            hh = rng.uniform(0.8, 1.0)
            mb.cyl((p.x, p.y, z - 0.2), (p.x, p.y, z + hh), 0.05, 0.035, pal["wood"], seg=5)
        za, zb = height(a.x, a.y), height(b.x, b.y)
        for zz in (0.35, 0.65):
            mb.cyl((a.x, a.y, za + zz), (b.x, b.y, zb + zz), 0.03, 0.03, pal["wood"], seg=4)
    return mb.mesh(f"fence_{seed}")


def woodpile_mesh():
    pal = P(); mb = MB(); rng = random.Random(9)
    for row in range(3):
        for k in range(5 - row):
            y = (k - (4 - row) / 2) * 0.32
            mb.cyl((-0.8, y, 0.16 + row * 0.28), (0.8, y, 0.16 + row * 0.28), 0.15, 0.15, pal["log"], seg=6)
    mb.cyl((1.5, 0, 0), (1.5, 0, 0.5), 0.3, 0.3, pal["log"], seg=8)   # chopping block
    return mb.mesh("woodpile")


def sacks_mesh(n=6, seed=1, jars=True):
    pal = P(); mb = MB(); rng = random.Random(seed)
    for k in range(n):
        x, y = rng.uniform(-0.9, 0.9), rng.uniform(-0.5, 0.5); z = 0.3 if k < n * 0.7 else 0.75
        mb.ico((x, y, z), 0.32, pal["sack"], sub=1, sc=(0.9, 0.8, 1.05), jit=0.08, rng=rng)
        mb.cyl((x, y, z + 0.3), (x, y, z + 0.45), 0.08, 0.05, pal["rope"], seg=5)
    if jars:
        for k in range(3):
            x, y = 1.3 + k * 0.45, rng.uniform(-0.3, 0.3)
            mb.cyl((x, y, 0), (x, y, 0.55), 0.18, 0.22, pal["clay"], seg=8)
            mb.cyl((x, y, 0.55), (x, y, 0.7), 0.22, 0.12, pal["clay"], seg=8)
    return mb.mesh(f"sacks_{seed}")


def canoe_mesh(v):
    pal = P(); mb = MB(); rng = random.Random(1000 + v)
    L = rng.uniform(4.0, 5.0)
    vs = mb.ico((0, 0, 0.0), 1.0, pal["wood"], sub=2, sc=(L / 2, 0.42, 0.42))
    bmesh.ops.bisect_plane(mb.bm, geom=mb.bm.verts[:] + mb.bm.edges[:] + mb.bm.faces[:], plane_co=(0, 0, 0.12), plane_no=(0, 0, 1), clear_outer=True)
    inner = [Vector((math.cos(a) * (L / 2 - 0.35), math.sin(a) * 0.3, 0.06)) for a in [k * 6.283 / 16 for k in range(16)]]
    mb.poly(inner, pal["wood_d"])
    mb.cyl((L * 0.3, 0, 0.1), (L * 0.55, 0.3, 0.35), 0.03, 0.03, pal["wood_d"], seg=4)   # paddle
    mb.box((L * 0.6, 0.38, 0.42), (0.5, 0.06, 0.18), pal["wood_d"])
    return mb.mesh(f"canoe_{v}")


def drying_rack_mesh(seed=0):
    pal = P(); mb = MB(); rng = random.Random(1100 + seed)
    for x in (-1.6, 1.6):
        for s in (-1, 1):
            mb.cyl((x, s * 0.5, -0.2), (x, 0, 1.8), 0.05, 0.05, pal["wood"], seg=5)
    for z in (1.15, 1.6):
        mb.cyl((-1.8, 0, z), (1.8, 0, z), 0.035, 0.035, pal["wood"], seg=5)
        for k in range(8):
            x = -1.4 + k * 0.4 + rng.uniform(-0.05, 0.05)
            mb.cyl((x, 0, z), (x, 0, z - 0.12), 0.008, 0.008, pal["rope"], seg=3)
            mb.ico((x, 0, z - 0.32), 0.1, pal["fish"], sub=1, sc=(0.55, 0.25, 2.0))
            mb.poly([(x - 0.12, 0, z - 0.56), (x + 0.12, 0, z - 0.56), (x, 0, z - 0.46)], pal["fish"])
    return mb.mesh(f"rack_{seed}")


def pier_mesh(length=18.0, seg=2.0):
    pal = P(); mb = MB()
    n = int(length / seg)
    for k in range(n + 1):
        y = k * seg
        for sx in (-1, 1):
            mb.cyl((sx * 0.9, y, -2.5), (sx * 0.9, y, 0.95), 0.12, 0.11, pal["wood_d"], seg=6)
    for k in range(int(length / 0.3)):
        mb.box((0, k * 0.3 + 0.15, 0.82), (2.1, 0.26, 0.08), pal["plank"])
    mb.cyl((-0.9, length, 0.9), (-0.9, length, 1.6), 0.1, 0.1, pal["wood_d"], seg=6)
    return mb.mesh("pier")


def stall_mesh(cloth, goods, seed=0):
    """market stall: four posts, sloped cloth awning in a tribe colour, low table with goods"""
    pal = P(); mb = MB(); rng = random.Random(1200 + seed)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.cyl((sx * 1.1, sy * 0.8, -0.1), (sx * 1.1, sy * 0.8, 2.2 if sy > 0 else 1.8), 0.06, 0.05, pal["wood"], seg=5)
    aw = [Vector((-1.3, -1.0, 1.75)), Vector((1.3, -1.0, 1.75)), Vector((1.3, 1.0, 2.2)), Vector((-1.3, 1.0, 2.2))]
    vs = mb.poly(aw, pal[cloth])
    bmesh.ops.solidify(mb.bm, geom=[f for f in mb.bm.faces if all(v in vs for v in f.verts)], thickness=0.04)
    for k in range(7):    # scalloped edge
        x = -1.2 + k * 0.4
        mb.poly([(x - 0.2, -1.0, 1.75), (x + 0.2, -1.0, 1.75), (x, -1.02, 1.55)], pal[cloth])
    mb.box((0, -0.2, 0.45), (2.0, 0.9, 0.08), pal["plank"])
    for sx in (-1, 1):
        mb.box((sx * 0.85, -0.2, 0.22), (0.08, 0.8, 0.45), pal["wood_d"])
    for k in range(10):
        x, y = rng.uniform(-0.85, 0.85), rng.uniform(-0.55, 0.15)
        if goods == "fish":
            mb.ico((x, y, 0.54), 0.09, pal["fish"], sub=1, sc=(2.2, 0.8, 0.5))
        elif goods == "fruit":
            mb.ico((x, y, 0.56), 0.1, rng.choice([pal["fruit_r"], pal["fruit_o"], pal["fruit_y"]]), sub=1)
        elif goods == "grain":
            if k < 4:
                mb.ico((x, y, 0.75), 0.25, pal["sack"], sub=1, sc=(0.9, 0.8, 1.05))
        elif goods == "shell":
            mb.ico((x * 0.6, y, 0.52), 0.05, pal["shell"], sub=1, sc=(1, 0.8, 0.5))
    return mb.mesh(f"stall_{cloth}_{goods}")


def firepit_mesh():
    pal = P(); mb = MB()
    for k in range(10):
        a = k * 6.283 / 10
        mb.ico((math.cos(a) * 0.7, math.sin(a) * 0.7, 0.08), 0.18, pal["stone"], sub=1, jit=0.2)
    for k in range(4):
        a = k * 1.57
        mb.cyl((math.cos(a) * 0.55, math.sin(a) * 0.55, 0.05), (0, 0, 0.35), 0.07, 0.07, pal["log"], seg=5)
    mb.ico((0, 0, 0.1), 0.35, pal["ember"], sub=1, sc=(1, 1, 0.3))
    return mb.mesh("firepit")


def flame_mesh(seed=0):
    pal = P(); mb = MB(); rng = random.Random(1300 + seed)
    for k in range(4):
        a = rng.uniform(0, 6.28); rr = rng.uniform(0, 0.15)
        b = Vector((math.cos(a) * rr, math.sin(a) * rr, 0.0))
        vs = mb.cyl(b, b + Vector((rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05), rng.uniform(0.5, 0.9))), 0.18, 0.0, pal["flame"], seg=5)
    return mb.mesh(f"flame_{seed}")


def torchpost_mesh():
    pal = P(); mb = MB()
    mb.cyl((0, 0, -0.2), (0, 0, 2.2), 0.06, 0.05, pal["wood_d"], seg=5)
    mb.cyl((0, 0, 2.15), (0, 0, 2.45), 0.12, 0.15, pal["rope"], seg=6)
    return mb.mesh("torchpost")


def veg_beds_mesh(c, n=6, length=7.0):
    pal = P(); mb = MB(); rng = random.Random(14)
    for k in range(n):
        y = c.y + (k - n / 2) * 1.2
        z = height(c.x, y)
        mb.box((c.x, y, z + 0.08), (length, 0.8, 0.35), mat("bed_soil", (0.40, 0.29, 0.18)))
        for j in range(int(length / 0.45)):
            x = c.x - length / 2 + 0.3 + j * 0.45
            mb.ico((x, y + rng.uniform(-0.1, 0.1), z + 0.33), rng.uniform(0.14, 0.2), pal["veg"], sub=1, sc=(1, 1, 0.7), jit=0.2, rng=rng)
    return mb.mesh("veg_beds")


def wheat_field_mesh():
    pal = P(); mb = MB(); rng = random.Random(15)
    c, L, W, ang = FIELD
    Rm = Rz(ang)
    rows = int(W / 0.55)
    for r in range(rows):
        for k in range(int(L / 0.28)):
            lx = -L / 2 + k * 0.28 + rng.uniform(-0.08, 0.08); ly = -W / 2 + r * 0.55 + rng.uniform(-0.08, 0.08)
            p = Rm @ Vector((lx, ly, 0)) + Vector((c.x, c.y, 0)); z = height(p.x, p.y)
            hh = rng.uniform(0.85, 1.15)
            lean = Vector((rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12), 0))
            tip = p + Vector((0, 0, z + hh)) + lean
            mb.poly([p + Vector((-0.03, 0, z - 0.05)), p + Vector((0.03, 0, z - 0.05)), tip - Vector((0, 0, 0.2))], pal["stalk"])
            mb.ico(tip, 0.07, pal["wheat"], sub=0, sc=(0.7, 0.7, 2.3))
    return mb.mesh("wheat_field")


def reef_mesh():
    pal = P(); mb = MB(); rng = random.Random(16)
    for k in range(70):
        a = rng.uniform(0, 6.283); d = 11 * math.sqrt(rng.random())
        x, y = REEF.x + math.cos(a) * d, REEF.y + math.sin(a) * d; z = height(x, y)
        kind = rng.random(); m = rng.choice([pal["coral1"], pal["coral2"], pal["coral3"]])
        if z > -0.8:          # corals stay under water
            continue
        if kind < 0.4:
            for j in range(rng.randint(3, 6)):
                b = Vector((x, y, z)); t = b + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), rng.uniform(0.4, 0.9)))
                mb.cyl(b, t, 0.08, 0.04, m, seg=5); mb.ico(t, 0.09, m, sub=0)
        elif kind < 0.75:
            mb.ico((x, y, z + 0.15), rng.uniform(0.3, 0.6), m, sub=1, sc=(1, 1, 0.55), jit=0.2, rng=rng)
        else:
            mb.cyl((x, y, z - 0.1), (x, y, z + 0.25), 0.55, 0.65, m, seg=8)
    return mb.mesh("reef")


# ------------------------------------------------------------------ world assembly
def build_world(coll=None, detail=True):
    coll = coll or bpy.context.scene.collection
    rng = random.Random(21)
    terrain(coll); sea(coll)
    pal = P()
    out = {"lights": [], "flames": []}

    def on_ground(me, x, y, rz=0.0, s=1.0, sink=0.0, name=None):
        return place(me, (x, y, height(x, y) - sink), rz, coll, s, name)

    # --- forest village -------------------------------------------------------------
    F = VIL["forest"]
    chief = on_ground(longhouse_mesh(0, big=True), F.x, F.y + 11, 0.0, sink=0.1, name="chief_house")
    out["chief_house"] = chief
    lh = [longhouse_mesh(v) for v in range(3)]
    spots = [(-13, 2, -100), (-11, -10, -60), (13, 15, 140), (18, 0, 95), (-6, 16, 180), (2, -13, -15), (16, -11, 40)]
    for i, (dx, dy, rz) in enumerate(spots):
        on_ground(lh[i % 3], F.x + dx, F.y + dy, math.radians(rz + 180), sink=0.1, name=f"longhouse_{i}")
    gm = granary_mesh()
    for dx, dy in ((-7, 13), (-3, 21), (7, 24)):
        on_ground(gm, F.x + dx, F.y + dy, rng.uniform(0, 6), name="granary")
    on_ground(woodpile_mesh(), F.x + 9, F.y - 4, math.radians(30), name="woodpile")
    on_ground(sacks_mesh(8, 1), F.x - 3, F.y + 7.8, 0.1, name="chief_sacks")
    on_ground(sacks_mesh(5, 2, jars=False), F.x + 12.5, F.y + 4, 1.2, name="sacks")
    fp = on_ground(firepit_mesh(), F.x, F.y - 1, name="firepit_forest"); out["flames"].append(fp)
    out["firepit_forest"] = fp
    on_ground(wheat_field_mesh(), 0, 0, name="wheat_field")
    c, L, W, ang = FIELD
    corners = [Rz(ang) @ Vector((sx * (L / 2 + 1), sy * (W / 2 + 1), 0)) + Vector((c.x, c.y, 0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    place(fence_mesh([(p.x, p.y) for p in corners[:3]], 1), (0, 0, 0), coll=coll, name="field_fence")
    for k, (dx, dy) in enumerate(((-4, -8), (6, -8), (-10, 8), (12, 9))):
        tp = on_ground(torchpost_mesh(), F.x + dx, F.y + dy, name=f"torchpost_f{k}"); out["flames"].append(tp)

    # --- garden village -------------------------------------------------------------
    G = VIL["garden"]
    rh = [roundhouse_mesh(v) for v in range(3)]
    for i, (dx, dy) in enumerate(((-7, 3), (-2, 9), (6, 6), (8, -4), (-6, -6), (1, -9))):
        a = math.atan2(-dy, -dx) - math.pi / 2
        on_ground(rh[i % 3], G.x + dx, G.y + dy, a + math.pi, sink=0.05, name=f"roundhouse_{i}")
    place(veg_beds_mesh(G + Vector((14.0, 2.0)), 6), (0, 0, 0), coll=coll, name="veg_beds")
    fruit_trees = [broadleaf_mesh(10 + v, fruit=f) for v, f in enumerate(("fruit_r", "fruit_o", "fruit_y", "fruit_r"))]
    c, L, W, ang = ORCHARD
    for i in range(6):
        for j in range(4):
            p = Rz(ang) @ Vector((-L / 2 + i * L / 5, -W / 2 + j * W / 3, 0)) + Vector((c.x, c.y, 0))
            on_ground(fruit_trees[(i + j) % 4], p.x + rng.uniform(-0.5, 0.5), p.y + rng.uniform(-0.5, 0.5), rng.uniform(0, 6), rng.uniform(0.85, 1.1), name="fruit_tree")
    place(fence_mesh([(G.x + 11, G.y - 3), (G.x + 18, G.y - 3), (G.x + 18, G.y + 7)], 2), (0, 0, 0), coll=coll, name="garden_fence")
    on_ground(stall_mesh("red", "fruit", 3), G.x + 2, G.y + 1, math.radians(200), name="fruit_pile")
    fp = on_ground(firepit_mesh(), G.x, G.y, name="firepit_garden"); out["flames"].append(fp)

    # --- fisher village -------------------------------------------------------------
    S = VIL["fisher"]
    sh = [stilthouse_mesh(v) for v in range(3)]
    for i, (dx, dy, rz) in enumerate(((-6, -4, 200), (-1, -8, 190), (5, -6, 170), (9, 2, 120), (-8, 5, 240))):
        on_ground(sh[i % 3], S.x + dx, S.y + dy, math.radians(rz), name=f"stilthouse_{i}")
    pier = place(pier_mesh(20), (S.x - 9, S.y - 14, 0), math.radians(150), coll, name="pier")
    for k in range(4):
        cx, cy = S.x - 12 + k * 3.2, S.y - 13 + k * 0.6
        place(canoe_mesh(k), (cx, cy, max(0.05, height(cx, cy) + 0.12)), math.radians(70 + k * 12), coll, name="canoe")
    for k in range(3):
        on_ground(drying_rack_mesh(k), S.x + 2 + k * 4.2, S.y + 7 - k, math.radians(20 + k * 10), name="drying_rack")
    fp = on_ground(firepit_mesh(), S.x + 1, S.y - 1, name="firepit_fisher"); out["flames"].append(fp)

    # --- market (forest island east beach, facing the fisher island) -------------------
    M = VIL["market"]
    for i, (cl, goods, dx, dy, rz) in enumerate((("blue", "fish", -4, 3, 160), ("red", "fruit", 0, 4.5, 180), ("green", "grain", 4, 3, 200), ("green", "shell", 3, -4, 20))):
        on_ground(stall_mesh(cl, goods, i), M.x + dx, M.y + dy, math.radians(rz), name=f"stall_{goods}")

    # --- vegetation -----------------------------------------------------------------
    if detail:
        pines = [pine_mesh(v) for v in range(4)]; broad = [broadleaf_mesh(v) for v in range(4)]
        palms = [palm_mesh(v) for v in range(4)]; bushes = [bush_mesh(v) for v in range(3)]; rocks = [rock_mesh(v) for v in range(4)]
        avoid = [(VIL["forest"], 24), (VIL["garden"], 20), (VIL["fisher"], 17), (VIL["market"], 10), (FIELD[0], 17), (ORCHARD[0], 15)]
        paths = village_paths()

        def free(x, y, extra=0.0):
            p = Vector((x, y))
            if any((p - c).length < r + extra for c, r in avoid):
                return False
            return min(_seg_dist(p, a, b) for a, b in paths) > 2.0

        n = 0
        for name, (c, r, h) in ISL.items():
            cnt = {"forest": 340, "garden": 110, "fisher": 90}[name]
            for _ in range(cnt * 3):
                if cnt <= 0:
                    break
                a = rng.uniform(0, 6.283); d = r * math.sqrt(rng.random())
                x, y = c.x + math.cos(a) * d, c.y + math.sin(a) * d; z = height(x, y)
                if z < 0.6 or not free(x, y):
                    continue
                if name == "forest":
                    # dense woods on the west and north, thinning towards the village and beach
                    wild = (x < -8 or y > 26) or rng.random() < 0.18
                    if not wild:
                        continue
                    me = pines[rng.randrange(4)] if (z > 1.6 or rng.random() < 0.55) else broad[rng.randrange(4)]
                elif name == "garden":
                    me = broad[rng.randrange(4)] if rng.random() < 0.7 else palms[rng.randrange(4)]
                else:
                    me = palms[rng.randrange(4)] if (z < 1.6 or rng.random() < 0.8) else broad[rng.randrange(4)]
                on_ground(me, x, y, rng.uniform(0, 6.283), rng.uniform(0.8, 1.2), sink=0.1, name="tree"); cnt -= 1; n += 1
            # bushes and rocks
            for _ in range(int(r * 1.5)):
                a = rng.uniform(0, 6.283); d = r * math.sqrt(rng.random())
                x, y = c.x + math.cos(a) * d, c.y + math.sin(a) * d; z = height(x, y)
                if z < 0.3 or not free(x, y, -6):
                    continue
                if rng.random() < 0.55:
                    on_ground(bushes[rng.randrange(3)], x, y, rng.uniform(0, 6), rng.uniform(0.7, 1.3), sink=0.1, name="bush")
                else:
                    on_ground(rocks[rng.randrange(4)], x, y, rng.uniform(0, 6), rng.uniform(0.5, 1.6), sink=0.15, name="rock")
        # beach rocks at the waterline
        for _ in range(140):
            name = rng.choice(list(ISL)); c, r, h = ISL[name]
            a = rng.uniform(0, 6.283)
            for d in [r * (0.9 + 0.02 * k) for k in range(15)]:
                x, y = c.x + math.cos(a) * d, c.y + math.sin(a) * d
                if height(x, y) < 0.15:
                    on_ground(rocks[rng.randrange(4)], x, y, rng.uniform(0, 6), rng.uniform(0.4, 1.3), sink=0.2, name="shore_rock"); break
        scatter_ground_detail(coll)
        place(reef_mesh(), (0, 0, 0), coll=coll, name="reef")
        # far islands on the horizon and clouds for depth
        for k in range(7):
            a = -0.6 + k * 0.55; d = rng.uniform(380, 560)
            mb = MB(); mb.ico((0, 0, -4), 1.0, pal["pine"], sub=2, sc=(rng.uniform(40, 80), rng.uniform(25, 45), rng.uniform(14, 30)), jit=0.06, rng=rng)
            place(mb.mesh(f"far_island_{k}"), (40 + math.cos(a) * d, 30 + math.sin(a) * d, 0), rng.uniform(0, 6), coll, name="far_island")
        cl = [cloud_mesh(v) for v in range(4)]
        for k in range(26):
            a = rng.uniform(0, 6.283); d = rng.uniform(120, 520)
            place(cl[k % 4], (40 + math.cos(a) * d, 30 + math.sin(a) * d, rng.uniform(60, 110)), rng.uniform(0, 6), coll, rng.uniform(0.8, 2.2), name="cloud")
    return out


# ------------------------------------------------------------------ looks (light, sky, render, compositor)
def setup_render(res=(2560, 1440), fps=24, samples=64):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.fps = fps; sc.render.fps_base = 1.0
    ee = sc.eevee
    ee.taa_render_samples = samples
    ee.use_raytracing = True
    ee.ray_tracing_method = "SCREEN"
    ee.use_shadows = True; ee.shadow_ray_count = 2; ee.shadow_step_count = 8
    ee.use_fast_gi = True
    ee.shadow_pool_size = "1024"
    ee.volumetric_end = 600; ee.volumetric_tile_size = "8"; ee.use_volumetric_shadows = True
    ee.bokeh_max_size = 60
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Punchy"
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "8"
    sc.render.film_transparent = False
    sc.render.use_persistent_data = True
    return sc


def sky(kind="day", az_o=None, elev_o=None):
    """day / golden / night: sun + physical sky + a light atmospheric haze.
    az: horizontal direction the sunlight comes FROM, as an angle (deg) in the xy plane (0 = +x, 90 = +y)."""
    sc = bpy.context.scene
    w = sc.world or bpy.data.worlds.new("World"); sc.world = w
    nt = w.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground")
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    elev, az, strength, col, bgs = {
        "day": (38, 145, 4.8, (1.0, 0.95, 0.86), 1.0),
        "golden": (9, 115, 4.2, (1.0, 0.66, 0.38), 0.8),
        "dawn": (5, 75, 3.0, (1.0, 0.62, 0.45), 0.6),
        "night": (24, 220, 0.12, (0.55, 0.65, 1.0), 0.04),
    }[kind]
    if az_o is not None:
        az = az_o            # the sun sits in direction (cos az, sin az): the lamp below is rotated to match
    if elev_o is not None:
        elev = elev_o
    if kind == "night":
        g = nt.nodes.new("ShaderNodeTexGradient"); tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Rotation"].default_value = (0, math.radians(90), 0)
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].color = (0.004, 0.006, 0.02, 1); cr.color_ramp.elements[1].color = (0.02, 0.04, 0.09, 1)
        nt.links.new(tc.outputs["Generated"], mp.inputs[0]); nt.links.new(mp.outputs[0], g.inputs[0])
        nt.links.new(g.outputs[0], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 1.0
    else:
        st = nt.nodes.new("ShaderNodeTexSky"); st.sky_type = "MULTIPLE_SCATTERING"
        st.sun_elevation = math.radians(elev); st.sun_rotation = math.radians(az)
        st.sun_disc = False
        # the sky the camera sees is bright; the sky that lights the scene is much dimmer (keeps colours rich)
        bg2 = nt.nodes.new("ShaderNodeBackground"); lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(st.outputs[0], bg.inputs["Color"]); bg.inputs["Strength"].default_value = 0.07 * bgs
        nt.links.new(st.outputs[0], bg2.inputs["Color"]); bg2.inputs["Strength"].default_value = 0.22 * bgs
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0])
        nt.links.new(bg.outputs[0], mx.inputs[1]); nt.links.new(bg2.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
    # sun
    haze(kind)
    for o in [o for o in bpy.data.objects if o.name.startswith("SUN")]:
        bpy.data.objects.remove(o)
    ld = bpy.data.lights.new("SUN", "SUN"); ld.energy = strength; ld.color = col; ld.angle = math.radians(1.2 if kind != "night" else 2.5)
    s = bpy.data.objects.new("SUN", ld); sc.collection.objects.link(s)
    s.rotation_euler = (math.radians(90 - elev), 0, math.radians(az + 90))
    return s


def haze(kind):
    """aerial perspective: a bounded volume box over the archipelago (a world volume would swallow the sun)"""
    for o in [o for o in bpy.data.objects if o.name == "HAZE"]:
        bpy.data.objects.remove(o)
    dens = {"day": 0.0012, "golden": 0.0022, "dawn": 0.003, "night": 0.0015}[kind]
    m = bpy.data.materials.get("haze_" + kind) or bpy.data.materials.new("haze_" + kind)
    nt = m.node_tree; nt.nodes.clear()
    o_ = nt.nodes.new("ShaderNodeOutputMaterial"); v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = dens
    v.inputs["Color"].default_value = (0.78, 0.87, 1.0, 1) if kind in ("day", "night") else (1.0, 0.82, 0.66, 1)
    v.inputs["Anisotropy"].default_value = 0.6
    nt.links.new(v.outputs[0], o_.inputs["Volume"])
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new("HAZE"); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = bpy.data.objects.new("HAZE", me); bpy.context.scene.collection.objects.link(o)
    o.location = (40, 30, 40); o.scale = (900, 900, 80)
    o.visible_shadow = False
    return o


def compositor(vignette=0.32, bloom=True):
    """bloom on fire/emissives + soft vignette"""
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new("S06_comp", "CompositorNodeTree")
    sc.compositing_node_group = ng
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers"); out = ng.nodes.new("NodeGroupOutput")
    cur = rl.outputs["Image"]
    if bloom:
        gl = ng.nodes.new("CompositorNodeGlare")
        try:
            gl.inputs["Type"].default_value = "Bloom"
        except Exception:
            pass
        for k, v in (("Threshold", 1.2), ("Strength", 0.35), ("Size", 0.6)):
            if k in gl.inputs:
                try:
                    gl.inputs[k].default_value = v
                except Exception:
                    pass
        ng.links.new(cur, gl.inputs["Image"]); cur = gl.outputs["Image"]
    if vignette:
        em = ng.nodes.new("CompositorNodeEllipseMask")
        em.inputs["Size"].default_value = (0.95, 0.95)
        bl = ng.nodes.new("CompositorNodeBlur")
        bl.inputs["Size"].default_value = (500, 500)
        ng.links.new(em.outputs[0], bl.inputs["Image"])
        mr = ng.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = 1 - vignette; mr.inputs["To Max"].default_value = 1.0
        ng.links.new(bl.outputs[0], mr.inputs["Value"])
        mix = ng.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        ng.links.new(cur, mix.inputs[6]); ng.links.new(mr.outputs[0], mix.inputs[7])
        cur = mix.outputs[2]
    # film grade: cool lift, warm gain, a touch more saturation
    cb = ng.nodes.new("CompositorNodeColorBalance")
    try:
        cb.inputs["Type"].default_value = "Lift/Gamma/Gain"
    except Exception:
        pass
    lifts = [i for i in cb.inputs if i.name == "Lift"]; gains = [i for i in cb.inputs if i.name == "Gain"]
    for i in lifts:
        if i.type == "RGBA":
            i.default_value = (0.97, 1.0, 1.04, 1)
    for i in gains:
        if i.type == "RGBA":
            i.default_value = (1.05, 1.0, 0.94, 1)
    ng.links.new(cur, cb.inputs["Image"]); cur = cb.outputs[0]
    hs = ng.nodes.new("CompositorNodeHueSat")
    hs.inputs["Saturation"].default_value = 1.12
    ng.links.new(cur, hs.inputs["Image"]); cur = hs.outputs[0]
    ng.links.new(cur, out.inputs[0])
    return ng


def camera(name, loc, target, lens=35, fstop=2.8, focus=None, coll=None, shift=(0, 0)):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = 36
    cd.clip_start = 0.1; cd.clip_end = 2000
    cd.shift_x, cd.shift_y = shift
    o = bpy.data.objects.new(name, cd); (coll or bpy.context.scene.collection).objects.link(o)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cd.dof.use_dof = fstop is not None
    if fstop:
        cd.dof.aperture_fstop = fstop
        cd.dof.focus_distance = focus if focus else d.length
    return o


def point_light(loc, energy, color, radius=0.2, name="L", coll=None, shadow=True):
    ld = bpy.data.lights.new(name, "POINT"); ld.energy = energy; ld.color = color; ld.shadow_soft_size = radius
    ld.use_shadow = shadow
    o = bpy.data.objects.new(name, ld); (coll or bpy.context.scene.collection).objects.link(o); o.location = loc
    return o
