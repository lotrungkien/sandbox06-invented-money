import os
"""Animation helpers for the Sandbox 06 villagers (Bill rigs, UE skeleton).
- bake_loco: retarget an in-place UE mannequin clip (MM_/MF_) onto a Bill rig and bake it to keys
- key_poses: key code-made poses (from ue_villager2.pose or a custom function) at given frames
- loop_action: make every curve of an action cycle forever
"""
import bpy, glob, math
from mathutils import Matrix, Vector, Quaternion
import ue_villager as U
import ue_villager2 as V

# character FBX files (not in the repo): set S06_CHAR_DIR or put them in assets/characters
SRC = os.environ.get("S06_CHAR_DIR", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "characters"))
_anim_cache = {}


def upd():
    bpy.context.view_layer.update()


def channelbag(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return None
    act = ad.action
    if hasattr(act, "fcurves"):
        return act
    from bpy_extras import anim_utils
    return anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)


def loop_action(obj, offset=False):
    cb = channelbag(obj)
    if cb is None:
        return
    for fc in cb.fcurves:
        if not any(m.type == "CYCLES" for m in fc.modifiers):
            m = fc.modifiers.new("CYCLES")
            if offset:
                m.mode_before = m.mode_after = "REPEAT_OFFSET"


def set_interp(obj, kind="BEZIER"):
    cb = channelbag(obj)
    if cb is None:
        return
    for fc in cb.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = kind
            kp.easing = "EASE_IN_OUT" if kind != "LINEAR" else "AUTO"


def anim_armature(name):
    """import a UE clip once; returns its armature (hidden)"""
    if name in _anim_cache and _anim_cache[name].name in bpy.data.objects:
        return _anim_cache[name]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=glob.glob(f"{SRC}/*{name}.FBX")[0])
    new = set(bpy.data.objects) - before
    a = [o for o in new if o.type == "ARMATURE"][0]
    for o in new:
        if o is not a and o.type == "MESH":
            bpy.data.objects.remove(o)
    a.hide_render = True
    a.hide_viewport = True
    # the clip also keys the armature object itself, so steer it through a parent empty
    holder = bpy.data.objects.new("ANIMSRC_" + name, None)
    bpy.context.scene.collection.objects.link(holder)
    a.parent = holder
    holder.hide_viewport = True; holder.hide_render = True
    _anim_cache[name] = a
    return a


def basis_from_pose(arm, P):
    """armature-space pose matrices {bone: M} -> local basis matrices"""
    out = {}
    for b in arm.data.bones:
        Mp = P[b.name]
        if b.parent:
            rest_rel = b.parent.matrix_local.inverted() @ b.matrix_local
            out[b.name] = rest_rel.inverted() @ P[b.parent.name].inverted() @ Mp
        else:
            out[b.name] = b.matrix_local.inverted() @ Mp
    return out


def key_basis(arm, basis, frame, prev=None):
    """insert rotation/location keys from basis matrices; keeps quaternions on one hemisphere"""
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        M = basis[pb.name]
        loc, rot, _ = M.decompose()
        if prev is not None and pb.name in prev and prev[pb.name].dot(rot) < 0:
            rot.negate()
        pb.location = loc
        pb.rotation_quaternion = rot
        pb.scale = (1.0, 1.0, 1.0)
        pb.keyframe_insert("location", frame=frame, group=pb.name)
        pb.keyframe_insert("rotation_quaternion", frame=frame, group=pb.name)
        if prev is not None:
            prev[pb.name] = rot.copy()


def bake_loco(root, arm, clip, start=1, length=None):
    """retarget clip (e.g. 'MM_Walk_InPlace') onto this Bill rig; keys frames start..start+len-1"""
    src = anim_armature(clip)
    act = src.animation_data.action
    f0, f1 = map(int, act.frame_range)
    n = length or (f1 - f0 + 1)
    # put the source rig where the villager stands, facing the same way
    holder = src.parent
    holder.location = root.location.copy()
    holder.rotation_euler = root.rotation_euler.copy()
    upd()
    cons = []
    for pb in arm.pose.bones:
        if pb.name in src.pose.bones:
            c = pb.constraints.new("COPY_ROTATION")
            c.target = src; c.subtarget = pb.name
            c.target_space = "WORLD"; c.owner_space = "WORLD"
            cons.append((pb, c))
    # pelvis travel: the clip's pelvis offset from its rest, scaled to the Bill's leg length
    bpy.context.scene.frame_set(f0)   # full evaluation so the moved holder reaches the clip rig
    upd()
    src_rest = src.matrix_world @ src.data.bones["pelvis"].head_local
    bill_rest = arm.matrix_world @ arm.data.bones["pelvis"].head_local
    k = (bill_rest.z - root.location.z) / max(1e-6, (src_rest.z - holder.location.z))
    sc = bpy.context.scene
    prev = {}
    Mw_inv = arm.matrix_world.inverted()
    for i in range(n):
        sc.frame_set(f0 + i)
        upd()
        P = {pb.name: pb.matrix.copy() for pb in arm.pose.bones}
        want = bill_rest + (src.matrix_world @ src.pose.bones["pelvis"].head - src_rest) * k
        delta_w = want - (arm.matrix_world @ P["pelvis"].translation)
        delta_a = Mw_inv.to_3x3() @ delta_w
        for kname in P:
            P[kname] = Matrix.Translation(delta_a) @ P[kname]
        key_basis(arm, basis_from_pose(arm, P), start + i, prev)
    for pb, c in cons:
        pb.constraints.remove(c)
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    upd()
    return n


def rest(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    upd()


def capture(arm):
    return {pb.name: pb.matrix_basis.copy() for pb in arm.pose.bones}


def apply_basis(arm, basis):
    for pb in arm.pose.bones:
        pb.matrix_basis = basis[pb.name]
    upd()


def compute_pose(root, arm, mesh, kind, F, extra=None):
    """run a code pose from rest; returns (basis, holds, root_z)"""
    rest(arm)
    root.location.z = 0.0
    upd()
    V.TWIST.clear(); V.KNEEL_TOES.clear()
    holds = V.seat_pose(arm, mesh, kind, F) if kind else []
    for sd, d in V.KNEEL_TOES:
        V.toes_to(arm, mesh, sd, d)
    if extra:
        ex = extra(arm, F)
        if isinstance(ex, list):
            holds = list(holds) + ex
    mz = V.ground_clamp(root, mesh)   # raises root if anything is below the ground
    return capture(arm), holds, root.location.z


def key_sequence(root, arm, mesh, F, seq, loop=True):
    """seq = [(frame, kind or None, extra_fn or None), ...]. Keys bones + root height."""
    poses = []
    holds_at = {}
    for fr, kind, extra in seq:
        b, holds, rz = compute_pose(root, arm, mesh, kind, F, extra)
        poses.append((fr, b, rz))
        holds_at[fr] = holds
    prev = {}
    for fr, b, rz in poses:
        key_basis(arm, b, fr, prev)
        root.location.z = rz
        root.keyframe_insert("location", index=2, frame=fr)
    set_interp(arm); set_interp(root)
    if loop:
        loop_action(arm); loop_action(root)
    return holds_at


def foot_report(arm, mesh, frames, label):
    """lowest body point over the frames (negative = under the ground)"""
    sc = bpy.context.scene
    worst = 9
    for f in frames:
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get(); ev = mesh.evaluated_get(dg); me = ev.to_mesh()
        mz = min((mesh.matrix_world @ v.co).z for v in me.vertices); ev.to_mesh_clear()
        worst = min(worst, mz)
    return f"{label}: lowest point {worst:+.3f} m"
