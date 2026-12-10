"""Re-run a Sandbox 06 shot build and log every staged action (who does what, at which global frame)."""
import sys, json, functools
import os
_H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_H, "..", "characters")); sys.path.insert(0, os.path.join(_H, "..", "scenes"))
WORK = os.environ.get("S06_WORK", os.path.join(_H, "..", "..", "work"))
import build_film as BF
import s06_actors as Act
import s06_blocks as BK

LOG = []; CUR = {"n": 0}; REMOVED = []
def qn(fn):
    return getattr(fn, "__qualname__", None) if fn else None

_seq = Act.seq
def seq(model, tribe, wealth, steps, x, y, yaw, f0, f1, *a, **k):
    r = _seq(model, tribe, wealth, steps, x, y, yaw, f0, f1, *a, **k)
    loop = k.get("loop", a[1] if len(a) > 1 else True)
    LOG.append(dict(t="seq", n=CUR["n"], root=r[0].name, arm=r[1].name, model=str(model), tribe=str(tribe), wealth=str(wealth),
                    x=x, y=y, f0=f0, f1=f1, loop=bool(loop),
                    steps=[(int(s[0]) + f0 - 1, str(s[1]), qn(s[2]) if len(s) > 2 else None) for s in steps]))
    return r
Act.seq = seq

_pose = Act.pose
def pose(model, tribe, wealth, kind, x, y, yaw, f0, f1, *a, **k):
    r = _pose(model, tribe, wealth, kind, x, y, yaw, f0, f1, *a, **k)
    LOG.append(dict(t="pose", n=CUR["n"], root=r[0].name, kind=str(kind), f0=f0, f1=f1, x=x, y=y, extra=qn(k.get("extra"))))
    return r
Act.pose = pose

_walk = Act.walk
def walk(model, tribe, wealth, clip, path, f0, f1, *a, **k):
    r = _walk(model, tribe, wealth, clip, path, f0, f1, *a, **k)
    LOG.append(dict(t="walk", n=CUR["n"], root=r[0].name if r else None, clip=str(clip), f0=f0, f1=f1,
                    path=[tuple(map(float, p[:2])) for p in path],
                    sack=bool(k.get("sack")), basket=bool(k.get("basket")), upper=str(k.get("upper"))))
    return r
Act.walk = walk

_rm = Act.remove_actor
def remove_actor(root):
    REMOVED.append(root.name); return _rm(root)
Act.remove_actor = remove_actor

_ex = BK.exchange
def exchange(A, B, a, b_dir, f0, f1, seed, T1=40, gap=46, *x, **k):
    r = _ex(A, B, a, b_dir, f0, f1, seed, T1, gap, *x, **k)
    items = k.get("items") or (BK.GOODS[A[1]], BK.GOODS[B[1]])
    LOG.append(dict(t="exchange", n=CUR["n"], A=str(A), B=str(B), a=tuple(r[0]), b=tuple(r[1]), give=f0 + T1 - 1, pay=f0 + T1 + gap - 1,
                    items=[str(i) for i in items], f0=f0, f1=f1))
    return r
BK.exchange = exchange

# every module that took its own reference (P = Act.pose, from ... import seq) gets the logging version too
for orig, new in ((_seq, seq), (_pose, pose), (_walk, walk), (_rm, remove_actor), (_ex, exchange)):
    for m in [m for m in list(sys.modules.values()) if m is not sys.modules[__name__]]:
        for k, v in list(getattr(m, "__dict__", {}).items()):
            if v is orig:
                setattr(m, k, new)

for n, fn in list(BK.BLOCK_FN.items()):
    def wrap(f0, f1, _fn=fn, _n=n):
        CUR["n"] = _n
        spec = _fn(f0, f1)
        LOG.append(dict(t="block", n=_n, f0=f0, f1=f1, cams=len(spec["cams"])))
        return spec
    BK.BLOCK_FN[n] = wrap

fid = int(sys.argv[sys.argv.index("--") + 1])
for line in BF.build(fid, os.path.join(WORK, "cap")):
    print("REPORT", line)
json.dump(dict(log=LOG, removed=REMOVED), open(os.path.join(WORK, "cap", f"log_{fid:02d}.json"), "w"))
print("LOGGED", len(LOG))
