"""render one small EEVEE frame per camera (middle of its shot) into a contact sheet"""
import tempfile, os as _os
import bpy, sys, os
from PIL import Image, ImageDraw
argv = sys.argv[sys.argv.index("--") + 1:]
blend, out = argv[0], argv[1]
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 384, 216
sc.render.engine = "CYCLES"; sc.cycles.samples = 6; sc.cycles.device = "CPU"; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 2
sc.render.use_motion_blur = False
ms = sorted([m for m in sc.timeline_markers if m.camera], key=lambda m: m.frame)
tiles = []
for i, m in enumerate(ms):
    nxt = ms[i + 1].frame if i + 1 < len(ms) else sc.frame_end
    f = (m.frame + nxt) // 2
    sc.frame_set(f); sc.camera = m.camera
    sc.render.filepath = _os.path.join(tempfile.gettempdir(), "_chk.png"); bpy.ops.render.render(write_still=True)
    im = Image.open(_os.path.join(tempfile.gettempdir(), "_chk.png")).convert("RGB"); ImageDraw.Draw(im).text((4, 4), f"{m.name} f{f}", fill=(255, 255, 0))
    tiles.append(im)
cols = 4; rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (384 * cols, 216 * rows))
for i, t in enumerate(tiles):
    sheet.paste(t, ((i % cols) * 384, (i // cols) * 216))
sheet.save(out)
print("SHEET", out, len(tiles))
