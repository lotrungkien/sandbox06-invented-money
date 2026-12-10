"""Sample every actor (pelvis, head, feet, hands) and the active camera on every frame of one shot file."""
import bpy, sys, numpy as np, json, time
blend, out = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
BONES = ["pelvis", "head", "ball_l", "ball_r", "hand_l", "hand_r"]
arms = [o for o in sc.objects if o.type == "ARMATURE" and all(b in o.pose.bones for b in BONES)]
def top(o):
    while o.parent: o = o.parent
    return o
roots = [top(a) for a in arms]
meshes = [[c for c in a.children if c.type == "MESH"] for a in arms]
f0, f1 = sc.frame_start, sc.frame_end
N = f1 - f0 + 1
P = np.zeros((N, len(arms), len(BONES), 3), np.float32)
VIS = np.zeros((N, len(arms)), bool)
CAM = np.zeros((N, 17), np.float32)     # pos 3, rot 9, lens, sensor, aspect, cam index, -
camnames = []
t0 = time.time()
for i, f in enumerate(range(f0, f1 + 1)):
    sc.frame_set(f)
    c = sc.camera
    if c.name not in camnames: camnames.append(c.name)
    M = c.matrix_world
    CAM[i, :3] = M.translation; CAM[i, 3:12] = np.array(M.to_3x3()).ravel()
    CAM[i, 12] = c.data.lens; CAM[i, 13] = c.data.sensor_width; CAM[i, 14] = sc.render.resolution_x / sc.render.resolution_y
    CAM[i, 15] = camnames.index(c.name)
    for j, a in enumerate(arms):
        v = not a.hide_render and any(not m.hide_render for m in meshes[j]) if meshes[j] else not a.hide_render
        VIS[i, j] = v
        if v:
            mw = a.matrix_world
            for k, b in enumerate(BONES):
                P[i, j, k] = mw @ a.pose.bones[b].head
    if i % 200 == 0: print("frame", f, f"{time.time() - t0:.0f}s", flush=True)
np.savez_compressed(out, P=P, VIS=VIS, CAM=CAM, f0=f0, f1=f1,
                    arms=np.array([a.name for a in arms]), roots=np.array([r.name for r in roots]), cams=np.array(camnames))
print("DONE", len(arms), N, f"{time.time() - t0:.0f}s")
