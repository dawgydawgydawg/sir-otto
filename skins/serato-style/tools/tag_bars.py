"""Wildstyle letters built by hand from bars: every letter is a few thick strokes that bend, lock into the
letters next to them and end in points and arrows. Used by gen_tag.py (--style bars); no font needed for the
letters themselves.

Drawing units: the tall letters are 100 high, the baseline is y = 0, y runs down.
"""
import math, random
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union
from shapely import affinity

MITRE = dict(join_style=2, mitre_limit=2.5)

# ---------------------------------------------------------------------------------------------------- strokes
def catmull(pts, n=10):
    """A smooth curve through the points."""
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    out.append(tuple(pts[-1]))
    return out

def chamfer(pts, f=0.28):
    """Cut every corner of an angular line once: the chiselled look."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        out.append((b[0] + (a[0] - b[0]) * f, b[1] + (a[1] - b[1]) * f))
        out.append((b[0] + (c[0] - b[0]) * f, b[1] + (c[1] - b[1]) * f))
    out.append(pts[-1])
    return out

def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; ln = math.hypot(dx, dy) or 1.0
    return dx / ln, dy / ln

def _end(p, d, w, kind, size=1.0):
    """What a bar ends in: an arrow head, or a blade that comes to a point on one side."""
    n = (-d[1], d[0])
    if kind == "arrow":
        hw, hl = w * 1.35 * size, w * 1.7 * size
        base = (p[0] - d[0] * w * 0.3, p[1] - d[1] * w * 0.3)
        return Polygon([(base[0] + n[0] * hw - d[0] * hl * 0.22, base[1] + n[1] * hw - d[1] * hl * 0.22),
                        (p[0] + d[0] * hl, p[1] + d[1] * hl),
                        (base[0] - n[0] * hw - d[0] * hl * 0.22, base[1] - n[1] * hw - d[1] * hl * 0.22), base])
    side = 1 if kind == "point" else -1                    # "point" / "point-": which edge the tip sits on
    L = w * 1.5 * size
    b = (p[0] - d[0] * 1.0, p[1] - d[1] * 1.0)
    return Polygon([(b[0] + n[0] * w / 2, b[1] + n[1] * w / 2),
                    (p[0] + d[0] * L + n[0] * side * w * 0.42, p[1] + d[1] * L + n[1] * side * w * 0.42),
                    (b[0] - n[0] * w / 2, b[1] - n[1] * w / 2)])

def stroke(pts, w, w1=None, smooth=False, cham=0.0, start=None, end=None, size=1.0, cut0=0.0, cut1=0.0):
    """A bar along the points: width w at the start, w1 at the end. cut0 / cut1 slant the flat ends (degrees)."""
    w1 = w if w1 is None else w1
    if smooth: pts = catmull(pts)
    elif cham: pts = chamfer(pts, cham)
    seg = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1)]
    total = sum(seg) or 1.0
    left, right, run = [], [], 0.0
    for i, p in enumerate(pts):
        if i: run += seg[i - 1]
        hw = (w + (w1 - w) * run / total) / 2
        d0 = _unit(pts[i - 1], p) if i else _unit(p, pts[1])
        d1 = _unit(p, pts[i + 1]) if i < len(pts) - 1 else d0
        n0, n1 = (-d0[1], d0[0]), (-d1[1], d1[0])
        nx, ny = n0[0] + n1[0], n0[1] + n1[1]; ln = math.hypot(nx, ny) or 1.0
        nx /= ln; ny /= ln
        k = min(2.2, 1.0 / max(0.25, nx * n0[0] + ny * n0[1]))          # mitre
        left.append((p[0] + nx * hw * k, p[1] + ny * hw * k)); right.append((p[0] - nx * hw * k, p[1] - ny * hw * k))
    for cut, idx, sgn in ((cut0, 0, -1), (cut1, -1, 1)):
        if cut:
            d = _unit(pts[0], pts[1]) if idx == 0 else _unit(pts[-2], pts[-1])
            s = math.tan(math.radians(cut)) * (w if idx == 0 else w1) / 2 * sgn
            left[idx] = (left[idx][0] + d[0] * s, left[idx][1] + d[1] * s)
            right[idx] = (right[idx][0] - d[0] * s, right[idx][1] - d[1] * s)
    parts = [Polygon(left + right[::-1]).buffer(0)]
    if end: parts.append(_end(pts[-1], _unit(pts[-2], pts[-1]), w1, end, size))
    if start: parts.append(_end(pts[0], _unit(pts[1], pts[0]), w, start, size))
    return unary_union(parts).buffer(0.3, **MITRE).buffer(-0.3, **MITRE)

def ring(pts, w, cham=0.0):
    """A closed bar (an "o")."""
    if cham: pts = chamfer(pts + [pts[0], pts[1]], cham)[1:-1]
    p = Polygon(pts)
    return p.buffer(w / 2, **MITRE).difference(p.buffer(-w / 2, **MITRE))

# ---------------------------------------------------------------------------------------------------- letters
# Each letter: a list of (z, geometry). z is the drawing order: 0-9 = runs under the letters, 10 + n = the letters
# themselves from left to right, 50+ = lies over them. tf places the letter's own coordinates in the word.
def place(dx, dy=0, s=1.0, rot=0, lean=-10):
    def tf(pts):
        out = []
        for x, y in pts:
            x, y = x * s, y * s
            x += y * math.tan(math.radians(lean))                        # lean forward (y is negative going up)
            a = math.radians(rot); x, y = x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)
            out.append((x + dx, y + dy))
        return out
    return tf

def word(W=19):
    """ "DJ SouL RebeL": small DJ, tall S L R L, small o u e b e. Returns [(z, geometry)]. """
    P = []
    w, ws, wd = W, W * 0.82, W * 0.7                 # bar widths: tall letters, small letters, the small "DJ"
    lc = 0.9                                         # size of the small letters

    # D J (small): the D's bowl is one chiselled bar; the J hooks back under it to a point
    t = place(0, -2, 0.72, -5)
    P.append((10, stroke(t([(8, -98), (12, 6)]), wd, cut0=-18, cut1=14)))
    P.append((10, stroke(t([(-10, -90), (40, -96), (68, -66), (64, -26), (38, 0), (-6, -2)]), wd, cham=0.3, cut0=20)))
    t = place(64, 2, 0.72, 6)
    P.append((11, stroke(t([(-2, -94), (66, -102)]), wd, cut0=20, end="point", size=0.8)))
    P.append((11, stroke(t([(40, -100), (44, -30), (30, -2), (6, 0), (-12, -18)]), wd, wd * 0.85, cham=0.3, end="point", size=1.0)))

    # S: three bars and two hard bends; an arrow shoots up right off the top, the bottom kicks down left
    t = place(116, 2, 1.1, -7)
    P.append((60, stroke(t([(128, -120), (88, -103), (22, -98)]), w * 0.9, w, cham=0.25, start="arrow")))
    P.append((12, stroke(t([(60, -100), (18, -98), (6, -72), (64, -36), (70, -6), (30, 2), (-24, 18)]), w, w * 0.85, cham=0.3, end="point", size=1.2)))

    # o: a chiselled ring
    t = place(204, -4, lc, 8)
    P.append((13, ring(t([(34, -76), (64, -46), (48, -2), (14, -4), (2, -40)]), ws, cham=0.25)))

    # u: bends round the bottom; the right arm runs up into a point, a foot kicks out under the L
    t = place(272, 2, lc, -6)
    P.append((14, stroke(t([(4, -78), (8, -22), (26, -2), (50, -4), (62, -22), (64, -84), (74, -110)]), ws, ws * 0.8, cham=0.3, cut0=-22, end="point", size=1.1)))
    P.append((5, stroke(t([(58, -18), (84, 10), (120, 18)]), ws * 0.9, ws * 0.7, smooth=True, end="point-", size=1.3)))

    # L: a flag at the top bent back over the u, a foot that points at the R
    t = place(344, 0, 1.12, 6)
    P.append((61, stroke(t([(-40, -94), (-10, -118), (16, -120)]), w * 0.8, w, cham=0.2, start="point", size=1.2)))
    P.append((15, stroke(t([(16, -124), (20, -8)]), w)))
    P.append((15, stroke(t([(8, -8), (50, -10), (84, -2)]), w, w * 0.8, smooth=True, end="arrow", size=1.0)))

    # R: the stem kicks down left to a point, the bowl is one chiselled bar, the leg sweeps away under "ebe" to an arrow
    t = place(470, 2, 1.14, -8)
    P.append((16, stroke(t([(14, -104), (16, -36), (6, 2), (-22, 26)]), w, w * 0.85, cham=0.3, end="point", size=1.2)))
    P.append((16, stroke(t([(-16, -96), (52, -104), (78, -80), (70, -56), (42, -46), (14, -48)]), w, cham=0.3, cut0=22)))
    P.append((16, stroke(t([(36, -50), (56, -16), (92, 12), (160, 22), (214, 10)]), w, w * 0.75, smooth=True, end="arrow", size=1.05)))

    # e: one bent bar: across, up and round, and out to a point
    t = place(560, -8, lc, 7)
    P.append((17, stroke(t([(6, -34), (58, -40), (56, -62), (34, -74), (12, -60), (4, -30), (16, -8), (40, -2), (72, -14)]), ws, ws * 0.8, smooth=True, cut0=10, end="point", size=1.2)))

    # b: a flag off the top of the stem, pointing on over the next e; a round bowl
    t = place(630, 0, lc, -6)
    P.append((62, stroke(t([(10, -124), (40, -128), (70, -104)]), ws, ws * 0.8, cham=0.25, end="point", size=1.2)))
    P.append((18, stroke(t([(12, -132), (14, 2)]), ws, cut1=12)))
    P.append((18, stroke(t([(14, -52), (40, -66), (64, -46), (62, -18), (42, 0), (10, -4)]), ws, smooth=True)))

    # e again, tipped the other way
    t = place(694, -6, lc, -5)
    P.append((19, stroke(t([(6, -34), (58, -40), (56, -62), (34, -74), (12, -60), (4, -30), (16, -8), (40, -2), (70, -16)]), ws, ws * 0.8, smooth=True, cut0=10, end="point", size=1.1)))

    # L: the last one. A slanted top, and a foot that runs out into the big arrow
    t = place(766, 0, 1.14, 5)
    P.append((20, stroke(t([(18, -128), (20, -10)]), w, cut0=-28)))
    P.append((20, stroke(t([(8, -10), (70, -12), (128, -4)]), w, w * 0.9, smooth=True, end="arrow", size=1.35)))
    return P

# ---------------------------------------------------------------------------------------------------- painting
def paint(doc, by=None, seed=3):
    """Draw the word into a gen_tag.Doc. by: the word "by" as a shape, placed by the caller's function by(left, mid_y)."""
    rnd = random.Random(seed)
    parts = sorted(word(), key=lambda p: p[0])
    # parts with the same z belong together (one letter)
    groups = {}
    for z, g in parts: groups.setdefault(z, []).append(g)
    shapes = [(z, unary_union(gs).buffer(0.4, **MITRE).buffer(-0.4, **MITRE)) for z, gs in sorted(groups.items())]
    OUT = 4.6
    outl = [(z, g.buffer(OUT, **MITRE)) for z, g in shapes]
    allout = unary_union([o for _, o in outl])
    steps = 28; DX, DY = 13.0, 15.0
    block = unary_union([affinity.translate(allout, DX * t / steps, DY * t / steps) for t in range(steps + 1)]).simplify(0.3)
    field = block.buffer(4.2, **MITRE)
    bb = field.bounds; cx = (bb[0] + bb[2]) / 2; cy = (bb[1] + bb[3]) / 2
    rx = (bb[2] - bb[0]) / 2; ry = (bb[3] - bb[1]) / 2
    miny = min(g.bounds[1] for _, g in shapes); maxy = max(g.bounds[3] for _, g in shapes)

    # behind it all: a cloud of bubbles, and paint flung off it
    bubbles = []
    for k in range(44):
        a = 2 * math.pi * k / 44 + rnd.uniform(-0.05, 0.05); reach = rnd.uniform(-10, 14)
        bubbles.append(Point(cx + math.cos(a) * (rx + reach - 34), cy + math.sin(a) * (ry * 0.52 + reach * 0.3)).buffer(rnd.uniform(12, 22)))
    oval = affinity.scale(Point(cx, cy).buffer(1, 48), rx - 26, ry * 0.55)
    cloud = unary_union(bubbles + [oval]).buffer(5).buffer(-5)
    cb = cloud.bounds
    drops = [Point(cx + math.cos(a) * (rx + rnd.uniform(4, 24)), cy + math.sin(a) * (ry * 0.5 + rnd.uniform(16, 26))).buffer(rnd.uniform(2.5, 5.5))
             for a in (rnd.uniform(0, 2 * math.pi) for _ in range(18))]

    sky = doc.grad("bc", cb[1], cb[3], (("0", "#7b2cff"), ("1", "#2a0f8f")))
    fade = doc.grad("bf", miny, maxy, (("0", "#fffbd0"), ("0.18", "#fff04a"), ("0.45", "#ffb300"), ("0.72", "#ff5a1f"), ("1", "#f0145a")))
    sidec = doc.grad("bs", miny, maxy + DY, (("0", "#35e6ff"), ("0.6", "#1489ff"), ("1", "#0a3fd0")))
    INK = "#0a0714"
    doc.add(cloud.buffer(4), "#12063a")
    doc.add(cloud, sky)
    doc.add(unary_union(drops), "#7b2cff")
    spots = [Point(rnd.uniform(cb[0] + 20, cb[2] - 20), rnd.choice((cb[1] + rnd.uniform(8, 20), cb[3] - rnd.uniform(8, 20)))).buffer(rnd.uniform(2.5, 6)) for _ in range(22)]
    doc.add(unary_union(spots).intersection(cloud.buffer(-5)), "#c9a2ff", ' fill-opacity="0.55"')
    doc.add(field, "#ffffff")
    doc.add(block, INK)
    doc.add(block.difference(allout).buffer(-1.4, **MITRE), sidec)

    band_y = miny + (maxy - miny) * 0.5
    for (z, g), (_, o) in zip(shapes, outl):
        doc.add(o, INK); doc.add(g, fade)
        inner = g.buffer(-1.7, **MITRE)
        b = g.bounds
        # fill-in: bubbles low down, a hard shine line through the middle of the tall letters
        bub = [Point(rnd.uniform(b[0], b[2]), rnd.uniform(b[1] + (b[3] - b[1]) * 0.55, b[3])).buffer(rnd.uniform(2.5, 5.5)) for _ in range(6)]
        doc.add(unary_union(bub).intersection(inner), "#ffe07a", ' fill-opacity="0.6"')
        # light catches the top left edges, the bottom right ones go dark
        doc.add(inner.difference(affinity.translate(inner, 2.8, 2.8)).buffer(-0.15), "#ffffff", ' fill-opacity="0.95"')
        doc.add(inner.difference(affinity.translate(inner, -2.3, -2.3)).buffer(-0.15), "#9c0036", ' fill-opacity="0.6"')
    # shines
    def glint(c, r):
        pts = []
        for i in range(8):
            a = math.pi * i / 4; rr = r if i % 2 == 0 else r * 0.2
            pts.append((c[0] + rr * math.sin(a), c[1] - rr * math.cos(a)))
        return unary_union([Polygon(pts), Point(c).buffer(r * 0.3)])
    tall = [g for z, g in shapes if g.bounds[3] - g.bounds[1] > 95 and 10 <= z < 50]
    for g in tall[:5]:
        b = g.bounds
        doc.add(glint((b[0] + (b[2] - b[0]) * 0.32, b[1] + (b[3] - b[1]) * 0.16), 11), "#ffffff")
    for (sx, sy, r) in (((cb[0] + cb[2]) / 2 - 20, cb[1] + 12, 14), (cb[2] - 70, cb[1] + 22, 12), (cb[0] + 80, cb[3] - 12, 10), (cb[2] - 200, cb[3] - 10, 9)):
        pts = []
        for i in range(8):
            a = 0.25 + math.pi * i / 4; rr = r if i % 2 == 0 else r * 0.27
            pts.append((sx + rr * math.sin(a), sy - rr * math.cos(a)))
        st = Polygon(pts)
        doc.add(st.buffer(3, join_style=1), INK); doc.add(st, "#ffffff")
    if by:
        dj = unary_union([g for z, g in shapes if z in (10, 11)]).bounds
        shape = by(cb[0] - 2, (dj[1] + dj[3]) / 2)
        doc.add(shape.buffer(4.6, join_style=1), "#000000"); doc.add(shape, "#ffffff")
