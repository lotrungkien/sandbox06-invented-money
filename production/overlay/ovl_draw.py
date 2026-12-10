"""Drawing layer for the Sandbox 06 overlay.

Everything is drawn at SS x the output size and scaled down at the end (clean edges).
Each primitive is rasterised into a small mask and alpha-composited in its own bounding box,
so translucent panels, text and icons blend properly over each other.
Coordinates given to every call are in OUTPUT pixels (2560 x 1440).
"""
import math
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 2560, 1440
SS = 2
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- palette (channel look: navy, amber, mint)
NAVY = (12, 22, 38)
INK = (235, 240, 246)
MUTED = (160, 176, 196)
AMBER = (245, 165, 36)
MINT = (94, 230, 181)
RED = (236, 84, 74)
FISHER = (79, 163, 224)      # the villages, same colours as their shorts in the 3D
GARDENER = (232, 102, 74)
FORESTER = (124, 195, 106)
SHELL = (214, 250, 236)
GRAIN = AMBER
FRUIT = (240, 120, 80)
FISH = (120, 190, 235)
VILLAGE = {"fishers": FISHER, "gardeners": GARDENER, "foresters": FORESTER}

_FONTS = {}


def font(name, px):
    key = (name, px)
    if key not in _FONTS:
        f = {"num": "Anton-Regular.ttf", "reg": "FiraSans-Regular.ttf", "med": "FiraSans-Medium.ttf",
             "semi": "FiraSans-SemiBold.ttf", "bold": "FiraSans-Bold.ttf"}[name]
        _FONTS[key] = ImageFont.truetype(os.path.join(HERE, "fonts", f), int(px * SS))
    return _FONTS[key]


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ramp(t, t0, dur):
    return clamp((t - t0) / dur) if dur > 0 else (1.0 if t >= t0 else 0.0)


def ease_out(x):
    x = clamp(x); return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = clamp(x); return 3 * x * x - 2 * x * x * x


def back_out(x):
    x = clamp(x); c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def lerp(a, b, x):
    return a + (b - a) * x


def mix(c1, c2, x):
    return tuple(int(lerp(a, b, clamp(x))) for a, b in zip(c1, c2))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.im = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
        self.alpha = 1.0            # global opacity for the element being drawn
        self.dx = self.dy = 0.0     # global offset (slide-ins)

    # -- core: composite a mask (L, SS-scaled) at SS coords with a colour
    def _put(self, mask, x0, y0, color, a=1.0):
        a = clamp(a * self.alpha)
        if a <= 0.003:
            return
        r, g, b = color[:3]
        patch = Image.new("RGBA", mask.size, (r, g, b, 255))
        if a < 0.999:
            mask = mask.point(lambda v: int(v * a))
        patch.putalpha(mask)
        self.im.alpha_composite(patch, (int(x0), int(y0)))

    def _box(self, x, y, w, h, pad=4):
        X = int((x + self.dx) * SS) - pad; Y = int((y + self.dy) * SS) - pad
        return X, Y, int(w * SS) + 2 * pad, int(h * SS) + 2 * pad

    def shape(self, kind, x, y, w, h, color, a=1.0, r=0, width=0):
        X, Y, Wd, Hd = self._box(x, y, w, h)
        if Wd <= 0 or Hd <= 0:
            return
        m = Image.new("L", (Wd, Hd), 0); d = ImageDraw.Draw(m)
        bb = (4, 4, 4 + w * SS, 4 + h * SS)
        if kind == "rect":
            if r:
                d.rounded_rectangle(bb, radius=r * SS, fill=255 if not width else None, outline=255 if width else None, width=int(width * SS))
            else:
                d.rectangle(bb, fill=255 if not width else None, outline=255 if width else None, width=int(width * SS))
        elif kind == "ellipse":
            d.ellipse(bb, fill=255 if not width else None, outline=255 if width else None, width=int(width * SS))
        self._put(m, X, Y, color, a)

    def rect(self, x, y, w, h, color, a=1.0, r=0, width=0):
        self.shape("rect", x, y, w, h, color, a, r, width)

    def circle(self, cx, cy, rad, color, a=1.0, width=0):
        self.shape("ellipse", cx - rad, cy - rad, 2 * rad, 2 * rad, color, a, 0, width)

    def poly(self, pts, color, a=1.0):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        x0, y0 = min(xs), min(ys)
        X, Y, Wd, Hd = self._box(x0, y0, max(xs) - x0, max(ys) - y0)
        m = Image.new("L", (max(1, Wd), max(1, Hd)), 0)
        ImageDraw.Draw(m).polygon([((px - x0) * SS + 4, (py - y0) * SS + 4) for px, py in pts], fill=255)
        self._put(m, X, Y, color, a)

    def line(self, x1, y1, x2, y2, color, width=4, a=1.0):
        x0, y0 = min(x1, x2) - width, min(y1, y2) - width
        X, Y, Wd, Hd = self._box(x0, y0, abs(x2 - x1) + 2 * width, abs(y2 - y1) + 2 * width)
        m = Image.new("L", (Wd, Hd), 0); d = ImageDraw.Draw(m)
        p1 = ((x1 - x0) * SS + 4, (y1 - y0) * SS + 4); p2 = ((x2 - x0) * SS + 4, (y2 - y0) * SS + 4)
        d.line([p1, p2], fill=255, width=int(width * SS))
        rr = width * SS / 2
        for p in (p1, p2):
            d.ellipse((p[0] - rr, p[1] - rr, p[0] + rr, p[1] + rr), fill=255)
        self._put(m, X, Y, color, a)

    def arrow(self, x1, y1, x2, y2, color, width=5, head=20, a=1.0, prog=1.0):
        x2p, y2p = lerp(x1, x2, prog), lerp(y1, y2, prog)
        ang = math.atan2(y2p - y1, x2p - x1)
        bx, by = x2p - math.cos(ang) * head * 0.8, y2p - math.sin(ang) * head * 0.8
        self.line(x1, y1, bx, by, color, width, a)
        if prog > 0.05:
            l = (x2p - math.cos(ang - 0.42) * head, y2p - math.sin(ang - 0.42) * head)
            rgt = (x2p - math.cos(ang + 0.42) * head, y2p - math.sin(ang + 0.42) * head)
            self.poly([(x2p, y2p), l, rgt], color, a)

    def text_size(self, s, fnt, px):
        f = font(fnt, px); b = f.getbbox(s)
        return (b[2] - b[0]) / SS, (b[3] - b[1]) / SS

    def text(self, x, y, s, fnt="semi", px=40, color=INK, a=1.0, anchor="la", track=0):
        """anchor like PIL: l/m/r + a(top)/m/s(baseline)/d"""
        f = font(fnt, px)
        if track:
            # letter spacing: draw char by char
            widths = [f.getlength(ch) / SS + track for ch in s]
            total = sum(widths) - track
            sx = x - (total / 2 if anchor[0] == "m" else total if anchor[0] == "r" else 0)
            for ch, wch in zip(s, widths):
                self.text(sx, y, ch, fnt, px, color, a, "l" + anchor[1])
                sx += wch
            return total
        bb = f.getbbox(s, anchor=anchor)
        X = int((x + self.dx) * SS) + bb[0] - 4; Y = int((y + self.dy) * SS) + bb[1] - 4
        m = Image.new("L", (bb[2] - bb[0] + 8, bb[3] - bb[1] + 8), 0)
        ImageDraw.Draw(m).text((4 - bb[0], 4 - bb[1]), s, font=f, fill=255, anchor=anchor)
        self._put(m, X, Y, color, a)
        return (bb[2] - bb[0]) / SS

    def panel(self, x, y, w, h, a=0.80, r=22, edge=None):
        self.rect(x + 6, y + 10, w, h, (0, 0, 0), a * 0.35, r)          # soft drop
        self.rect(x, y, w, h, NAVY, a, r)
        if edge:
            self.rect(x, y + 18, 6, h - 36, edge, 1.0, 3)

    def result(self):
        return self.im.resize((W, H), Image.LANCZOS)


# ---------------------------------------------------------------- little vector icons (centred on cx, cy, size s)
def icon(cv, kind, cx, cy, s, a=1.0, color=None):
    if kind == "fish":
        c = color or FISH
        cv.shape("ellipse", cx - s * 0.55, cy - s * 0.28, s * 0.85, s * 0.56, c, a)
        cv.poly([(cx + s * 0.22, cy), (cx + s * 0.55, cy - s * 0.3), (cx + s * 0.55, cy + s * 0.3)], c, a)
        cv.circle(cx - s * 0.32, cy - s * 0.06, s * 0.06, NAVY, a)
    elif kind == "fruit":
        c = color or FRUIT
        cv.circle(cx, cy + s * 0.06, s * 0.38, c, a)
        cv.poly([(cx, cy - s * 0.3), (cx + s * 0.32, cy - s * 0.5), (cx + s * 0.1, cy - s * 0.22)], FORESTER, a)
    elif kind == "grain":
        c = color or GRAIN
        cv.rect(cx - s * 0.33, cy - s * 0.22, s * 0.66, s * 0.62, c, a, r=s * 0.16)
        cv.poly([(cx - s * 0.12, cy - s * 0.24), (cx + s * 0.12, cy - s * 0.24), (cx + s * 0.2, cy - s * 0.42), (cx - s * 0.2, cy - s * 0.42)], c, a)
        cv.rect(cx - s * 0.16, cy - s * 0.28, s * 0.32, s * 0.06, mix(c, NAVY, 0.45), a)
    elif kind == "shell":                      # a cowrie seen from below: wide, with the toothed slit
        c = color or SHELL
        dark = mix(c, NAVY, 0.6)
        cv.shape("ellipse", cx - s * 0.46, cy - s * 0.3, s * 0.92, s * 0.6, c, a)
        cv.rect(cx - s * 0.34, cy - s * 0.035, s * 0.68, s * 0.07, dark, a, r=s * 0.035)
        for i in range(-3, 4):
            x = cx + i * s * 0.09
            cv.rect(x - s * 0.012, cy - s * 0.1, s * 0.024, s * 0.2, dark, a)
    elif kind == "person":
        c = color or INK
        cv.circle(cx, cy - s * 0.25, s * 0.17, c, a)
        cv.rect(cx - s * 0.24, cy - s * 0.04, s * 0.48, s * 0.46, c, a, r=s * 0.16)
    elif kind == "house":
        c = color or INK
        cv.poly([(cx - s * 0.45, cy - s * 0.02), (cx, cy - s * 0.42), (cx + s * 0.45, cy - s * 0.02)], c, a)
        cv.rect(cx - s * 0.34, cy - s * 0.04, s * 0.68, s * 0.42, c, a)
    elif kind == "torch":
        cv.rect(cx - s * 0.05, cy - s * 0.1, s * 0.1, s * 0.5, (150, 110, 70), a)
        cv.poly([(cx, cy - s * 0.48), (cx + s * 0.16, cy - s * 0.14), (cx - s * 0.16, cy - s * 0.14)], AMBER, a)


VILLAGE_ICON = {"fishers": "fish", "gardeners": "fruit", "foresters": "grain"}
