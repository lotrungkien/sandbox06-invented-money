"""Build one Sandbox 06 shot file.
python build_film.py --file 1 --out DIR [--quick]
Each file covers a run of VO blocks, in global frames (24 fps, frame 1 = start of the VO), with the VO slice in the sequencer.
"""
import bpy, sys, os, math, argparse, subprocess, time
from mathutils import Vector
import os as _os
_H = _os.path.dirname(_os.path.abspath(__file__))
sys.path.insert(0, _os.path.join(_H, "..", "characters")); sys.path.insert(0, _H)
import s06_world as W
import s06_actors as Act
import s06_film as FM

FILES = {
    1: ("01_hook_rules", range(1, 7)),
    2: ("02_no_money", range(7, 10)),
    3: ("03_moss", range(10, 14)),
    4: ("04_ash_shell", range(14, 17)),
    5: ("05_money_born", range(17, 22)),
    6: ("06_cowries_pileup", range(22, 25)),
    7: ("07_rich_poor", range(25, 30)),
    8: ("08_theft_guards", range(30, 34)),
    9: ("09_first_revolt", range(34, 41)),
    10: ("10_oakes_marlin", range(41, 49)),
    11: ("11_the_shock", range(49, 53)),
    12: ("12_the_answer", range(53, 62)),
    13: ("13_ending", range(62, 65)),
}
# the narration (not in the repo): set S06_VO or put it at assets/FullVO.mp3
VO_MP3 = _os.environ.get("S06_VO", _os.path.join(_H, "..", "..", "assets", "FullVO.mp3"))


def village_fires(rig, out):
    for o in out["flames"]:
        if o.name.startswith("firepit"):
            rig.flames.append(W.place(W.flame_mesh(1), o.location + Vector((0, 0, 0.1)), coll=Act.COLL, name="flame_pit", scale=1.3))
            l = W.point_light(o.location + Vector((0, 0, 1.0)), 0, (1.0, 0.5, 0.2), radius=0.4, name="fire_light")
            rig.night_lights.append((l, 450))
        elif o.name.startswith("torchpost"):
            rig.flames.append(W.place(W.flame_mesh(2), o.location + Vector((0, 0, 2.4)), coll=Act.COLL, name="flame_post", scale=0.6))
            l = W.point_light(o.location + Vector((0, 0, 2.8)), 0, (1.0, 0.55, 0.22), radius=0.2, name="post_light", shadow=False)
            rig.night_lights.append((l, 140))


def build(fid, outdir, samples=64, res=(2560, 1440)):
    t0 = time.time()
    name, blocks = FILES[fid]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    Act.COLL = sc.collection; Act.ALL.clear(); FM.CAMS.clear()
    out = W.build_world(Act.COLL)
    W.setup_render(res=res, fps=24, samples=samples); W.compositor()
    rig = FM.Light()
    village_fires(rig, out)
    Act.FIRES[:] = [(o.location.x, o.location.y, 1.1) for o in out["flames"] if o.name.startswith("firepit")]
    Act.STOPS.clear()
    bpy.context.view_layer.update()      # world matrices of every house are valid before staging uses them
    import s06_blocks as BK
    first = last = None
    report = []
    for n in blocks:
        a, b = FM.block_range(n)
        f0, f1 = FM.fr(a), FM.fr(b) - 1
        first = f0 if first is None else first; last = f1
        spec = BK.BLOCK_FN[n](f0, f1)
        setups = spec["cams"]
        cuts = FM.block_cuts(n, want=len(setups))
        kind, side = spec["light"]
        s0 = setups[0]
        az = FM.key_az(s0["pos"], s0["tgt"], side) if kind != "night" else 210.0
        pick = [min(len(setups) - 1, i * len(setups) // len(cuts)) if len(cuts) >= len(setups) else round(i * (len(setups) - 1) / max(1, len(cuts) - 1))
                for i in range(len(cuts))]
        # a setup that covers several cuts in a row is ONE camera running through them (no restart = no jump cut)
        runs = []
        for i, (ca, cb) in enumerate(cuts):
            if runs and runs[-1][0] == pick[i]:
                runs[-1][2] = cb
            else:
                runs.append([pick[i], ca, cb])
        for j, (si, ca, cb) in enumerate(runs):
            s = setups[si]
            FM.camera(f"B{n:02d}_{j + 1:02d}", ca, cb + 1, s["pos"], s["tgt"], s["lens"], s["f"], s["mv"], hand=0.0 if s["f"] is None and s["lens"] <= 30 and s["pos"][2] > 15 else 1.0)
        for i, (ca, cb) in enumerate(cuts):
            s = setups[pick[i]]
            k = kind
            if "light2" in spec and ca >= spec["light2"][0]:
                k = spec["light2"][1]
            az_ = az if k == kind else FM.key_az(s["pos"], s["tgt"], spec["light2"][2])
            rig.key(ca, k, az_)
        report.append(f"VO{n:02d}: frames {f0}-{f1} ({(f1 - f0 + 1) / 24:.1f} s), {len(cuts)} shots, {kind}")
    Act.key_visibility()
    rig.finish()
    sc.render.fps, sc.render.fps_base = 24, 1.0   # FBX clip imports reset the scene to the clip's rate
    sc.frame_start, sc.frame_end = first, last
    sc.frame_set(first)
    # VO slice in the sequencer, at its global frame
    os.makedirs(outdir, exist_ok=True)
    wav = os.path.join(outdir, f"_vo_{fid:02d}.wav")
    ta, tb = (first - 1) / 24.0, last / 24.0
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{ta:.3f}", "-to", f"{tb:.3f}", "-i", VO_MP3, "-ac", "1", "-ar", "48000", wav], check=True)
    sc.sequence_editor_create()
    se = sc.sequence_editor
    strips = se.strips if hasattr(se, "strips") else se.sequences
    snd = strips.new_sound("VO", wav, 1, first)
    snd.sound.pack()
    sc.render.filepath = "//frames/S06_"
    sc.render.use_overwrite = False
    blend = os.path.join(outdir, f"S06_{name}.blend")
    assert sc.render.fps == 24 and snd.frame_final_end <= last + 2, (sc.render.fps, snd.frame_final_end, last)
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    os.remove(wav)
    report += Act.REPORT
    report.append(f"saved {blend}  frames {first}-{last}  cameras {len(FM.CAMS)}  objects {len(bpy.data.objects)}  {time.time() - t0:.0f}s")
    return report


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser(); ap.add_argument("--file", type=int); ap.add_argument("--out", default=_os.path.join(_H, "..", "..", "out"))
    a = ap.parse_args(argv)
    for line in build(a.file, a.out):
        print("REPORT", line)
