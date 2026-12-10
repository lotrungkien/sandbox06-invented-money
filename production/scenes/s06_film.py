"""Sandbox 06 film: timeline, light rig, camera rig, effects and the staging of all 64 VO blocks.

Global time: frame = round(t * 24) + 1, t in seconds of the VO recording.
"""
import bpy, bmesh, math, random, json, os, sys
from mathutils import Vector, Matrix, Euler
import os as _os
_H = _os.path.dirname(_os.path.abspath(__file__))
sys.path.insert(0, _os.path.join(_H, "..", "characters")); sys.path.insert(0, _H)
import s06_world as W
import s06_actors as Act
import ue_villager2 as V
import build_anim_test as BT

FPS = 24
HERE = _H
SHOTS_AUTO = json.load(open(f"{HERE}/shots_auto.json"))
BLOCKS = json.load(open(f"{HERE}/blocks.json"))


def fr(t):
    return int(round(t * FPS)) + 1


def block_range(n):
    segs = [s for s in SHOTS_AUTO if s["block"] == n]
    return segs[0]["cut_in"], segs[-1]["cut_out"]


def block_cuts(n, max_len=5.0, want=1, min_len=2.3):
    """sub-shots for block n: VO segments (long ones split), then the longest split again until
    there is one sub-shot per camera setup (never shorter than min_len)"""
    cuts = _block_cuts(n, max_len)
    while len(cuts) < want:
        i = max(range(len(cuts)), key=lambda k: cuts[k][1] - cuts[k][0])
        a, b = cuts[i]
        if (b - a + 1) / FPS < 2 * min_len:
            break
        m = (a + b + 1) // 2
        cuts[i:i + 1] = [(a, m - 1), (m, b)]
    return cuts


def _block_cuts(n, max_len=5.0):
    """sub-shot ranges for block n (frames): one per VO segment, long segments split"""
    out = []
    for s in [s for s in SHOTS_AUTO if s["block"] == n]:
        a, b = fr(s["cut_in"]), fr(s["cut_out"]) - 1
        L = (b - a + 1) / FPS
        k = max(1, math.ceil(L / max_len - 0.12))
        for i in range(k):
            out.append((a + (b - a + 1) * i // k, a + (b - a + 1) * (i + 1) // k - 1))
    return out


MALE = ["Bill01", "Bill02", "Bill03", "Bill04", "Bill05", "Bill08", "Bill09", "Bill11", "Bill12"]
FEMALE = ["BillW01", "BillW02", "BillW03", "BillW04"]
TRIBE_OF = {"S": "fisher", "G": "gardener", "F": "forester"}

# fixed characters of the story (model, tribe)
CAST = {
    "fisher27": ("Bill04", "fisher"), "moss": ("Bill09", "gardener"), "fisher24": ("Bill12", "fisher"),
    "ash": ("Bill05", "forester"), "clover": ("BillW01", "gardener"), "fisher22": ("Bill03", "fisher"),
    "forester93": ("Bill02", "forester"), "h74": ("Bill11", "forester"), "f91": ("Bill05", "forester"),
    "oakes": ("Bill08", "forester"), "marlin": ("Bill01", "fisher"), "fisher8": ("Bill03", "fisher"),
}


def G(x, y, dz=0.0):
    """point dz metres above the ground (or the sea surface)"""
    return Vector((x, y, max(0.0, W.height(x, y)) + dz))


# ------------------------------------------------------------------ light rig (keyed per shot)
class Light:
    def __init__(self):
        sc = bpy.context.scene
        w = bpy.data.worlds.new("S06_world"); sc.world = w
        nt = w.node_tree; nt.nodes.clear(); L = nt.links
        out = nt.nodes.new("ShaderNodeOutputWorld")
        st = nt.nodes.new("ShaderNodeTexSky"); st.sky_type = "MULTIPLE_SCATTERING"; st.sun_disc = False
        bgl = nt.nodes.new("ShaderNodeBackground"); bgc = nt.nodes.new("ShaderNodeBackground")
        lp = nt.nodes.new("ShaderNodeLightPath"); mday = nt.nodes.new("ShaderNodeMixShader")
        L.new(st.outputs[0], bgl.inputs["Color"]); L.new(st.outputs[0], bgc.inputs["Color"])
        L.new(lp.outputs["Is Camera Ray"], mday.inputs[0]); L.new(bgl.outputs[0], mday.inputs[1]); L.new(bgc.outputs[0], mday.inputs[2])
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); gr = nt.nodes.new("ShaderNodeTexGradient")
        mp.inputs["Rotation"].default_value = (0, math.radians(90), 0)
        cr = nt.nodes.new("ShaderNodeValToRGB")
        cr.color_ramp.elements[0].color = (0.004, 0.006, 0.02, 1); cr.color_ramp.elements[1].color = (0.025, 0.045, 0.10, 1)
        L.new(tc.outputs["Generated"], mp.inputs[0]); L.new(mp.outputs[0], gr.inputs[0]); L.new(gr.outputs[0], cr.inputs[0])
        bgn = nt.nodes.new("ShaderNodeBackground"); L.new(cr.outputs[0], bgn.inputs["Color"])
        mtod = nt.nodes.new("ShaderNodeMixShader")
        L.new(mday.outputs[0], mtod.inputs[1]); L.new(bgn.outputs[0], mtod.inputs[2]); L.new(mtod.outputs[0], out.inputs["Surface"])
        self.st, self.bgl, self.bgc, self.mtod, self.bgn = st, bgl, bgc, mtod, bgn
        self.haze = W.haze("day")
        hm = self.haze.data.materials[0]; self.hv = hm.node_tree.nodes["Principled Volume"]
        ld = bpy.data.lights.new("SUN", "SUN"); self.sun = bpy.data.objects.new("SUN", ld); sc.collection.objects.link(self.sun)
        self.night_lights = []      # (light object, energy at night)
        self.flames = []            # village fire meshes, hidden in daylight

    PRE = {  # elev, sun energy, sun colour, sky light, sky seen, night mix, haze density, haze colour, fire level
        "day": (38, 4.8, (1.0, 0.95, 0.86), 0.07, 0.22, 0.0, 0.0012, (0.78, 0.87, 1.0), 0.0),
        "golden": (11, 4.2, (1.0, 0.66, 0.38), 0.056, 0.18, 0.0, 0.0022, (1.0, 0.82, 0.66), 0.0),
        "dawn": (10, 4.4, (1.0, 0.68, 0.50), 0.085, 0.2, 0.0, 0.0026, (1.0, 0.82, 0.74), 0.2),
        "dusk": (3, 2.4, (1.0, 0.48, 0.32), 0.03, 0.10, 0.25, 0.003, (0.95, 0.70, 0.70), 0.6),
        "night": (24, 0.14, (0.55, 0.65, 1.0), 0.0, 0.0, 1.0, 0.0015, (0.6, 0.7, 1.0), 1.0),
    }

    def key(self, f, kind, az):
        elev, se, sc_, skl, sks, nm, hd, hc, fire = self.PRE[kind]
        st = self.st
        st.sun_elevation = math.radians(max(1.0, elev)); st.sun_rotation = math.radians(az)
        st.keyframe_insert("sun_elevation", frame=f); st.keyframe_insert("sun_rotation", frame=f)
        for node, v in ((self.bgl, skl), (self.bgc, sks)):
            node.inputs["Strength"].default_value = v; node.inputs["Strength"].keyframe_insert("default_value", frame=f)
        self.mtod.inputs[0].default_value = nm; self.mtod.inputs[0].keyframe_insert("default_value", frame=f)
        s = self.sun; s.data.energy = se; s.data.color = sc_
        s.rotation_euler = (math.radians(90 - elev), 0, math.radians(az + 90))
        s.data.keyframe_insert("energy", frame=f); s.data.keyframe_insert("color", frame=f); s.keyframe_insert("rotation_euler", frame=f)
        self.hv.inputs["Density"].default_value = hd; self.hv.inputs["Density"].keyframe_insert("default_value", frame=f)
        self.hv.inputs["Color"].default_value = (*hc, 1); self.hv.inputs["Color"].keyframe_insert("default_value", frame=f)
        for o, e in self.night_lights:
            o.data.energy = e * fire; o.data.keyframe_insert("energy", frame=f)
        for o in self.flames:      # village fires only burn from dusk to dawn
            o.hide_render = fire <= 0.0; o.keyframe_insert("hide_render", frame=f)

    def finish(self):
        ids = [bpy.data.worlds["S06_world"].node_tree, self.sun, self.sun.data, self.haze.data.materials[0].node_tree]
        ids += [o.data for o, e in self.night_lights] + list(self.flames)
        for idb in ids:
            for fc in _fcs(idb):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"


def _fcs(idb):
    import ue_anim as A
    try:
        cb = A.channelbag(idb)
        return list(cb.fcurves) if cb else []
    except Exception:
        return []


def key_az(cam, tgt, side=35.0):
    c = Vector((tgt[0] - cam[0], tgt[1] - cam[1]))
    return math.degrees(math.atan2(-c.y, -c.x)) + side


# ------------------------------------------------------------------ camera rig
CAMS = []
_SKIP = ("HAZE", "sea", "cloud", "far_island", "fly", "flies", "torch_light")


def _is_actor(ob):
    o = ob
    while o is not None:
        if o.type == "ARMATURE":
            return True
        o = o.parent
    return ob.type == "MESH" and ob.find_armature() is not None


def _blocked(p, t):
    """is anything solid (not a person) between the camera and the subject?"""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
    nblock = 0
    for q in (t, t + Vector((0, 0, 0.45)), t + Vector((0, 0, -0.35))):
        d = q - p; L = d.length
        if L < 0.3:
            continue
        u = d / L; o = p.copy(); left = L - 0.35
        for _ in range(10):
            hit, loc, nrm, idx, ob, M = sc.ray_cast(dg, o, u, distance=max(0.0, left))
            if not hit:
                break
            if _is_actor(ob) or ob.name.startswith(_SKIP) or (loc - q).length < min(1.6, 0.25 * L):
                step = (loc - o).length + 0.05; o = loc + u * 0.05; left -= step; continue
            nblock += 1
            break
    g = W.height(p.x, p.y)
    hit, loc, nrm, idx, ob, M = sc.ray_cast(dg, p, Vector((0, 0, 1)), distance=6.0)   # under a deck / roof / canopy?
    under = hit and not (_is_actor(ob) or ob.name.startswith(_SKIP))
    return nblock >= 2 or under or (g > -0.3 and p.z < g + 0.15)


def find_clear(p0, p1, t0, t1):
    """keep the framing but swing the camera around its subject (then lift it) until nothing solid is in the way"""
    if not _blocked(p0, t0):
        return p0, p1
    for lift in (0.0, 1.5, 3.5):
        for ang in (20, -20, 40, -40, 65, -65, 90, -90, 120, -120, 150, -150, 180):
            R = Matrix.Rotation(math.radians(ang), 3, "Z")
            q0 = t0 + R @ (p0 - t0) + Vector((0, 0, lift)); q1 = t1 + R @ (p1 - t1) + Vector((0, 0, lift))
            g = W.height(q0.x, q0.y)
            if g > 0 and q0.z < g + 0.3:
                q0.z = g + 0.3
            if not _blocked(q0, t0):
                return q0, (q1 if not _blocked(q1, t1) else q0)
    return p0, p1


def clear_view(p, t):
    """pull the camera in front of any wall, roof, tree or hill between it and its target (people don't count:
    an over-the-shoulder may look past someone); keep it above the ground"""
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
    d = p - t; L = d.length
    if L < 0.05:
        return p
    u = d / L; o = t + u * 0.25; travelled = 0.25
    for _ in range(12):
        hit, loc, nrm, idx, ob, M = sc.ray_cast(dg, o, u, distance=max(0.0, L - travelled))
        if not hit:
            break
        if _is_actor(ob) or ob.name.startswith(_SKIP):
            step = (loc - o).length + 0.05; o = loc + u * 0.05; travelled += step; continue
        if (loc - t).length > 0.5 * L or L < 6:      # the camera is behind a wall / inside something: step in front of it
            p = t + u * max(0.7, (loc - t).length - 0.35)
        break       # an occluder near the subject is left alone (composition, not a broken camera)
    g = W.height(p.x, p.y)
    if g > -0.5 and p.z < max(0.0, g) + 0.3:
        p = Vector((p.x, p.y, max(0.0, g) + 0.3))
    return p


def camera(name, f0, f1, pos, tgt, lens=35, fstop=2.8, mv=None, hand=1.0):
    """camera aimed at a target empty (focus = target), with a move between f0 and f1 and a light handheld drift.
    mv: push/pull (fraction of distance), slide (m, to the right), rise (m), orbit (deg), tgt (vector), lens2"""
    mv = mv or {}
    sc = bpy.context.scene
    te = bpy.data.objects.new(name + "_aim", None); te.empty_display_size = 0.2; sc.collection.objects.link(te)
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = 36; cd.clip_start = 0.05; cd.clip_end = 3000
    cam = bpy.data.objects.new(name, cd); sc.collection.objects.link(cam)
    con = cam.constraints.new("TRACK_TO"); con.target = te; con.track_axis = "TRACK_NEGATIVE_Z"; con.up_axis = "UP_Y"
    cd.dof.use_dof = fstop is not None
    if fstop:
        cd.dof.aperture_fstop = fstop; cd.dof.focus_object = te
    p0, t0 = Vector(pos), Vector(tgt)
    p1, t1 = p0.copy(), t0.copy()
    d = t0 - p0
    right = Vector((d.y, -d.x, 0)).normalized() if d.xy.length > 1e-3 else Vector((1, 0, 0))
    if "push" in mv:
        p1 = p0 + d * mv["push"]
    if "pull" in mv:
        p1 = p0 - d * mv["pull"]
    if "slide" in mv:
        p1 = p1 + right * mv["slide"]; t1 = t1 + right * mv["slide"] * 0.5
    if "rise" in mv:
        p1 = p1 + Vector((0, 0, mv["rise"]))
    if "orbit" in mv:
        R = Matrix.Rotation(math.radians(mv["orbit"]), 3, "Z")
        p1 = t0 + R @ (p1 - t0)
    if "aim" in mv:
        t1 = t1 + Vector(mv["aim"])
    if "p1" in mv:
        p1 = Vector(mv["p1"])
    for t_ in (t0, t1):     # a target under the ground (sloped terrain) is lifted onto it
        g = W.height(t_.x, t_.y)
        if g > 0 and t_.z < g + 0.1:
            t_.z = g + 0.1
    if "follow" not in mv:
        p0, p1 = find_clear(p0, p1, t0, t1)
    p0 = clear_view(p0, t0); p1 = clear_view(p1, t1)
    follow = mv.get("follow")
    if follow is not None:      # (root, offset from the actor to the camera, aim height)
        root, off, ah = follow
        for o_, oc in ((cam, off), (te, Vector((0, 0, ah)))):
            c = o_.constraints.new("COPY_LOCATION"); c.target = root; c.use_offset = True
            if o_ is cam:
                o_.constraints.move(len(o_.constraints) - 1, 0)
        p0 = p1 = Vector(off); t0 = t1 = Vector((0, 0, ah))
    for f, p, t in ((f0, p0, t0), (f1, p1, t1)):
        cam.location = p; te.location = t
        cam.keyframe_insert("location", frame=f); te.keyframe_insert("location", frame=f)
    if "lens2" in mv:
        cd.lens = lens; cd.keyframe_insert("lens", frame=f0); cd.lens = mv["lens2"]; cd.keyframe_insert("lens", frame=f1)
    for o in (cam, te):
        for fc in _fcs(o):
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"; kp.easing = "EASE_IN_OUT"
    if hand:
        dist = max(1.0, d.length)
        for fc in _fcs(te):
            if fc.data_path == "location":
                m = fc.modifiers.new("NOISE"); m.scale = 28 + 6 * fc.array_index; m.strength = 0.012 * hand * dist ** 0.7
                m.phase = random.uniform(0, 100)
    sc.timeline_markers.new(name, frame=f0).camera = cam
    CAMS.append(cam)
    return cam


# ------------------------------------------------------------------ effects
def anim_color(mat, f0, f1, c0, c1):
    b = mat.node_tree.nodes["Principled BSDF"]
    links = [l for l in mat.node_tree.links if l.to_socket == b.inputs["Base Color"]]
    for l in links:
        mat.node_tree.links.remove(l)
    for f, c in ((f0, c0), (f1, c1)):
        b.inputs["Base Color"].default_value = (*c, 1); b.inputs["Base Color"].keyframe_insert("default_value", frame=f)


def fish_pile(x, y, n, f0, f1, rot_from=None, rot_to=None, seed=0, radius=0.45, name="fish_pile"):
    """heap of fish; colour goes from fresh to rotten green between rot_from..rot_to"""
    rng = random.Random(seed)
    m = bpy.data.materials.new(name + "_mat"); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.55, 0.62, 0.66, 1); b.inputs["Roughness"].default_value = 0.35; b.inputs["Metallic"].default_value = 0.3
    mb = W.MB()
    for k in range(n):
        a = rng.uniform(0, 6.28); r = radius * math.sqrt(rng.random())
        z = 0.06 + 0.08 * (1 - r / radius) * rng.random() * (n / 12)
        rot = Matrix.Rotation(rng.uniform(0, 6.28), 3, "Z")
        vs = mb.ico((0, 0, 0), 0.08, m, sub=1, sc=(2.6, 0.9, 0.55))
        for v in vs:
            v.co = rot @ v.co + Vector((math.cos(a) * r, math.sin(a) * r, z))
        tail = [rot @ Vector(p) + Vector((math.cos(a) * r, math.sin(a) * r, z)) for p in ((0.2, 0, 0), (0.3, 0.07, 0), (0.3, -0.07, 0))]
        mb.poly(tail, m)
    o = Act.prop(mb.mesh(name), x, y, 0, f0, f1, name=name)
    if rot_from is not None:
        anim_color(m, rot_from, rot_to, (0.55, 0.62, 0.66), (0.33, 0.45, 0.18))
    return o


def flies(x, y, z, n, f0, f1, spread=0.5, seed=0):
    """small black flies buzzing around a point"""
    rng = random.Random(seed)
    m = W.mat("fly", (0.02, 0.02, 0.02))
    em = bpy.data.objects.new("flies", None); bpy.context.scene.collection.objects.link(em)
    em.location = (x, y, W.height(x, y) + z)
    for k in range(n):
        mb = W.MB(); mb.ico((0, 0, 0), 0.018, m, sub=0, sc=(1.4, 1, 1))
        o = W.place(mb.mesh("fly"), (0, 0, 0), coll=bpy.context.scene.collection, name="fly"); o.parent = em
        for f in range(f0, f1 + 1, 4):
            a = rng.uniform(0, 6.28); r = spread * math.sqrt(rng.random())
            o.location = (math.cos(a) * r, math.sin(a) * r, rng.uniform(-0.15, 0.35)); o.keyframe_insert("location", frame=f)
        for fc in _fcs(o):
            m2 = fc.modifiers.new("NOISE"); m2.scale = 2.0; m2.strength = 0.08
    Act.ALL.append((em, f0, f1))
    return em


def fruit_pile(x, y, n, f0, f1, wilt=None, seed=0):
    rng = random.Random(seed); pal = W.P()
    m = bpy.data.materials.new("fruit_pile_mat"); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.9, 0.35, 0.12, 1); b.inputs["Roughness"].default_value = 0.5
    mb = W.MB()
    for k in range(n):
        a = rng.uniform(0, 6.28); r = 0.35 * math.sqrt(rng.random())
        mb.ico((math.cos(a) * r, math.sin(a) * r, 0.09 + 0.12 * rng.random() * (1 - r / 0.35)), 0.09, m if k % 3 else pal["fruit_y"], sub=1)
    o = Act.prop(mb.mesh("fruit_pile"), x, y, 0, f0, f1, name="fruit_pile")
    if wilt:
        a_, b_ = wilt
        anim_color(m, a_, b_, (0.9, 0.35, 0.12), (0.36, 0.22, 0.10))
        o.keyframe_insert("scale", frame=a_); o.scale = (0.9, 0.9, 0.7); o.keyframe_insert("scale", frame=b_)
    return o


def shell_pile(x, y, f0, f1, grow=None, n=60, seed=0):
    rng = random.Random(seed); pal = W.P()
    mb = W.MB()
    for k in range(n):
        a = rng.uniform(0, 6.28); r = 0.5 * math.sqrt(rng.random())
        c = Vector((math.cos(a) * r, math.sin(a) * r, 0.03 + 0.25 * (1 - r / 0.5) * rng.random()))
        vs = mb.ico((0, 0, 0), 0.05, pal["shell"], sub=1, sc=(1.0, 0.8, 0.45))
        R = Euler((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), rng.uniform(0, 6.28))).to_matrix()
        for v in vs:
            v.co = R @ v.co + c
    o = Act.prop(mb.mesh("shell_pile"), x, y, 0, f0, f1, name="shell_pile")
    if grow:
        o.scale = (0.25, 0.25, 0.25); o.keyframe_insert("scale", frame=grow[0])
        o.scale = (1, 1, 1); o.keyframe_insert("scale", frame=grow[1])
    return o


def one_shell(x, y, z, f0, f1, scale=1.0, glint=True):
    pal = W.P()
    m = bpy.data.materials.new("hero_shell"); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.97, 0.93, 0.85, 1); b.inputs["Roughness"].default_value = 0.18
    b.inputs["Coat Weight"].default_value = 1.0
    bm = bmesh.new(); V.shell_bm(bm, Vector((0, 0, 0)), Vector((0, 0, 1)), 0.05 * scale)
    me = bpy.data.meshes.new("hero_shell"); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = W.place(me, (x, y, z), coll=Act.COLL, name="hero_shell")
    Act.ALL.append((o, f0, f1))
    if glint:
        b.inputs["Emission Color"].default_value = (1, 0.95, 0.85, 1)
        for f, e in ((f0, 0.0), ((f0 + f1) // 2, 0.8), (f1, 0.1)):
            b.inputs["Emission Strength"].default_value = e; b.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
    return o


def hero_cowrie(x, y, z, f0, f1, scale=1.0):
    """a single cowrie for close-ups: glossy dome, cream with tawny flecks, toothed slit underneath"""
    m = bpy.data.materials.new("cowrie"); nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.12; b.inputs["Coat Weight"].default_value = 1.0
    tc = nt.nodes.new("ShaderNodeTexCoord"); nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 60
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.55; cr.color_ramp.elements[0].color = (0.95, 0.90, 0.80, 1)
    cr.color_ramp.elements[1].position = 0.62; cr.color_ramp.elements[1].color = (0.70, 0.48, 0.28, 1)
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"]); nt.links.new(nz.outputs["Fac"], cr.inputs[0]); nt.links.new(cr.outputs[0], b.inputs["Base Color"])
    b.inputs["Emission Color"].default_value = (1, 0.95, 0.85, 1)
    for f, e in ((f0, 0.0), ((f0 + f1) // 2, 0.35), (f1, 0.05)):
        b.inputs["Emission Strength"].default_value = e; b.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
    mb = W.MB()
    vs = mb.ico((0, 0, 0), 1.0, m, sub=3, sc=(0.06 * scale, 0.04 * scale, 0.03 * scale))
    for v in vs:
        if v.co.z < 0:
            v.co.z *= 0.35
    dark = W.mat("cowrie_slit", (0.25, 0.16, 0.10), rough=0.4)
    mb.box((0, 0, -0.0105 * scale), (0.1 * scale, 0.006 * scale, 0.002), dark)
    o = W.place(mb.mesh("hero_cowrie"), (x, y, z + 0.012 * scale), 0.6, Act.COLL, name="hero_cowrie")
    for p_ in o.data.polygons:
        p_.use_smooth = True
    Act.ALL.append((o, f0, f1))
    return o


def necklace_on_table(x, y, f0, f1, n=18, appear=None):
    """a string of shells on a mat; shells appear one by one between appear=(a, b)"""
    pal = W.P()
    z = W.height(x, y)
    mat_ = Act.prop(_mat_mesh(), x, y, 0, f0, f1, name="weave_mat")
    objs = []
    for k in range(n):
        t = k / (n - 1)
        a = math.pi * 0.15 + t * math.pi * 1.4
        p = Vector((x + math.cos(a) * 0.35, y + math.sin(a) * 0.25, z + 0.025))
        o = hero_cowrie(p.x, p.y, p.z, f0, f1, scale=0.55)
        o.rotation_euler.z = a + math.pi / 2
        Act.ALL.pop()
        if appear:
            fa = int(appear[0] + (appear[1] - appear[0]) * t)
            Act.ALL.append((o, fa, f1))
        else:
            Act.ALL.append((o, f0, f1))
        objs.append(o)
    cu = bpy.data.curves.new("cord", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.004
    sp = cu.splines.new("POLY"); sp.points.add(30)
    for i, pt in enumerate(sp.points):
        a = math.pi * 0.05 + i / 30 * math.pi * 1.7
        pt.co = (x + math.cos(a) * 0.35, y + math.sin(a) * 0.25, z + 0.035, 1)
    co = bpy.data.objects.new("cord", cu); Act.COLL.objects.link(co); co.data.materials.append(pal["rope"])
    Act.ALL.append((co, f0, f1))
    return objs


def _mat_mesh():
    mb = W.MB(); mb.box((0, 0, 0.01), (1.2, 0.9, 0.02), W.mat("weave", (0.66, 0.52, 0.30), var=0.2))
    return mb.mesh("weave_mat")


def stocks(root_arm, f0, f1):
    """wooden stocks: a plank yoke around the neck of a kneeling thief"""
    arm = root_arm
    sc = bpy.context.scene; sc.frame_set(f0)
    nk = arm.matrix_world @ arm.pose.bones["neck_01"].head
    mb = W.MB(); pal = W.P()
    mb.box((0, 0, 0), (1.3, 0.12, 0.3), pal["wood_d"])
    for sx in (-1, 1):
        mb.cyl((sx * 0.55, 0, -0.9), (sx * 0.55, 0, 0.25), 0.06, 0.06, pal["wood_d"], seg=6)
    o = W.place(mb.mesh("stocks"), nk + Vector((0, 0, -0.02)), coll=Act.COLL, name="stocks")
    yaw = arm.parent.rotation_euler.z if arm.parent else 0
    o.rotation_euler = (0, 0, yaw)
    Act.ALL.append((o, f0, f1))
    return o


def mound(x, y, f0, f1):
    pal = W.P(); mb = W.MB()
    mb.ico((0, 0, -0.1), 1.0, W.mat("fresh_soil", (0.42, 0.30, 0.19)), sub=2, sc=(1.0, 0.55, 0.35), jit=0.05)
    for k in range(14):
        a = k / 13 * 3.0 + 0.1
        mb.ico((math.cos(a) * 0.32 - 0.05, math.sin(a) * 0.18, 0.24 + 0.02 * math.sin(a)), 0.04, pal["shell"], sub=1, sc=(1, 0.8, 0.5))
    return Act.prop(mb.mesh("grave"), x, y, 0, f0, f1, name="grave")


def unlit_torch(x, y, z, rz, tilt, f0, f1):
    pal = W.P(); mb = W.MB()
    mb.cyl((0, 0, 0), (0, 0, 1.25), 0.035, 0.03, pal["wood_d"], seg=6)
    mb.cyl((0, 0, 1.15), (0, 0, 1.42), 0.07, 0.09, pal["rope"], seg=7)
    o = W.place(mb.mesh("unlit_torch"), (x, y, W.height(x, y) + z), rz, Act.COLL, tilt=(tilt, 0), name="unlit_torch")
    Act.ALL.append((o, f0, f1))
    return o


def door_burst(house, f_open, f0, f1):
    """a plank door in the house's doorway that bursts open at f_open"""
    pal = W.P(); mb = W.MB()
    for k in range(4):
        mb.box((0.18 + k * 0.36 - 0.72 + 0.54, 0, 0.95), (0.33, 0.07, 1.9), pal["plank"])
    mb.box((0, -0.05, 0.5), (1.4, 0.05, 0.12), pal["wood_d"]); mb.box((0, -0.05, 1.45), (1.4, 0.05, 0.12), pal["wood_d"])
    me = mb.mesh("door")
    # hinge at the left jamb of the door (house local frame: door in the -y wall)
    hm = house.matrix_world
    d = 6.0 if "big" in house.data.name else None
    yb = -3.0 if d else -2.3
    base = 0.55 if d else 0.32
    hinge = hm @ Vector((-0.72 if d else -0.57, yb - 0.06, base))
    em = bpy.data.objects.new("door_hinge", None); Act.COLL.objects.link(em)
    em.location = hinge; em.rotation_euler = (0, 0, house.rotation_euler.z)
    o = W.place(me, (0.72 if d else 0.57, 0, 0), coll=Act.COLL, name="door"); o.parent = em
    o.scale = ((1.5 if d else 1.15) / 1.44, 1, (2.0 if d else 1.75) / 1.9)
    for f, a in ((f0, 0), (f_open, 0), (f_open + 5, 100), (f_open + 9, 88), (f1, 92)):
        o.rotation_euler = (0, 0, math.radians(-a)); o.keyframe_insert("rotation_euler", index=2, frame=f)
    Act.ALL.append((em, f0, f1))
    return em


def collapse_existing(h, f_fall, f0, f1):
    """the real house buckles in this shot: a copy falls, the original hides for the shot"""
    o = bpy.data.objects.new("falling_" + h.name, h.data); Act.COLL.objects.link(o)
    o.location = h.location.copy(); o.rotation_euler = h.rotation_euler.copy()
    z0 = h.location.z; rz = h.rotation_euler.z
    for f, (tilt, sink) in ((f0, (0, 0)), (f_fall, (0, 0)), (f_fall + 8, (7, 0.6)), (f_fall + 14, (11, 1.5)), (f1, (12, 1.7))):
        o.rotation_euler = (math.radians(tilt), 0, rz); o.location.z = z0 - sink
        o.keyframe_insert("rotation_euler", frame=f); o.keyframe_insert("location", index=2, frame=f)
    Act.ALL.append((o, f0, f1))
    for f, hide in ((f0 - 1, False), (f0, True), (f1 + 1, False)):
        h.hide_render = hide; h.keyframe_insert("hide_render", frame=f)
        h.hide_viewport = hide; h.keyframe_insert("hide_viewport", frame=f)
    for fc in _fcs(h):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
    h.hide_render = False; h.hide_viewport = False
    return o


def collapse_house(x, y, rz, f_fall, f0, f1, v=1):
    """a longhouse that buckles: roof tilts and sinks (a stand-in copy, hidden outside the shot)"""
    me = W.longhouse_mesh(v)
    o = Act.prop(me, x, y, rz, f0, f1, name="falling_house")
    for f, (tilt, sink) in ((f0, (0, 0)), (f_fall, (0, 0)), (f_fall + 8, (7, 0.6)), (f_fall + 14, (11, 1.5)), (f1, (12, 1.7))):
        o.rotation_euler = (math.radians(tilt), 0, rz); o.location.z = W.height(x, y) - sink
        o.keyframe_insert("rotation_euler", frame=f); o.keyframe_insert("location", index=2, frame=f)
    return o


def torch_light_for(arm, f0, f1, energy=70.0):
    """a warm point light riding on each flame carried by this villager (night shots);
    a walker that stops hands over to his standing double"""
    if arm in Act.STOPS:
        (stop, arrive) = Act.STOPS[arm]
        return torch_light_for_one(arm, f0, min(f1, arrive), energy) + torch_light_for_one(stop[1], arrive + 1, f1, energy)
    return torch_light_for_one(arm, f0, f1, energy)


def torch_light_for_one(arm, f0, f1, energy=70.0):
    out = []
    for o in Act.descendants(arm):
        if o.type == "MESH" and o.name.startswith("flame"):
            ld = bpy.data.lights.new("torch_light", "POINT"); ld.energy = energy; ld.color = (1.0, 0.55, 0.22)
            ld.shadow_soft_size = 0.15; ld.use_shadow = False
            l = bpy.data.objects.new("torch_light", ld); Act.COLL.objects.link(l)
            l.parent = o; l.location = (0, 0, 0)
            bb = [Vector(c) for c in o.bound_box]; l.location = sum(bb, Vector()) / 8 + Vector((0, 0, 0.1))
            for m in o.material_slots:
                if m.material and "flame" in m.material.name:
                    bn = m.material.node_tree.nodes.get("Principled BSDF")
                    if bn:
                        bn.inputs["Emission Color"].default_value = (1.0, 0.45, 0.12, 1); bn.inputs["Emission Strength"].default_value = 7.0
            Act.ALL.append((l, f0, f1)); out.append(l)
    return out


# ------------------------------------------------------------------ crowd helpers
def crowd(n, cx, cy, spread, f0, f1, tribes="SGF", kinds=("idle",), face=None, seed=0, wealth=1, avoid=None, models=None):
    rng = random.Random(seed); out = []
    pts = []
    for k in range(n * 6):
        if len(pts) >= n:
            break
        a = rng.uniform(0, 6.28); r = spread * math.sqrt(rng.random())
        p = Vector((cx + math.cos(a) * r, cy + math.sin(a) * r))
        if all((p - q).length > 1.15 for q in pts) and (avoid is None or (p - Vector(avoid[:2])).length > avoid[2]):
            pts.append(p)
    for k, p in enumerate(pts):
        t = TRIBE_OF[tribes[k % len(tribes)]]
        model = (models or (MALE + FEMALE))[rng.randrange(len(models or (MALE + FEMALE)))]
        yaw = rng.uniform(0, 360) if face is None else math.degrees(math.atan2(face[0] - p.x, -(face[1] - p.y))) + rng.uniform(-25, 25)
        kind = kinds[rng.randrange(len(kinds))]
        out.append(Act.pose(model, t, wealth if not isinstance(wealth, tuple) else rng.choice(wealth), kind, p.x, p.y, yaw, f0, f1, seed=seed * 100 + k))
    return out


def facing(x, y, tx, ty):
    return math.degrees(math.atan2(tx - x, -(ty - y)))
