import bpy, sys, json, re
blend, out = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
res = []
for o in bpy.data.objects:
    if "vis_win" not in o: continue
    vw = [int(v) for v in o["vis_win"]]
    a0 = max(sc.frame_start, vw[0]); a1 = min(sc.frame_end, vw[1] - 1)
    if a0 > a1: continue
    # owner armature
    p = o; arm = None
    while p:
        if p.type == "ARMATURE": arm = p
        p = p.parent
    own = o.get("hang_owner")
    f = min(a1, a0 + 1); sc.frame_set(f)
    res.append(dict(name=o.name, base=re.sub(r"\.\d+$", "", o.data.name if o.data else o.name), a0=a0, a1=a1, arm=arm.name if arm else own,
                    loc=list(o.matrix_world.translation)))
json.dump(res, open(out, "w"))
from collections import Counter
print(len(res), Counter(r["base"] for r in res).most_common(15))
