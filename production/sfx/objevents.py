"""List animated props (not people, cameras or lights) and their key frames in one shot file."""
import bpy, sys, json, re
blend, out = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.open_mainfile(filepath=blend)
res = {}
for o in bpy.data.objects:
    if o.type in ("ARMATURE", "CAMERA", "LIGHT") or not o.animation_data or not o.animation_data.action:
        continue
    p = o
    while p.parent: p = p.parent
    if p.type == "ARMATURE" or p.name.startswith("SKM_") or any(c.type == "ARMATURE" for c in p.children_recursive):
        continue
    base = re.sub(r"\.\d+$", "", o.name)
    act = o.animation_data.action
    fcs = []
    try:
        fcs = list(act.fcurves)
    except Exception:
        for l in act.layers:
            for s in l.strips:
                for cb in s.channelbags: fcs += list(cb.fcurves)
    keys = {}
    for fc in fcs:
        keys.setdefault(fc.data_path, sorted({round(k.co.x) for k in fc.keyframe_points}))
    vis = keys.get("hide_render", [])
    fm = (vis[1] + vis[2]) // 2 if len(vis) >= 3 else bpy.context.scene.frame_start
    bpy.context.scene.frame_set(fm)
    res.setdefault(base, []).append(dict(name=o.name, loc=list(o.matrix_world.translation), keys=keys))
json.dump(res, open(out, "w"))
print({k: len(v) for k, v in res.items()})
