"""Build the Sandbox 06 character-sound library: CC0 recordings (Kenney, Lavender CC0 packs, Warfork CC0) cut,
resampled to 48 kHz mono and peak-levelled, plus a few sounds synthesised here (fly buzz, hums, yawn, sighs, crowds)."""
import numpy as np, soundfile as sf, glob, os, shutil
from scipy.signal import resample_poly, butter, sosfilt, lfilter
SR = 48000
SRC = os.environ.get("S06_SFX_SRC", os.path.join(os.path.dirname(os.path.abspath(__file__)), "_sources"))
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sounds")
K = f"{SRC}/ken/kenney_impactsounds/Audio"; R = f"{SRC}/ken/kenney_rpgaudio/Audio"; C = f"{SRC}/ken/kenney_casinoaudio/Audio"
L = f"{SRC}/lib/sounds/lavender-cc0-sounds"; CR = f"{L}/80-CC0-creature-SFX"; CR2 = f"{L}/80-CC0-creature-sfx-2"
WF = f"{L}/warfork-cc0/sounds/players"; RPG = f"{L}/80-CC0-RPG-SFX"; S100 = f"{L}/100-CC0-SFX"; S200 = f"{L}/100-cc0-sfx-2"
rng = np.random.default_rng(6)


def load(p):
    x, sr = sf.read(p, always_2d=True); x = x.mean(1)
    if sr != SR:
        from math import gcd
        g = gcd(sr, SR); x = resample_poly(x, SR // g, sr // g)
    return x


def trim(x, thr=0.02, pad=0.01):
    a = np.abs(x); m = a.max() or 1; idx = np.where(a > thr * m)[0]
    if not len(idx): return x
    i0 = max(0, idx[0] - int(pad * SR)); i1 = min(len(x), idx[-1] + int(0.06 * SR))
    y = x[i0:i1].copy(); n = min(len(y), int(0.01 * SR)); y[-n:] *= np.linspace(1, 0, n)
    return y


def level(x, peak_db=-1.0):
    m = np.abs(x).max() or 1
    return x / m * 10 ** (peak_db / 20)


def save(slot, i, x, peak=-1.0):
    d = os.path.join(OUT, slot); os.makedirs(d, exist_ok=True)
    sf.write(os.path.join(d, f"{i:02d}.wav"), level(x, peak).astype(np.float32), SR, subtype="PCM_24")


def take(slot, files, peak=-1.0, rate=1.0, lp=None, hp=None):
    for i, p in enumerate(files):
        x = trim(load(p))
        if rate != 1.0:
            x = resample_poly(x, 100, int(round(100 * rate)))
        if lp: x = sosfilt(butter(2, lp, "low", fs=SR, output="sos"), x)
        if hp: x = sosfilt(butter(2, hp, "high", fs=SR, output="sos"), x)
        save(slot, i, x, peak)


def lp(x, f, o=2): return sosfilt(butter(o, f, "low", fs=SR, output="sos"), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, "high", fs=SR, output="sos"), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], "band", fs=SR, output="sos"), x)
def env(n, a, r):
    e = np.ones(n); na, nr = int(a * SR), int(r * SR)
    e[:na] = np.linspace(0, 1, na) ** 1.5; e[-nr:] *= np.linspace(1, 0, nr) ** 2; return e


def glottal(f0, n, jitter=0.01):
    """voiced source: band-limited pulse train following an f0 contour (array, Hz)"""
    f = f0 * (1 + jitter * rng.standard_normal(n).cumsum() / np.sqrt(np.arange(1, n + 1)))
    ph = np.cumsum(f / SR) % 1.0
    src = np.where(ph < 0.6, np.sin(np.pi * ph / 0.6) ** 2, 0.0)       # Rosenberg-like open phase
    src = np.diff(src, prepend=0)                                      # flow derivative
    return src


def formant(x, freqs, bws, gains=None):
    y = np.zeros_like(x)
    for k, (f, b) in enumerate(zip(freqs, bws)):
        r = np.exp(-np.pi * b / SR); th = 2 * np.pi * f / SR
        a = [1, -2 * r * np.cos(th), r * r]
        y += (gains[k] if gains else 1.0) * lfilter([1 - r], a, x)
    return y


def formant_tv(x, F, B, G):
    """time-varying formants: F/B/G are (n, k) arrays; processed in 10 ms blocks"""
    n = len(x); blk = int(0.01 * SR); y = np.zeros(n); zi = [np.zeros(2) for _ in range(F.shape[1])]
    for s in range(0, n, blk):
        seg = x[s:s + blk]; out = np.zeros(len(seg))
        for k in range(F.shape[1]):
            f, b, g = F[s, k], B[s, k], G[s, k]
            r = np.exp(-np.pi * b / SR); th = 2 * np.pi * f / SR
            o, zi[k] = lfilter([1 - r], [1, -2 * r * np.cos(th), r * r], seg, zi=zi[k]); out += g * o
        y[s:s + blk] = out
    return y


def hum_no(f0=150, female=False):
    """closed-mouth 'mm-mm' (no): two short nasal hums, second one lower"""
    parts = []
    for k, (d, a, b) in enumerate(((0.22, 1.0, 1.08), (0.30, 1.0, 0.86))):
        n = int(d * SR); t = np.linspace(0, 1, n)
        f = f0 * (1.6 if female else 1.0) * (a + (b - a) * t)
        v = glottal(f, n) + 0.04 * rng.standard_normal(n)
        y = formant(v, [260, 1000, 2300], [60, 200, 300], [1.0, 0.08, 0.03])
        parts.append(y * env(n, 0.03, 0.08)); parts.append(np.zeros(int(0.07 * SR)))
    return np.concatenate(parts)


def hum_ok(f0=140, female=False):
    """'mm-hm' (yes / fine): low then rising"""
    parts = []
    for d, a, b in ((0.16, 1.0, 0.95), (0.26, 0.95, 1.25)):
        n = int(d * SR); t = np.linspace(0, 1, n); f = f0 * (1.6 if female else 1) * (a + (b - a) * t)
        y = formant(glottal(f, n) + 0.03 * rng.standard_normal(n), [270, 1000, 2300], [60, 200, 300], [1, 0.08, 0.03])
        parts += [y * env(n, 0.03, 0.07), np.zeros(int(0.06 * SR))]
    return np.concatenate(parts)


def vowel_track(n, seq):
    """seq of (time 0..1, F1, F2, F3) -> (n, 3) formant tracks"""
    t = np.linspace(0, 1, n); ts = [s[0] for s in seq]
    return np.stack([np.interp(t, ts, [s[k] for s in seq]) for k in (1, 2, 3)], 1)


def yawn(f0=170, female=False, dur=2.1):
    n = int(dur * SR); t = np.linspace(0, 1, n)
    mul = 1.7 if female else 1.0
    f = f0 * mul * np.interp(t, [0, 0.15, 0.55, 1], [0.9, 1.25, 0.95, 0.62])
    breath = hp(rng.standard_normal(n), 400) * 0.35
    src = glottal(f, n, 0.02) * np.interp(t, [0, 0.12, 0.25, 0.8, 1], [0, 0.6, 1, 0.7, 0]) + breath * np.interp(t, [0, 0.1, 0.5, 1], [1, 0.5, 0.4, 0.9])
    F = vowel_track(n, [(0, 400, 1000, 2400), (0.25, 800, 1250, 2500), (0.7, 700, 1100, 2450), (1, 450, 800, 2300)]) * (1.12 if female else 1)
    B = np.tile([90, 120, 180], (n, 1)).astype(float); G = np.tile([1.0, 0.5, 0.15], (n, 1))
    y = formant_tv(src, F, B, G)
    return y * env(n, 0.15, 0.35)


def sigh(f0=120, female=False, dur=1.1, voiced=0.35):
    """hungry, tired exhale"""
    n = int(dur * SR); t = np.linspace(0, 1, n)
    air = bp(rng.standard_normal(n), 300, 3500) * np.interp(t, [0, 0.1, 1], [0.2, 1, 0])
    f = f0 * (1.6 if female else 1) * np.interp(t, [0, 1], [1.05, 0.75])
    v = glottal(f, n, 0.02) * voiced * np.interp(t, [0, 0.1, 0.6, 1], [0, 1, 0.5, 0])
    y = formant(air + v, [550, 1100, 2500], [150, 200, 300], [1, 0.5, 0.2])
    return y * env(n, 0.06, 0.4)


def effort(f0=130, female=False):
    """short 'hnn' of effort (standing up, lifting)"""
    n = int(0.28 * SR); t = np.linspace(0, 1, n)
    f = f0 * (1.6 if female else 1) * np.interp(t, [0, 1], [1.1, 0.95])
    y = formant(glottal(f, n, 0.03) + 0.2 * rng.standard_normal(n), [450, 1300, 2500], [120, 200, 300], [1, 0.3, 0.1])
    return y * env(n, 0.02, 0.12)


def snore(dur=2.6):
    """inhale rattle + soft exhale"""
    n1 = int(dur * 0.55 * SR); n2 = int(dur * 0.45 * SR)
    t1 = np.linspace(0, 1, n1)
    am = 0.5 + 0.5 * np.sin(2 * np.pi * 32 * t1 * dur * 0.55) ** 2      # palate flutter ~32 Hz
    ins = lp(rng.standard_normal(n1), 900) * am * np.sin(np.pi * t1) ** 1.3
    ins = formant(ins, [300, 800], [80, 200], [1, 0.4])
    t2 = np.linspace(0, 1, n2)
    exh = bp(rng.standard_normal(n2), 200, 1500) * np.sin(np.pi * t2) ** 2 * 0.35
    return np.concatenate([ins, exh])


def fly(dur=3.0, seed=0):
    r = np.random.default_rng(seed); n = int(dur * SR); t = np.arange(n) / SR
    f = 205 + 25 * np.sin(2 * np.pi * 0.7 * t + r.uniform(0, 6)) + 12 * np.sin(2 * np.pi * 5.3 * t)
    ph = np.cumsum(f / SR); saw = 2 * (ph % 1) - 1
    y = bp(saw + 0.1 * r.standard_normal(n), 180, 4000)
    am = 0.55 + 0.45 * np.sin(2 * np.pi * (0.35 + 0.2 * r.random()) * t + r.uniform(0, 6)) ** 2   # passes close and away
    return y * am * env(n, 0.3, 0.4)


def swish(dur=0.22):
    n = int(dur * SR); t = np.linspace(0, 1, n)
    y = rng.standard_normal(n); out = np.zeros(n)
    for s in range(0, n, 240):                       # sweeping band-pass
        fc = 600 + 2600 * np.sin(np.pi * t[s]) ; seg = y[s:s + 240]
        out[s:s + 240] = bp(seg, fc * 0.6, min(fc * 1.6, 20000))
    return out * np.sin(np.pi * t) ** 2


def crowd(voices, dur, kind, seed):
    """a crowd made of many single voices (Warfork CC0 player sounds + synthetic shouts), staggered and spread"""
    r = np.random.default_rng(seed); n = int(dur * SR); y = np.zeros(n)
    dens = {"angry": 9.0, "cheer": 11.0, "murmur": 7.0, "groan": 5.0}[kind]
    count = int(dens * dur)
    for _ in range(count):
        v = voices[r.integers(len(voices))]
        rate = r.uniform(0.82, 1.12) if kind != "murmur" else r.uniform(0.9, 1.05)
        v = resample_poly(v, 100, int(100 * rate)).copy()
        nf = min(len(v) // 3, int(0.012 * SR)); v[:nf] *= np.linspace(0, 1, nf); v[-nf:] *= np.linspace(1, 0, nf)
        st = r.integers(0, max(1, n - len(v)))
        g = r.uniform(0.25, 1.0) * (0.5 if kind == "murmur" else 1.0)
        y[st:st + len(v)] += v[:n - st] * g
    body = lp(y, 3200 if kind != "murmur" else 1800)
    if kind in ("angry", "cheer"):
        body += 0.25 * lp(bp(rng.standard_normal(n), 300, 2500), 2000) * np.convolve(np.abs(y), np.ones(4800) / 4800, "same") * 6
    return body * env(n, 0.4, 0.6)


def babble_voice(f0, female, dur, seed):
    """unintelligible chatter syllables (murmur in a crowd), formant-synthesised"""
    r = np.random.default_rng(seed); n = int(dur * SR)
    V = [(730, 1090, 2440), (270, 2290, 3010), (530, 1840, 2480), (570, 840, 2410), (300, 870, 2240), (660, 1720, 2410)]
    seq = []; t = 0
    while t < 1:
        v = V[r.integers(len(V))]; seq.append((t, *v)); t += r.uniform(0.07, 0.16) / dur
    seq.append((1, *seq[-1][1:]))
    F = vowel_track(n, seq) * (1.15 if female else 1); B = np.tile([90, 120, 180], (n, 1)).astype(float); G = np.tile([1, 0.6, 0.2], (n, 1))
    tt = np.linspace(0, 1, n)
    f = f0 * (1.7 if female else 1) * (1 + 0.12 * np.sin(2 * np.pi * r.uniform(1, 3) * tt * dur))
    syl = 0.5 + 0.5 * np.sin(2 * np.pi * r.uniform(4, 6) * tt * dur) ** 2
    return formant_tv(glottal(f, n, 0.02) * syl, F, B, G) * env(n, 0.05, 0.1)


def shout_voice(f0, female, seed, word="hey"):
    r = np.random.default_rng(seed); d = r.uniform(0.35, 0.6); n = int(d * SR); t = np.linspace(0, 1, n)
    f = f0 * (1.7 if female else 1) * np.interp(t, [0, 0.3, 1], [1.2, 1.45, 1.0]) * r.uniform(0.9, 1.15)
    seqs = {"hey": [(0, 600, 1700, 2500), (0.5, 560, 1900, 2550), (1, 330, 2200, 2900)],
            "yeah": [(0, 300, 2200, 2900), (0.3, 690, 1650, 2500), (1, 700, 1200, 2450)],
            "oh": [(0, 650, 1100, 2400), (1, 450, 800, 2350)]}
    F = vowel_track(n, seqs[word]) * (1.15 if female else 1); B = np.tile([110, 140, 200], (n, 1)).astype(float); G = np.tile([1, 0.7, 0.3], (n, 1))
    src = glottal(f, n, 0.03) + 0.15 * hp(r.standard_normal(n), 800)
    return formant_tv(src, F, B, G) * env(n, 0.03, 0.18)


if __name__ == "__main__":
    shutil.rmtree(OUT, ignore_errors=True)
    G = lambda pat: sorted(glob.glob(pat))
    # ---------------- foley (recordings)
    take("step_grass", G(f"{K}/footstep_grass_*.ogg"), -4)
    take("step_wood", G(f"{K}/footstep_wood_*.ogg"), -4)
    take("step_sand", G(f"{K}/footstep_snow_*.ogg"), -6, rate=1.15, lp=5000)
    take("step_run", G(f"{R}/footstep0*.ogg"), -2)
    take("cloth", G(f"{R}/cloth*.ogg") + G(f"{R}/clothBelt*.ogg"), -3)
    take("sit_thud", G(f"{K}/impactSoft_medium_*.ogg"), -3)
    take("body_fall", G(f"{K}/impactSoft_heavy_*.ogg"), -1)
    take("hand_fish", [f"{CR2}/slime_0{i}.ogg" for i in (1, 2, 3, 4)], -4, lp=7000)
    take("hand_fruit", G(f"{K}/impactGeneric_light_*.ogg"), -6, rate=0.8, lp=4000)
    take("hand_sack", [f"{R}/handleSmallLeather.ogg", f"{R}/handleSmallLeather2.ogg", f"{R}/dropLeather.ogg"], -3)
    take("sack_drop", [f"{R}/dropLeather.ogg"] + G(f"{K}/impactSoft_medium_00[0-2].ogg"), -2)
    take("shell_click", G(f"{C}/chipsHandle*.ogg") + G(f"{C}/dieGrab*.ogg"), -6, rate=1.1)
    take("shell_string", G(f"{C}/chipsCollide*.ogg") + G(f"{C}/chipsStack*.ogg"), -8)
    take("shells_pour", G(f"{C}/dieShuffle*.ogg"), -6)
    take("bite", G(f"{CR}/eat_0*.ogg"), -5)
    take("splash", G(f"{S100}/splash_0*.ogg"), -3)
    take("torch_whoosh", G(f"{RPG}/spell_fire_0*.ogg"), -8, lp=6000)
    take("wood_bang", G(f"{K}/impactWood_heavy_*.ogg") + G(f"{K}/impactPlank_medium_*.ogg"), -1)
    take("wood_knock", G(f"{K}/impactWood_medium_*.ogg"), -3)
    take("slap", G(f"{K}/impactPunch_medium_*.ogg"), -6, rate=0.9, lp=6000)
    take("gasp", [f"{WF}/male/gasp.ogg", f"{WF}/female/gasp.ogg"], -3)
    take("laugh", G(f"{CR2}/human_0*.ogg")[:4], -6)
    # ---------------- synthesised character voices
    for i in range(6): save("hum_no", i, hum_no(rng.uniform(110, 150), i % 2 == 1), -6)
    for i in range(4): save("hum_ok", i, hum_ok(rng.uniform(110, 150), i % 2 == 1), -6)
    for i in range(4): save("yawn", i, yawn(rng.uniform(150, 190), i == 3, rng.uniform(1.8, 2.4)), -3)
    for i in range(6): save("sigh", i, sigh(rng.uniform(105, 135), i % 2 == 1, rng.uniform(0.9, 1.4)), -4)
    for i in range(6): save("effort", i, effort(rng.uniform(110, 150), i % 2 == 1), -5)
    for i in range(3): save("snore", i, snore(rng.uniform(2.3, 3.0)), -6)
    for i in range(3): save("fly", i, fly(3.0, i), -10)
    for i in range(5): save("swish", i, swish(rng.uniform(0.16, 0.26)), -4)
    # crowds: real CC0 voices + synthetic shouts/babble mixed
    real = [trim(load(p)) for p in G(f"{WF}/male/*.ogg") + G(f"{WF}/female/*.ogg") if "death" not in p and "drown" not in p]
    shouts = [shout_voice(rng.uniform(110, 160), k % 3 == 0, k, ["hey", "yeah", "oh"][k % 3]) for k in range(40)]
    babble = [babble_voice(rng.uniform(100, 150), k % 2 == 1, rng.uniform(0.8, 2.0), 100 + k) for k in range(30)]
    for i in range(3): save("crowd_angry", i, crowd(shouts + real, 6.0, "angry", 10 + i), -3)
    for i in range(2): save("crowd_cheer", i, crowd([s for s in shouts if True] + real[:6], 5.0, "cheer", 20 + i), -3)
    for i in range(3): save("crowd_murmur", i, crowd(babble, 8.0, "murmur", 30 + i), -6)
    for i in range(2): save("crowd_groan", i, crowd([sigh(rng.uniform(100, 140), k % 2 == 1, 1.0, 0.7) for k in range(12)], 4.0, "groan", 40 + i), -4)
    for i in range(4): save("shout_hey", i, shout_voice(rng.uniform(120, 150), i % 2 == 1, 200 + i, "hey"), -2)
    for d in sorted(os.listdir(OUT)):
        print(d, len(os.listdir(os.path.join(OUT, d))))
