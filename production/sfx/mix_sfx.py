"""Sandbox 06 - character sound mixer.
Reads cues.json (every sound, frame-accurate to the 13 Blender shot files) and the sound library in sounds/,
writes 48 kHz / 24-bit stereo WAV stems + a full mix, frame 1 = 0 s = first frame of the VO.

    python mix_sfx.py                    full length, all stems + mix
    python mix_sfx.py --from 2816 --to 3407 --vo FullVO.mp3     a preview of a frame range, with the VO under it

Your own sounds: put files in sounds_user/<slot>/ (wav/flac/ogg, any rate). A slot found there replaces the built-in one.
"""
import json, os, sys, argparse, glob, math
import numpy as np, soundfile as sf
from scipy.signal import resample_poly
HERE = os.path.dirname(os.path.abspath(__file__))
SR, FPS = 48000, 24
STEMS = ("steps", "foley", "voices", "crowd")


def load(p):
    x, sr = sf.read(p, always_2d=True); x = x.mean(1).astype(np.float64)
    if sr != SR:
        g = math.gcd(sr, SR); x = resample_poly(x, SR // g, sr // g)
    return x


class Library:
    def __init__(self):
        self.cache = {}

    def files(self, slot):
        if slot not in self.cache:
            fs = []
            for base in ("sounds_user", "sounds"):
                fs = sorted(f for e in ("wav", "flac", "ogg", "mp3") for f in glob.glob(os.path.join(HERE, base, slot, f"*.{e}")))
                if fs:
                    break
            if not fs:
                raise SystemExit(f"no sound for slot '{slot}' (sounds/{slot}/ is empty)")
            self.cache[slot] = [load(f) for f in fs]
        return self.cache[slot]


def place(buf, x, start, gain, pan):
    """constant-power pan into a stereo buffer"""
    if start >= buf.shape[0] or start + len(x) <= 0:
        return
    a = max(0, -start); x = x[a:]; s = start + a; n = min(len(x), buf.shape[0] - s)
    th = (pan + 1) * math.pi / 4
    buf[s:s + n, 0] += x[:n] * gain * math.cos(th)
    buf[s:s + n, 1] += x[:n] * gain * math.sin(th)


def rate_shift(x, r):
    if abs(r - 1) < 0.005:
        return x
    return resample_poly(x, 1000, int(round(1000 * r)))


def render_bed(lib, c, rng):
    """a continuous layer (crowd, buzz): its takes chained with crossfades, shaped by a per-frame gain/pan envelope"""
    f0, f1 = c["f0"], c["f1"]
    n = int((f1 - f0 + 1) / FPS * SR)
    takes = lib.files(c["slot"]); out = np.zeros(n); pos = 0; xf = int(0.5 * SR)
    while pos < n:
        t = takes[rng.integers(len(takes))]
        t = rate_shift(t, rng.uniform(0.96, 1.04)).copy()
        k = min(xf, len(t) // 3)
        t[:k] *= np.linspace(0, 1, k); t[-k:] *= np.linspace(1, 0, k)
        m = min(len(t), n - pos); out[pos:pos + m] += t[:m]
        pos += max(1, len(t) - k)
    fr = np.arange(n) / SR * FPS
    kf = np.array(c["env_f"], float) - f0
    g = np.interp(fr, kf, 10 ** (np.array(c["env_db"], float) / 20))
    p = np.interp(fr, kf, np.array(c["env_pan"], float))
    th = (p + 1) * math.pi / 4
    return np.stack([out * g * np.cos(th), out * g * np.sin(th)], 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cues", default=os.path.join(HERE, "cues.json"))
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--from", dest="ff", type=int, default=None)
    ap.add_argument("--to", dest="ft", type=int, default=None)
    ap.add_argument("--vo", default=None, help="VO file to put under a preview mix")
    ap.add_argument("--master", type=float, default=0.0, help="master gain in dB")
    a = ap.parse_args()
    D = json.load(open(a.cues))
    last = D["last_frame"]
    ff = a.ff or 1; ft = a.ft or last
    n = int((ft - ff + 1) / FPS * SR) + SR * 4
    t0 = (ff - 1) / FPS
    stems = {s: np.zeros((n, 2)) for s in STEMS}
    lib = Library(); rng = np.random.default_rng(6)
    cnt = 0
    for c in D["cues"]:
        if c.get("type") == "bed":
            if c["f1"] < ff or c["f0"] > ft:
                continue
            y = render_bed(lib, c, np.random.default_rng(c.get("seed", 0)))
            s = int(((c["f0"] - 1) / FPS - t0) * SR)
            a0 = max(0, -s); y = y[a0:]; s += a0; m = min(len(y), n - s)
            if m > 0:
                stems[c["stem"]][s:s + m] += y[:m]
            cnt += 1
            continue
        f = c["f"]
        if f < ff - 48 or f > ft:
            continue
        takes = lib.files(c["slot"])
        r = np.random.default_rng(c.get("seed", 0))
        x = takes[c.get("take", int(r.integers(len(takes)))) % len(takes)]
        x = rate_shift(x, c.get("rate", 1.0))
        s = int(((f - 1) / FPS + c.get("dt", 0.0) - t0) * SR)
        place(stems[c["stem"]], x, s, 10 ** ((c["db"] + a.master) / 20), c.get("pan", 0.0))
        cnt += 1
    os.makedirs(a.out, exist_ok=True)
    tag = "" if (ff, ft) == (1, last) else f"_{ff:05d}-{ft:05d}"
    L = int((ft - ff + 1) / FPS * SR)
    mix = sum(stems.values())[:L]
    peak = np.abs(mix).max()
    lim = 1.0 if peak < 0.89 else 0.89 / peak           # keep 1 dB headroom
    for s in STEMS:
        sf.write(os.path.join(a.out, f"S06_sfx_{s}{tag}.wav"), (stems[s][:L] * lim).astype(np.float32), SR, subtype="PCM_24")
    sf.write(os.path.join(a.out, f"S06_sfx_mix{tag}.wav"), (mix * lim).astype(np.float32), SR, subtype="PCM_24")
    print(f"{cnt} cues, frames {ff}-{ft} ({L / SR:.1f} s), peak {20 * math.log10(max(peak, 1e-9)):.1f} dBFS"
          + (f", scaled {20 * math.log10(lim):.1f} dB" if lim < 1 else ""))
    if a.vo:
        v = load(a.vo)[int(t0 * SR):int(t0 * SR) + L]
        pv = np.zeros((L, 2)); pv[:len(v)] = v[:, None]
        pm = pv + mix * lim
        pm /= max(1.0, np.abs(pm).max() / 0.95)
        sf.write(os.path.join(a.out, f"S06_preview_vo+sfx{tag}.wav"), pm.astype(np.float32), SR, subtype="PCM_24")
        print("preview with VO written")


if __name__ == "__main__":
    main()
