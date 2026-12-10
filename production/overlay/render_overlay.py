"""Render the Sandbox 06 2D overlay: transparent PNG frames 2560x1440 @ 24 fps, aligned to the film's timeline
(frame 1 = first frame of the VO = frame 1 of the Blender files), then (optionally) one ProRes 4444 .mov with alpha.

    python render_overlay.py                 render everything (frames + .mov)
    python render_overlay.py --frames 1-2000 render part of it
    python render_overlay.py --still 300 4200 9500     single frames to check
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CFG = json.load(open(os.path.join(HERE, "overlay_config.json"), encoding="utf-8"))
FPS = CFG["fps"]


def _active(t):
    from ovl_timeline import ELEMENTS
    return [e for e in ELEMENTS if e.active(t)]


def render_frame(f):
    from ovl_draw import Canvas
    t = (f - 1) / FPS
    act = _active(t)
    if not act:
        return None
    cv = Canvas()
    for e in act:
        e.draw(cv, t)
    return cv.result()


def _job(args):
    f, out = args
    p = os.path.join(out, f"S06_overlay_{f:05d}.png")
    if os.path.exists(p):
        return f, "skip"
    im = render_frame(f)
    if im is None:
        return f, "blank"
    im.save(p, compress_level=1)
    return f, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(HERE, "frames"))
    ap.add_argument("--frames", default=f"1-{CFG['last_frame']}")
    ap.add_argument("--workers", type=int, default=0, help="0 = all cores, capped at 60 (Windows limit)")
    ap.add_argument("--still", type=int, nargs="*")
    ap.add_argument("--no-mov", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.still:
        for f in a.still:
            im = render_frame(f)
            p = os.path.join(a.out, f"still_{f:05d}.png")
            (im or __import__("PIL.Image", fromlist=["Image"]).new("RGBA", (CFG["width"], CFG["height"]))).save(p)
            print("still", p)
        return
    f0, f1 = (int(x) for x in a.frames.split("-"))
    workers = a.workers or min(60, os.cpu_count() or 4)
    workers = min(workers, 60)
    print(f"rendering frames {f0}-{f1} with {workers} workers -> {a.out}")
    t0 = time.time(); blanks = []; done = 0
    with ProcessPoolExecutor(max_workers=workers) as ex:
        for f, st in ex.map(_job, [(f, a.out) for f in range(f0, f1 + 1)], chunksize=16):
            done += 1
            if st == "blank":
                blanks.append(f)
            if done % 500 == 0:
                print(f"  {done}/{f1 - f0 + 1}  ({time.time() - t0:.0f} s)")
    # empty frames: one transparent PNG, copied (hard-linked where possible) so the sequence has no gaps
    from PIL import Image
    blank = os.path.join(a.out, "_blank.png")
    Image.new("RGBA", (CFG["width"], CFG["height"]), (0, 0, 0, 0)).save(blank)
    for f in blanks:
        p = os.path.join(a.out, f"S06_overlay_{f:05d}.png")
        try:
            os.link(blank, p)
        except OSError:
            shutil.copyfile(blank, p)
    print(f"frames done in {time.time() - t0:.0f} s ({len(blanks)} empty)")
    if a.no_mov or (f0, f1) != (1, CFG["last_frame"]):
        return
    ff = shutil.which("ffmpeg")
    if not ff:
        print("ffmpeg not found: use the PNG sequence in", a.out, "(Resolve imports it with alpha), or install ffmpeg and run again.")
        return
    mov = os.path.join(HERE, "S06_overlay_2560x1440_24fps_ProRes4444.mov")
    cmd = [ff, "-y", "-framerate", str(FPS), "-start_number", "1", "-i", os.path.join(a.out, "S06_overlay_%05d.png"),
           "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0", "-alpha_bits", "16", mov]
    print(" ".join(cmd))
    subprocess.run(cmd, check=True)
    print("written", mov)


if __name__ == "__main__":
    main()
