"""Reusable overlay parts. Each part returns an Element: a time window plus a draw(cv, t) function.
Times are seconds on the VO timeline (frame f  <->  t = (f - 1) / 24)."""
import math
import random
from ovl_draw import *

M = 110                     # safe margin (px)


class Element:
    def __init__(self, t0, t1, fn, fin=0.35, fout=0.35, slide=(0, 24)):
        self.t0, self.t1, self.fn, self.fin, self.fout, self.slide = t0, t1, fn, fin, fout, slide

    def active(self, t):
        return self.t0 <= t <= self.t1

    def draw(self, cv, t):
        a_in = ease_out(ramp(t, self.t0, self.fin)); a_out = 1 - ease_in_out(ramp(t, self.t1 - self.fout, self.fout))
        cv.alpha = a_in * a_out
        cv.dx = self.slide[0] * (1 - a_in); cv.dy = self.slide[1] * (1 - a_in)
        self.fn(cv, t)
        cv.alpha, cv.dx, cv.dy = 1.0, 0.0, 0.0


def fmt(v, dec=0):
    return f"{v:,.{dec}f}"


def appear(t, t0, d=0.35):
    return ease_out(ramp(t, t0, d))


# ---------------------------------------------------------------- simple text parts
def title_card(t0, t1, line1, line2):
    """the video title in the 1-second breath after the hook"""
    def fn(cv, t):
        k = appear(t, t0, 0.25)
        cv.text(W / 2, H / 2 - 40, line1, "num", 120, INK, k, "ms", track=2)
        cv.text(W / 2, H / 2 + 70, line2, "num", 92, AMBER, appear(t, t0 + 0.2, 0.25), "ms", track=2)
    return Element(t0, t1, fn, 0.2, 0.25, (0, 0))


def chapter(t0, t1, big, small=None, color=AMBER):
    """GENERATION 0 / GEN 218 · DAY 36 - top centre"""
    def fn(cv, t):
        w = max(cv.text_size(big, "num", 92)[0], cv.text_size(small or "", "semi", 34)[0]) + 120
        h = 150 if small else 120
        cv.panel(W / 2 - w / 2, 90, w, h, 0.78)
        cv.rect(W / 2 - 50, 90, 100, 6, color, 1.0, 3)
        cv.text(W / 2, 90 + 98, big, "num", 92, INK, 1.0, "ms", track=4)
        if small:
            cv.text(W / 2, 90 + 136, small, "semi", 34, MUTED, appear(t, t0 + 0.25), "ms")
    return Element(t0, t1, fn, 0.3, 0.35, (0, -20))


def tag(t0, t1, head, body, color=AMBER, slot=0):
    """ADDED: theft - top-left pill, stackable"""
    def fn(cv, t):
        y = M + slot * 92
        w = cv.text_size(head, "bold", 30)[0] + cv.text_size(body, "semi", 38)[0] + 90
        cv.panel(M, y, w, 74, 0.80, 18, edge=color)
        x = M + 34
        x += cv.text(x, y + 50, head, "bold", 30, color, 1.0, "ls") + 18
        cv.text(x, y + 51, body, "semi", 38, INK, 1.0, "ls")
    return Element(t0, t1, fn, 0.3, 0.3, (-30, 0))


def name_tag(t0, t1, name, role, color):
    """documentary name strap, lower left"""
    def fn(cv, t):
        y = H - M - 128
        w = max(cv.text_size(name, "num", 70)[0], cv.text_size(role, "semi", 32)[0]) + 90
        cv.panel(M, y, w, 128, 0.80, 20, edge=color)
        cv.text(M + 36, y + 78, name, "num", 70, INK, 1.0, "ls", track=3)
        cv.text(M + 38, y + 112, role, "semi", 32, color, appear(t, t0 + 0.2), "ls")
    return Element(t0, t1, fn, 0.3, 0.35, (-30, 0))


def term(t0, t1, word, cite=None, t_cite=None, color=MINT):
    """a named concept, lower third"""
    def fn(cv, t):
        y = H - M - 150
        w = max(cv.text_size(word, "num", 82)[0], cv.text_size(cite or "", "semi", 32)[0]) + 100
        cv.panel(M, y, w, 150, 0.80, 20, edge=color)
        cv.text(M + 40, y + 92, word, "num", 82, INK, 1.0, "ls", track=2)
        if cite:
            cv.text(M + 42, y + 132, cite, "med", 32, color, appear(t, t_cite or t0 + 0.3), "ls")
    return Element(t0, t1, fn, 0.3, 0.35, (-30, 0))


def stats(t0, t1, rows, corner="bl", width=None):
    """a panel of numbers. rows: dicts(t, big, small, color, count=(a, b, dur), dec, prefix, suffix)"""
    def fn(cv, t):
        rh = 118
        w = width or 640
        h = 40 + rh * len(rows)
        x = M if corner[1] == "l" else W - M - w
        y = H - M - h if corner[0] == "b" else M
        cv.panel(x, y, w, h, 0.80)
        for i, r in enumerate(rows):
            k = appear(t, r["t"], 0.3)
            if k <= 0:
                continue
            yy = y + 30 + i * rh
            c = r.get("color", AMBER)
            if "count" in r:
                a, b, dur = r["count"]
                v = lerp(a, b, ease_out(ramp(t, r["t"], dur)))
                big = r.get("prefix", "") + fmt(v, r.get("dec", 0)) + r.get("suffix", "")
            else:
                big = r["big"]
            cv.alpha *= k
            if r.get("icon"):
                icon(cv, r["icon"], x + 72, yy + 50, 62, 1.0)
                bx = x + 128
            else:
                bx = x + 40
            bw = cv.text(bx, yy + 74, big, "num", 74, c, 1.0, "ls", track=1)
            cv.text(bx + bw + 22, yy + 72, r["small"], "semi", 34, INK, 1.0, "ls")
            cv.alpha /= max(k, 1e-6)
    return Element(t0, t1, fn, 0.3, 0.35, (-30 if corner[1] == "l" else 30, 0))


def big_number(t0, t1, text, sub=None, color=AMBER):
    """one huge number in the middle (e.g. '5')"""
    def fn(cv, t):
        s = 0.85 + 0.15 * back_out(ramp(t, t0, 0.35))
        cv.text(W / 2, H / 2 + 120, text, "num", 300 * s, color, 1.0, "ms")
        if sub:
            cv.text(W / 2, H / 2 + 190, sub, "semi", 44, INK, appear(t, t0 + 0.3), "ms")
    return Element(t0, t1, fn, 0.2, 0.35, (0, 0))


# ---------------------------------------------------------------- VO02 / VO08: the triangle of wants
def triangle(t0, t1, t_nodes, t_arrows, broken=None):
    """three villages; arrow = 'this food goes to the village that eats it'.
    broken: time from which every pair tries to swap and fails (VO08)"""
    cx, cy, R = W - M - 360, M + 400, 235
    pos = {"fishers": (cx, cy - R), "foresters": (cx + R * 0.87, cy + R * 0.5), "gardeners": (cx - R * 0.87, cy + R * 0.5)}
    makes = {"fishers": "fish", "gardeners": "fruit", "foresters": "grain"}
    eats = {"fishers": "fruit", "gardeners": "grain", "foresters": "fish"}
    flows = [("fishers", "foresters"), ("foresters", "gardeners"), ("gardeners", "fishers")]   # who makes -> who eats it

    def fn(cv, t):
        cv.panel(cx - 360, cy - R - 240, 720, 2 * R + 370, 0.80)
        cv.text(cx - 320, cy - R - 186, "WHO EATS WHAT", "bold", 28, MUTED, 1.0, "ls", track=4)
        for (a, b), ta in zip(flows, t_arrows):
            k = ease_in_out(ramp(t, ta, 0.6))
            if k <= 0:
                continue
            (x1, y1), (x2, y2) = pos[a], pos[b]
            dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
            col = {"fish": FISH, "fruit": FRUIT, "grain": GRAIN}[makes[a]]
            cv.arrow(x1 + ux * 88, y1 + uy * 88, x2 - ux * 96, y2 - uy * 96, col, 7, 26, 1.0, k)
            mx, my = (x1 + x2) / 2 + uy * 44, (y1 + y2) / 2 - ux * 44
            icon(cv, makes[a], mx, my, 50, k)
        for v, tv in zip(("fishers", "gardeners", "foresters"), t_nodes):
            k = back_out(ramp(t, tv, 0.4))
            if k <= 0:
                continue
            x, y = pos[v]
            cv.circle(x, y, 74 * k, VILLAGE[v], 1.0)
            icon(cv, makes[v], x, y - 8, 64 * k, 1.0, NAVY)
            ly = y + 112 if y > cy else y - 132
            cv.text(x, ly, v.upper(), "bold", 30, VILLAGE[v], appear(t, tv + 0.1), "ms", track=3)
            cv.text(x, ly + 36, f"make {makes[v]} · eat {eats[v]}", "med", 26, INK, appear(t, tv + 0.2), "ms")
        if broken and t >= broken:
            # every possible one-to-one swap fails: a red cross on each arrow
            for i, (a, b) in enumerate(flows):
                k = back_out(ramp(t, broken + 0.35 * i, 0.35))
                if k <= 0:
                    continue
                (x1, y1), (x2, y2) = pos[a], pos[b]
                mx, my = (x1 + x2) / 2, (y1 + y2) / 2
                cv.circle(mx, my, 30 * k, RED, 1.0)
                s = 15 * k
                cv.line(mx - s, my - s, mx + s, my + s, INK, 6)
                cv.line(mx - s, my + s, mx + s, my - s, INK, 6)
            cv.text(cx, cy + R + 108, "no two villages want each other's food", "semi", 28, RED, appear(t, broken + 1.0), "ms")
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- VO03 / VO57 / VO59: how fast things spoil
def spoil_row(t0, t1, items, title="HOW FAST IT SPOILS", corner="bl"):
    """items: dicts(icon, name, life, t, keep(0..1 left after the shown span), swap=(t, life2, keep2))"""
    def fn(cv, t):
        n = len(items); cw = 250; w = n * cw + 60; h = 320
        x = M if corner[1] == "l" else W - M - w
        y = H - M - h if corner[0] == "b" else M
        cv.panel(x, y, w, h, 0.80)
        cv.text(x + 40, y + 52, title, "bold", 28, MUTED, 1.0, "ls", track=4)
        for i, it in enumerate(items):
            k = appear(t, it["t"], 0.35)
            if k <= 0:
                continue
            ox = x + 30 + i * cw + cw / 2
            life, keep = it["life"], it["keep"]
            sw = it.get("swap")
            if sw and t >= sw[0]:
                f = ease_in_out(ramp(t, sw[0], 0.8))
                keep = lerp(it["keep"], sw[2], f)
                if f > 0.5:
                    life = sw[1]
            cv.alpha *= k
            icon(cv, it["icon"], ox, y + 130, 92, 1.0)
            # freshness bar drains to 'keep' over 1.2 s after it appears
            fr = lerp(1.0, keep, ease_in_out(ramp(t, it["t"] + 0.3, 1.2)))
            bw = 170
            cv.rect(ox - bw / 2, y + 196, bw, 16, (60, 75, 95), 1.0, 8)
            col = mix(RED, MINT, fr)
            cv.rect(ox - bw / 2, y + 196, max(16, bw * fr), 16, col, 1.0, 8)
            cv.text(ox, y + 268, life, "num", 50, INK, 1.0, "ms")
            cv.text(ox, y + 300, it["name"], "med", 26, MUTED, 1.0, "ms")
            cv.alpha /= max(k, 1e-6)
    return Element(t0, t1, fn, 0.35, 0.4, (-30, 0))


# ---------------------------------------------------------------- VO04: each villager is a few numbers; 8 days; best pass on
def villager_ai(t0, t1, t_genes, t_hunger, t_pass):
    rng = random.Random(4)
    genes = [rng.random() for _ in range(6)]

    def fn(cv, t):
        x, y, w, h = W - M - 760, M, 760, 470
        cv.panel(x, y, w, h, 0.80)
        cv.text(x + 40, y + 60, "EACH VILLAGER = A FEW NUMBERS", "bold", 30, MUTED, 1.0, "ls", track=3)
        k = appear(t, t_genes, 0.4)
        for i, g in enumerate(genes):
            kk = appear(t, t_genes + 0.08 * i, 0.3)
            gx = x + 40 + i * 116
            cv.rect(gx, y + 90, 100, 70, mix(NAVY, MINT, 0.25), kk, 12)
            cv.text(gx + 50, y + 138, f"{g:.2f}", "num", 40, MINT, kk, "ms")
        # hunger: 8 cells drain one per day
        kh = appear(t, t_hunger, 0.3)
        cv.text(x + 40, y + 222, "8 DAYS WITHOUT FOOD = DEATH", "bold", 30, MUTED, kh, "ls", track=3)
        days = 8 * ease_in_out(ramp(t, t_hunger + 0.3, 2.2))
        for i in range(8):
            full = 1 if i >= days else 0
            cv.rect(x + 40 + i * 86, y + 244, 74, 46, RED if full else (60, 75, 95), kh, 10)
        # generation flips 0 -> 1, best habits copied
        kp = appear(t, t_pass, 0.3)
        cv.text(x + 40, y + 360, "BEST SURVIVORS PASS THEIR NUMBERS ON", "bold", 30, MUTED, kp, "ls", track=3)
        g = 0 if t < t_pass + 0.6 else 1
        cv.text(x + 40, y + 440, f"GEN {g}", "num", 66, AMBER, kp, "ls", track=2)
        for i, gg in enumerate(genes):
            kk = appear(t, t_pass + 0.6 + 0.07 * i, 0.3)
            cv.rect(x + 250 + i * 80, y + 392, 66, 48, mix(NAVY, MINT, 0.25), kk * kp, 10)
            cv.text(x + 283 + i * 80, y + 426, f"{gg:.2f}"[1:], "num", 30, MINT, kk * kp, "ms")
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- VO05 / VO23: grid of worlds
def worlds(t0, t1, n, cols, title, counters=(), colours=None, t_fill=None, recolour=None, legend=None, corner="tr"):
    """n little world tiles. colours: list of RGB per tile (optional); recolour=(t, colour, keep_index)"""
    def fn(cv, t):
        cell = 26 if n > 200 else 46
        gap = 4 if n > 200 else 8
        rows = math.ceil(n / cols)
        gw = cols * (cell + gap) - gap; gh = rows * (cell + gap) - gap
        w = gw + 80; h = gh + 120 + 104 * len(counters) + (44 * ((len(legend) + 1) // 2) + 26 if legend else 0)
        x = W - M - w if corner[1] == "r" else M
        y = M if corner[0] == "t" else H - M - h
        cv.panel(x, y, w, h, 0.80)
        cv.text(x + 40, y + 58, title, "bold", 30, MUTED, 1.0, "ls", track=4)
        shown = int(n * ease_in_out(ramp(t, t_fill or t0, 1.6)))
        for i in range(shown):
            r, c = divmod(i, cols)
            col = colours[i] if colours else MINT
            if recolour and t >= recolour[0]:
                tgt = recolour[1] if i != recolour[2] else (88, 98, 112)     # the one world that did not end in shells
                col = mix(col, tgt, ease_in_out(ramp(t, recolour[0] + (i % 17) * 0.03, 0.5)))
            cv.rect(x + 40 + c * (cell + gap), y + 90 + r * (cell + gap), cell, cell, col, 0.95, 5)
        yy = y + 90 + gh + 30
        if legend:
            for j, (name, col, tl) in enumerate(legend):
                k = appear(t, tl)
                lx = x + 40 + (j % 2) * (gw / 2); ly = yy + (j // 2) * 44
                cv.rect(lx, ly + 6, 26, 26, col, k, 5)
                cv.text(lx + 38, ly + 30, name, "med", 28, INK, k, "ls")
            yy += 44 * ((len(legend) + 1) // 2) + 26
        for (tc, a, b, dur, unit, dec) in counters:
            k = appear(t, tc)
            v = lerp(a, b, ease_out(ramp(t, tc, dur)))
            vw = cv.text(x + 40, yy + 72, fmt(v, dec), "num", 72, AMBER, k, "ls", track=1)
            cv.text(x + 40 + vw + 20, yy + 70, unit, "semi", 36, INK, k, "ls")
            yy += 104
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- VO17 / VO20: the trade network
def network(t0, t1, phases, caption_rows=()):
    """phases: list of (t, colour, thickness 0..1, label) - lines between the three villages"""
    cx, cy, R = W - M - 330, M + 300, 200
    pos = {"fishers": (cx, cy - R), "foresters": (cx + R * 0.87, cy + R * 0.5), "gardeners": (cx - R * 0.87, cy + R * 0.5)}

    def fn(cv, t):
        cv.panel(cx - 330, cy - R - 110, 660, 2 * R + 250 + 84 * len(caption_rows), 0.80)
        cv.text(cx, cy - R - 60, "WHAT CHANGES HANDS", "bold", 30, MUTED, 1.0, "ms", track=4)
        col, th, lab = phases[0][1], 0.0, phases[0][3]
        for i, (tp, c, thk, lb) in enumerate(phases):
            if t >= tp:
                prev = phases[i - 1] if i else (tp, c, 0.0, lb)
                f = ease_in_out(ramp(t, tp, 1.0))
                col = mix(prev[1], c, f); th = lerp(prev[2], thk, f); lab = lb
        for a, b in (("fishers", "foresters"), ("foresters", "gardeners"), ("gardeners", "fishers")):
            (x1, y1), (x2, y2) = pos[a], pos[b]
            cv.line(x1, y1, x2, y2, col, 3 + 22 * th, 0.9)
        for v in pos:
            x, y = pos[v]
            cv.circle(x, y, 56, VILLAGE[v], 1.0)
            icon(cv, VILLAGE_ICON[v], x, y - 6, 48, 1.0, NAVY)
        cv.text(cx, cy + R + 100, lab, "semi", 32, col, 1.0, "ms")
        yy = cy + R + 150
        for (tr, big, small, c) in caption_rows:
            k = appear(t, tr)
            bw = cv.text(cx - 280, yy + 50, big, "num", 60, c, k, "ls", track=1)
            cv.text(cx - 280 + bw + 18, yy + 48, small, "semi", 30, INK, k, "ls")
            yy += 84
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- bar charts
def bars(t0, t1, title, items, stages, unit="%", corner="tr", width=760, note=None, maxv=None):
    """items: (label, colour, icon); stages: list of (t, [values], caption)"""
    def fn(cv, t):
        n = len(items); rh = 104
        w = width; h = 130 + n * rh + (64 if note else 0)
        if corner == "c":
            x, y = W / 2 - w / 2, H / 2 - h / 2
        else:
            x = W - M - w if corner[1] == "r" else M
            y = M if corner[0] == "t" else H - M - h
        cv.panel(x, y, w, h, 0.82)
        cv.text(x + 40, y + 58, title, "bold", 30, MUTED, 1.0, "ls", track=4)
        vals = [0.0] * n; cap = ""
        prev = [0.0] * n
        for (ts, v, c) in stages:
            if t >= ts:
                f = ease_in_out(ramp(t, ts, 0.9))
                vals = [lerp(p, q, f) for p, q in zip(prev, v)]; cap = c
                prev = v
        top = maxv or max(max(s[1]) for s in stages)
        lw = max(cv.text_size(it[0], "semi", 32)[0] for it in items)
        bx = x + max(300, 116 + lw + 36)
        bw = x + w - 140 - bx + 40
        for i, (lab, col, ic) in enumerate(items):
            yy = y + 100 + i * rh
            icon(cv, ic, x + 70, yy + 40, 56, 1.0)
            cv.text(x + 116, yy + 54, lab, "semi", 32, INK, 1.0, "ls")
            cv.rect(bx, yy + 22, bw - 40, 40, (40, 55, 75), 0.9, 10)
            L = (bw - 40) * clamp(vals[i] / top)
            if L > 2:
                cv.rect(bx, yy + 22, max(20, L), 40, col, 1.0, 10)
            cv.text(bx + max(20, L) + 16, yy + 60, f"{vals[i]:.0f}{unit}", "num", 46, INK, 1.0 if any(t >= s[0] for s in stages) else 0, "ls")
        if note or cap:
            cv.text(x + 40, y + h - 30, cap or note, "semi", 30, AMBER, 1.0, "ls")
    return Element(t0, t1, fn, 0.35, 0.4, (30 if corner != "c" else 0, 0 if corner != "c" else 20))


def hbars_simple(t0, t1, title, rows, t_rows, corner="tr", width=720, unit=""):
    """rows: (label, value, colour); bars sized against the largest"""
    def fn(cv, t):
        rh = 96; h = 120 + len(rows) * rh; w = width
        x = W - M - w if corner[1] == "r" else M
        y = M if corner[0] == "t" else H - M - h
        cv.panel(x, y, w, h, 0.82)
        cv.text(x + 40, y + 58, title, "bold", 30, MUTED, 1.0, "ls", track=4)
        top = max(r[1] for r in rows)
        for i, ((lab, v, col), tr) in enumerate(zip(rows, t_rows)):
            k = ease_in_out(ramp(t, tr, 0.9))
            yy = y + 96 + i * rh
            cv.text(x + 40, yy + 40, lab, "semi", 30, INK, appear(t, tr), "ls")
            L = (w - 300) * v / top * k
            cv.rect(x + 40, yy + 54, max(8, L), 26, col, appear(t, tr), 8)
            cv.text(x + 60 + max(8, L), yy + 80, f"{fmt(v * k)}{unit}", "num", 40, INK, appear(t, tr), "ls")
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- VO34: thresholds
def thresholds(t0, t1, t_show, t_alone, t_half, t_hunger):
    rng = random.Random(34)
    base = sorted([0.0] + [rng.uniform(0.15, 0.9) for _ in range(8)])

    def fn(cv, t):
        x, y, w, h = W - M - 760, M, 760, 560
        cv.panel(x, y, w, h, 0.82)
        cv.text(x + 40, y + 58, "BREAKING POINT · SHARE ALREADY RISEN", "bold", 28, MUTED, 1.0, "ls", track=3)
        drop = 0.35 * ease_in_out(ramp(t, t_hunger, 1.4))
        bx, by, bh = x + 70, y + 110, 280
        cv.line(bx - 20, by + bh, x + w - 50, by + bh, MUTED, 3)
        for i, b in enumerate(base):
            k = appear(t, t_show + 0.05 * i)
            v = max(0.0, b - drop * (1 if i else 0))
            px = bx + 20 + i * 70
            col = AMBER if (i == 0 and t >= t_alone) else MINT
            cv.rect(px, by + bh - bh * max(v, 0.02), 44, bh * max(v, 0.02), col, k, 8)
            icon(cv, "person", px + 22, by + bh + 46, 44, k, INK)
        if t >= t_alone:
            cv.text(bx + 42, by - 6, "rises alone", "semi", 26, AMBER, appear(t, t_alone), "ms")
        if t >= t_half:
            yh = by + bh - bh * 0.5
            cv.line(bx - 10, yh, x + w - 60, yh, RED, 3, appear(t, t_half))
            cv.text(x + w - 60, yh - 12, "half the village", "semi", 26, RED, appear(t, t_half), "rs")
        if t >= t_hunger:
            cv.text(x + 40, y + h - 26, "hunger lowers everyone's threshold", "semi", 30, AMBER, appear(t, t_hunger), "ls")
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- VO35: the revolt rule
def revolt_rule(t0, t1, t_poor, t_six, t_odds, t_win, t_lose):
    def fn(cv, t):
        x, y, w, h = W - M - 820, M, 820, 700
        cv.panel(x, y, w, h, 0.82)
        cv.text(x + 40, y + 58, "THE REVOLT RULE", "bold", 30, MUTED, 1.0, "ls", track=4)
        rows = [(t_poor, "who can join", "the poor: under ½ the average", INK),
                (t_six, "who can be attacked", "≥ 6 × the average", INK)]
        for i, (tr, a, b, c) in enumerate(rows):
            k = appear(t, tr)
            cv.text(x + 40, y + 120 + i * 92, a, "med", 28, MUTED, k, "ls")
            cv.text(x + 40, y + 160 + i * 92, b, "semi", 38, c, k, "ls")
        k = appear(t, t_odds)
        cv.text(x + 40, y + 318, "chance to win", "med", 28, MUTED, k, "ls")
        cv.text(x + 40, y + 368, "rebels ÷ (rebels + defence)", "num", 50, AMBER, k, "ls", track=1)
        # balance: tips toward the crowd as it grows
        crowd = 5 + 40 * ease_in_out(ramp(t, t_odds + 0.3, 2.0))
        p = crowd / (crowd + 14)
        ang = (p - 0.5) * 0.6
        bx, byy = x + w / 2 + 40, y + 460
        L = 230
        x1, y1 = bx - L * math.cos(ang), byy - L * math.sin(ang) * -1
        x2, y2 = bx + L * math.cos(ang), byy + L * math.sin(ang) * -1
        cv.poly([(bx, byy), (bx - 24, byy + 40), (bx + 24, byy + 40)], MUTED, k)
        cv.line(x1, y1, x2, y2, MUTED, 6, k)
        icon(cv, "person", x1, y1 - 34, 44, k, MINT)
        for j in range(1, min(5, int(crowd / 9) + 1)):
            icon(cv, "person", x1 + 34 * j, y1 - 34 - 8 * j * math.sin(ang), 36, k, MINT)
        cv.text(x1, y1 + 40, "rebels", "semi", 28, MINT, k, "ms")
        icon(cv, "house", x2, y2 - 32, 50, k, FORESTER)
        cv.text(x2, y2 + 40, "defence", "semi", 28, FORESTER, k, "ms")
        cv.text(bx, byy + 82, "bigger crowd, better odds", "semi", 30, INK, k, "ms")
        k1, k2 = appear(t, t_win), appear(t, t_lose)
        cv.text(x + 40, y + 618, "win → they split everything", "semi", 34, MINT, k1, "ls")
        cv.text(x + 40, y + 666, "lose → they pay for it", "semi", 34, RED, k2, "ls")
        if k1 > 0:
            pass
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- VO48: the decade of revolts, then nothing
def revolt_timeline(t0, t1, t_rev, t_won, t_stop):
    """14 revolts within generations 218-227 (10 won), then none until generation 349.
    The data gives the totals for that decade, so the torches are not pinned to single generations."""
    def fn(cv, t):
        x, y, w, h = M, H - M - 380, 1100, 380
        cv.panel(x, y, w, h, 0.82)
        cv.text(x + 40, y + 58, "REVOLTS", "bold", 30, MUTED, 1.0, "ls", track=4)
        bx, by = x + 60, y + 290
        total_g = 132                                   # gens 218..349
        gx = lambda g: bx + (g - 218) / total_g * (w - 140)
        cv.line(bx, by, x + w - 60, by, MUTED, 3)
        for g, lab in ((218, "gen 218"), (228, "228"), (349, "349")):
            cv.text(gx(g), by + 40, lab, "med", 24, MUTED, 1.0, "ms")
        # the decade 218-227, bracketed
        cv.rect(gx(218), by - 150, gx(228) - gx(218), 150, AMBER, 0.10 * appear(t, t_rev), 8)
        shown = 14 * ease_in_out(ramp(t, t_rev, 1.4))
        for i in range(14):
            if i >= shown:
                break
            col_, row_ = i % 2, i // 2
            px = gx(218) + 18 + col_ * 34
            px = gx(218) + 14 + (i % 7) * ((gx(228) - gx(218) - 28) / 6)
            py = by - 46 - (i // 7) * 62
            icon(cv, "torch", px, py, 40, 1.0)
            if t >= t_won:
                c = MINT if i < 10 else RED
                cv.circle(px, py + 30, 7, c, appear(t, t_won + 0.04 * i))
        k = appear(t, t_rev)
        cv.text(x + 40, y + 120, "14 revolts", "num", 58, AMBER, k, "ls")
        cv.text(x + 330, y + 120, "10 won", "num", 58, MINT, appear(t, t_won), "ls")
        if t >= t_stop:
            f = ease_in_out(ramp(t, t_stop, 1.6))
            cv.line(gx(228), by - 8, lerp(gx(228), gx(349), f), by - 8, RED, 6)
            cv.text(gx(290), by - 40, "0 revolts for 120 generations", "semi", 32, RED, appear(t, t_stop + 0.5), "ms")
    return Element(t0, t1, fn, 0.35, 0.4, (-30, 0))


# ---------------------------------------------------------------- VO51: who held the #1 spot
def leaderboard(t0, t1, t_48, t_forest, t_fisher):
    def fn(cv, t):
        x, y, w, h = W - M - 800, M, 800, 470
        cv.panel(x, y, w, h, 0.82)
        cv.text(x + 40, y + 58, "RICHEST FAMILY, 350 GENERATIONS", "bold", 30, MUTED, 1.0, "ls", track=3)
        k = appear(t, t_48)
        n = int(48 * ease_out(ramp(t, t_48, 1.4)))
        for i in range(n):
            r, c = divmod(i, 16)
            col = FORESTER if i < 33 else MUTED      # all 33 forester households had a turn; the other 15 from the other villages
            icon(cv, "house", x + 60 + c * 44, y + 110 + r * 48, 34, 1.0, col)
        cv.text(x + 40, y + 300, f"{n}", "num", 70, AMBER, k, "ls")
        cv.text(x + 150, y + 296, "different families reached #1", "semi", 32, INK, k, "ls")
        # share of generations with a forester at #1
        kf = appear(t, t_forest)
        f = ease_in_out(ramp(t, t_forest, 1.0))
        bw = w - 80
        cv.rect(x + 40, y + 340, bw, 34, (40, 55, 75), kf, 10)
        cv.rect(x + 40, y + 340, bw * 333 / 350 * f, 34, FORESTER, kf, 10)
        cv.text(x + 40, y + 420, "forester at #1: 333 of 350 generations", "semi", 32, FORESTER, kf, "ls")
        cv.text(x + 40, y + 458, "fisher at #1: 4", "semi", 32, FISHER, appear(t, t_fisher), "ls")
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- VO54: the red cross over hypothesis 1
def hypothesis(t0, t1, label, text, t_cross=None, color=AMBER):
    def fn(cv, t):
        x, y = M, M
        w = max(cv.text_size(text, "semi", 44)[0], 600) + 100; h = 160
        cv.panel(x, y, w, h, 0.82, edge=color)
        cv.text(x + 40, y + 62, label, "bold", 30, color, 1.0, "ls", track=4)
        cv.text(x + 40, y + 124, text, "semi", 44, INK, 1.0, "ls")
        if t_cross and t >= t_cross:
            k = back_out(ramp(t, t_cross, 0.4))
            cx, cy = x + w / 2, y + h / 2
            s = 110 * k
            cv.line(cx - s, cy - s * 0.6, cx + s, cy + s * 0.6, RED, 22)
            cv.line(cx - s, cy + s * 0.6, cx + s, cy - s * 0.6, RED, 22)
            cv.text(x + w + 30, y + 106, "WRONG", "num", 80, RED, appear(t, t_cross + 0.2), "ls", track=3)
    return Element(t0, t1, fn, 0.3, 0.35, (-30, 0))


# ---------------------------------------------------------------- VO56: small edge x every lifetime x inheritance
def edge_tree(t0, t1, t_grain, t_keep, t_others, t_edge):
    def fn(cv, t):
        x, y, w, h = W - M - 820, M, 820, 520
        cv.panel(x, y, w, h, 0.82)
        cv.text(x + 40, y + 58, "WHO PAYS WITH WHAT", "bold", 30, MUTED, 1.0, "ls", track=4)
        rows = [(t_grain, "grain", FORESTER, "foresters pay with grain", "keep their shells"),
                (t_others, "shell", FISHER, "everyone else pays", "in shells")]
        for i, (tr, ic, col, a, b) in enumerate(rows):
            k = appear(t, tr)
            yy = y + 100 + i * 110
            icon(cv, ic, x + 80, yy + 40, 70, k)
            cv.text(x + 140, yy + 34, a, "semi", 34, col, k, "ls")
            cv.text(x + 140, yy + 76, b, "med", 30, INK, appear(t, tr + 0.4 if i == 0 else tr), "ls")
        # inheritance: the forester necklace gets a little longer each generation
        k = appear(t, t_edge)
        cv.text(x + 40, y + 372, "small edge × every lifetime × inheritance", "semi", 32, AMBER, k, "ls")
        for g in range(5):
            kk = appear(t, t_edge + 0.35 * g)
            gx = x + 70 + g * 150
            cv.text(gx + 30, y + 492, f"gen {g + 1}", "med", 24, MUTED, kk, "ms")
            n = 2 + g * 2
            for j in range(n):
                a = math.pi * (0.15 + 0.7 * j / max(1, n - 1))
                icon(cv, "shell", gx + 30 + 46 * math.cos(a), y + 410 + 34 * math.sin(a), 18, kk)
    return Element(t0, t1, fn, 0.35, 0.4, (30, 0))


# ---------------------------------------------------------------- VO62-63: what we chose / what they worked out
def two_columns(t0, t1, left, right, t_left, t_right, t_code, url, papers):
    def fn(cv, t):
        w, h = 1720, 860
        x, y = W / 2 - w / 2, H / 2 - h / 2 - 40
        cv.panel(x, y, w, h, 0.86)
        for col, (title, items, tt, c) in enumerate(((("WHAT WE CHOSE"), left, t_left, AMBER), (("WHAT THEY WORKED OUT"), right, t_right, MINT))):
            if t < tt[0]:
                continue
            cx = x + 80 + col * 860
            cv.text(cx, y + 100, title, "num", 64, c, appear(t, tt[0]), "ls", track=3)
            for i, (it, ti) in enumerate(zip(items, tt[1])):
                k = appear(t, ti)
                cv.circle(cx + 12, y + 186 + i * 66, 8, c, k)
                cv.text(cx + 40, y + 200 + i * 66, it, "semi", 38, INK, k, "ls")
        if t >= t_code:
            k = appear(t, t_code)
            cv.rect(x + 80, y + h - 190, w - 160, 2, MUTED, k)
            cv.text(x + 80, y + h - 120, "code: " + url, "semi", 40, INK, k, "ls")
            for i, p in enumerate(papers):
                cv.text(x + 80, y + h - 70 + i * 40, p, "reg", 28, MUTED, appear(t, t_code + 0.3), "ls")
    return Element(t0, t1, fn, 0.4, 0.5, (0, 20))


# ---------------------------------------------------------------- VO64
def which_village(t0, t1):
    def fn(cv, t):
        cv.text(W / 2, 250, "WHICH VILLAGE WOULD YOU CHOOSE?", "num", 96, INK, 1.0, "ms", track=3)
        for i, v in enumerate(("fishers", "gardeners", "foresters")):
            k = back_out(ramp(t, t0 + 0.4 + 0.25 * i, 0.45))
            cx = W / 2 + (i - 1) * 420
            cv.circle(cx, 430, 110 * k, VILLAGE[v], 1.0)
            icon(cv, VILLAGE_ICON[v], cx, 420, 100 * k, 1.0, NAVY)
            cv.text(cx, 600, v.upper(), "num", 54, VILLAGE[v], appear(t, t0 + 0.6 + 0.25 * i), "ms", track=3)
        cv.text(W / 2, 680, "tell us in the comments", "semi", 40, MUTED, appear(t, t0 + 1.4), "ms")
    return Element(t0, t1, fn, 0.5, 0.6, (0, 20))
