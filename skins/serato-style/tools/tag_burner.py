"""A burner: heavy letters built by hand from thick tapered bars. The bars cross inside each letter, the letters
lean on each other and overlap into one mass, and the loose ends run out into blades and arrows.
Used by gen_tag.py (--style burner); no font needed for the letters.

Drawing units: the tall letters are 100 high, the baseline is y = 0, y runs down.
"""
import math, random
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
from shapely import affinity
from tag_bars import stroke, ring, place, MITRE

SCHEMES = {
    "fire": dict(fill=(("0", "#fff36b"), ("0.42", "#ffc400"), ("0.78", "#ff7a00"), ("1", "#ff3d1f")),
                 dark="#e8480a", light="#fffbd6", ink="#0b0612", block=(("0", "#59c8ff"), ("1", "#1f6fe8")),
                 block_lo="#0c1160", field="#ff2a2a", cloud=(("0", "#8a3cff"), ("1", "#3a14a8")), zone=("#ff3fa8", "#ff3fa8", "#a6ff2a")),
    "brave": dict(fill=(("0", "#d6ff5c"), ("0.5", "#9bea3a"), ("1", "#4fc94a")),
                  dark="#3fae6a", light="#f2ffc2", ink="#08202b", block=(("0", "#14586b"), ("1", "#0b3040")),
                  block_lo="#072330", field="#eaffff", cloud=(("0", "#8fe6ff"), ("1", "#2f9fe0")), zone=("#3fae6a", "#f2ff7a")),
    "plum": dict(fill=(("0", "#ff8ad8"), ("0.45", "#c23aa6"), ("1", "#7a1f86")),
                 dark="#5e1470", light="#ffd3f2", ink="#0d0410", block=(("0", "#1b1b22"), ("1", "#000000")),
                 block_lo="#000000", field="#ffc2f0", cloud=(("0", "#ffd23a"), ("1", "#ff8a1f")), zone=("#7a1f86", "#ff8ad8")),
}

# ---------------------------------------------------------------------------------------------------- letters
# A letter is a list of (bar, core, layer), drawn back to front; each bar keeps its own outline, so the crossings
# show. core = False: the bar runs out of the letter (a blade, a kick, an arrow) and does not count when the
# letters are pushed together. layer: -1 = runs under all the letters, 0 = with its letter, 1 = lies over them.
def _S(t, w): return [
    (stroke(t([(92, -42), (64, -8), (-8, 0), (-70, 14)]), w * 1.1, w * 0.62, cham=0.3, end="arrow", size=1.2, cut0=30), False, 0),
    (stroke(t([(18, -78), (86, -26)]), w * 1.1), True, 0),
    (stroke(t([(124, -116), (46, -94), (8, -60)]), w * 0.55, w * 1.12, cham=0.3, start="point", size=1.3, cut1=30), False, 0),
    (stroke(t([(76, -100), (44, -94), (8, -60)]), w, w * 1.12, cham=0.3, cut1=30), True, 0)]
def _o(t, w): return [
    (stroke(t([(62, -84), (92, -122)]), w * 0.75, w * 0.3, end="point", size=1.3), False, 0),
    (ring(t([(46, -104), (92, -66), (74, -2), (22, -2), (0, -52)]), w * 0.95, cham=0.25), True, 0)]
def _u(t, w): return [
    (stroke(t([(-26, -110), (6, -102), (10, -28), (32, -2), (62, -4), (82, -28)]), w * 0.9, w * 0.95, cham=0.25, start="point", size=0.9), True, 0),
    (stroke(t([(90, -112), (84, -10), (96, 20)]), w * 1.1, w * 0.5, cham=0.25, cut0=-25, end="point", size=1.2), True, 0)]
def _L(t, w): return [
    (stroke(t([(4, -16), (84, -14), (150, 2), (196, 14)]), w, w * 0.6, cham=0.25, end="arrow", size=1.15, start="point"), False, -1),
    (stroke(t([(-8, -18), (86, -18), (104, -52)]), w * 1.15, w * 0.8, cham=0.22, start="point", cut1=24), True, 0),
    (stroke(t([(24, -112), (28, 2)]), w * 1.25, w * 0.95, cut0=-26, cut1=10), True, 0),
    (stroke(t([(-44, -128), (-4, -112), (30, -108)]), w * 0.4, w * 0.8, cham=0.2, start="point", size=1.5), False, 0)]
def _R(t, w): return [
    (stroke(t([(40, -52), (66, -12), (118, 14), (146, 20)]), w, w * 0.5, cham=0.2, end="point", size=1.4), False, 0),
    (stroke(t([(-14, -94), (60, -106), (100, -78), (84, -48), (44, -38), (12, -40)]), w * 0.95, w * 0.85, cham=0.3, start="point", size=1.0), True, 0),
    (stroke(t([(20, -116), (16, 14)]), w * 1.2, w * 0.85, cut0=-22, cut1=20), True, 0)]
def _e(t, w): return [
    (stroke(t([(4, -46), (84, -56), (78, -88), (44, -108), (8, -82), (-2, -40), (18, -6), (52, 0), (96, -24)]), w * 0.88, w * 0.6, cham=0.3, cut0=12, end="point", size=1.3), True, 0)]
def _B(t, w): return [
    (stroke(t([(-18, 2), (50, 8), (96, -6), (104, -30), (84, -50), (30, -54)]), w * 0.9, w * 0.82, cham=0.3, start="point", size=0.9), True, 0),
    (stroke(t([(-14, -96), (56, -106), (90, -88), (82, -62), (30, -50)]), w * 0.9, w * 0.8, cham=0.3, start="point", size=0.9), True, 0),
    (stroke(t([(14, 14), (18, -104), (30, -124)]), w * 1.3, w * 0.95, cham=0.15, cut0=-16, end="arrow", size=0.95), True, 0)]
def _e2(t, w): return [
    (stroke(t([(40, -50), (128, -92)]), w * 0.7, w * 0.3, end="point", size=1.4), False, 1),
    (stroke(t([(4, -46), (84, -56), (78, -88), (44, -108), (8, -82), (-2, -40), (18, -6), (52, 0), (96, -24)]), w * 0.88, w * 0.6, cham=0.3, cut0=12, end="point", size=1.3), True, 0)]
def _Lend(t, w): return [
    (stroke(t([(40, -18), (96, -20), (150, -8), (196, -34)]), w * 1.1, w * 0.72, cham=0.25, end="arrow", size=1.3), False, 0),
    (stroke(t([(-8, -18), (84, -19)]), w * 1.15, w * 1.0, start="point"), True, 0),
    (stroke(t([(24, -112), (28, 2)]), w * 1.25, w * 0.95, cut0=-26, cut1=10), True, 0),
    (stroke(t([(-40, -126), (-4, -110), (30, -108)]), w * 0.4, w * 0.8, cham=0.2, start="point", size=1.5), False, 0)]

#          name  size  turn raise overlap bars
LETTERS = [("S", 1.00, -6, 0, 0, _S), ("o", 0.90, 8, -2, 26, _o), ("u", 0.90, -5, 2, 22, _u), ("L", 1.00, 5, 0, 20, _L),
           ("R", 1.00, -7, 2, 6, _R), ("e", 0.90, 8, -4, 34, _e), ("B", 1.00, -4, 2, 38, _B), ("e", 0.90, -7, -2, 20, _e2),
           ("L", 1.00, 5, 0, 12, _Lend)]
# blades that stand out behind the mass: (place along the word 0..1, start y, angle in degrees clockwise from right, length, width)
BLADES = [(0.05, -60, -150, 96, 22), (0.27, -70, -100, 62, 18), (0.47, -70, -62, 70, 20), (0.66, -70, -110, 60, 18), (0.93, -70, -36, 96, 22),
          (0.17, -20, 112, 52, 18), (0.40, -20, 70, 52, 18), (0.74, -20, 104, 50, 18), (0.90, -16, 50, 60, 16)]

def word(W=32):
    """[(name, [(bar, layer)])] with the letters pushed into each other, and the blades behind them."""
    out, x = [], 0.0
    for name, s, rot, up, ov, fn in LETTERS:
        bars = fn(place(0, -up, s, rot, lean=-12), W)
        core = unary_union([g for g, c, _ in bars if c]).bounds
        dx = x - ov - core[0]
        out.append((name, [(affinity.translate(g, dx, 0), ly) for g, _, ly in bars]))
        x = core[2] + dx
    blades = []
    for f, y, ang, ln, bw in BLADES:
        a = math.radians(ang); d = (math.cos(a), math.sin(a)); n = (-d[1], d[0]); p = (x * f, y)
        blades.append(Polygon([(p[0] + n[0] * bw / 2, p[1] + n[1] * bw / 2), (p[0] + d[0] * ln, p[1] + d[1] * ln),
                               (p[0] - n[0] * bw / 2, p[1] - n[1] * bw / 2)]))
    return out, blades

# ---------------------------------------------------------------------------------------------------- painting
def _star(c, r, rot=0.25):
    pts = []
    for i in range(8):
        a = rot + math.pi * i / 4; rr = r if i % 2 == 0 else r * 0.24
        pts.append((c[0] + rr * math.sin(a), c[1] - rr * math.cos(a)))
    return Polygon(pts)

def paint(doc, by=None, scheme="fire", seed=5, flat=False):
    C = SCHEMES[scheme]; rnd = random.Random(seed)
    letters, blades = word()
    OUT, IN = 5.0, 1.9
    # drawing groups, back to front: blades, bars that run under, each letter, bars that lie over
    groups = [blades, [b for _, bars in letters for b, ly in bars if ly == -1]]
    groups += [[b for b, ly in bars if ly == 0] for _, bars in letters]
    groups += [[b for _, bars in letters for b, ly in bars if ly == 1]]
    groups = [g for g in groups if g]
    sils = [unary_union(g).buffer(OUT, **MITRE) for g in groups]
    sil = unary_union(sils)
    DX, DY, steps = 5.0, 19.0, 30
    block = unary_union([affinity.translate(sil, DX * k / steps, DY * k / steps) for k in range(steps + 1)]).simplify(0.3)
    allb = unary_union([b for g in groups[1:] for b in g]).bounds
    miny, maxy = -112, 8
    fill = doc.grad("uf", miny, maxy, C["fill"])
    side = doc.grad("us", miny, maxy + DY, C["block"])
    sky = doc.grad("uc", miny - 30, maxy + 50, C["cloud"])
    whole = block.buffer(4.2, **MITRE)

    if not flat:
        edge = whole.exterior
        n = int(edge.length / 20)
        bubbles = [edge.interpolate((k + rnd.uniform(-0.3, 0.3)) * edge.length / n).buffer(rnd.uniform(4, 9)) for k in range(n)]
        body = whole.buffer(24).buffer(-26)                      # fills the bays between the blades
        cloud = unary_union(bubbles + [whole, body]).buffer(3).buffer(-3)
        doc.add(cloud.buffer(3.0), C["ink"])
        doc.add(cloud, sky)
        doc.add(whole, C["field"])
    doc.add(block, C["ink"])
    faces = block.difference(sil).buffer(-1.2, **MITRE)
    doc.add(faces, side)
    if not flat:
        # the sides are striped along the way they run back
        bb = block.bounds; stripes = []
        ln = math.hypot(DX, DY); d = (DX / ln, DY / ln); nrm = (-d[1], d[0])
        k = -400
        while k < 1400:
            o = (bb[0] + nrm[0] * k, bb[1] + nrm[1] * k)
            stripes.append(Polygon([(o[0] - d[0] * 400, o[1] - d[1] * 400), (o[0] + d[0] * 600, o[1] + d[1] * 600),
                                    (o[0] + d[0] * 600 + nrm[0] * 3.2, o[1] + d[1] * 600 + nrm[1] * 3.2),
                                    (o[0] - d[0] * 400 + nrm[0] * 3.2, o[1] - d[1] * 400 + nrm[1] * 3.2)]))
            k += 8.5
        doc.add(unary_union(stripes).intersection(faces), C["block_lo"])

    x0, x1 = allb[0], allb[2]
    zones = []                                                   # slanted zones of the second and third colour
    if not flat:
        k = 0
        for zx in range(int(x0) - 10, int(x1) + 40, 150):
            zones.append((Polygon([(zx, miny - 40), (zx + 46, miny - 40), (zx - 14, maxy + 60), (zx - 60, maxy + 60)]), C["zone"][k % len(C["zone"])])); k += 1
    for g, s in zip(groups, sils):
        doc.add(s, C["ink"])
        for b in g:
            doc.add(b.buffer(IN, **MITRE), C["ink"])
            doc.add(b, fill)
            if flat: continue
            inner = b.buffer(-1.5, **MITRE)
            for zshape, zc in zones:
                doc.add(zshape.intersection(inner), zc, ' fill-opacity="0.7"')
            bb = b.bounds
            dots = [Point(rnd.uniform(bb[0], bb[2]), rnd.uniform(bb[1], bb[3])).buffer(rnd.uniform(1.6, 3.6)) for _ in range(5)]
            doc.add(unary_union(dots).intersection(inner.buffer(-2)), C["light"], ' fill-opacity="0.8"')
            doc.add(inner.difference(affinity.translate(inner, -2.6, -3.0)).buffer(-0.1), C["dark"], ' fill-opacity="0.75"')
            doc.add(inner.difference(affinity.translate(inner, 2.2, 2.6)).buffer(-0.1), "#ffffff")
    if flat: return
    for f, y, r in ((0.07, -96, 13), (0.31, -112, 10), (0.55, -104, 12), (0.80, -108, 10), (0.97, -60, 13), (0.44, 2, 9)):
        st = _star((x0 + (x1 - x0) * f, y), r)
        doc.add(st.buffer(2.2, join_style=1), C["ink"]); doc.add(st, "#ffffff")
    if by:
        # the tag rests on the head of the arrow that runs out of the S, clear of the S itself
        bars = letters[0][1]; arrow = bars[0][0]
        s_left = min(g.bounds[0] for g, _ in bars[1:])
        geoms = arrow.geoms if hasattr(arrow, "geoms") else [arrow]
        barb = min(y for g in geoms for x, y in g.exterior.coords if x < arrow.bounds[0] + 70)
        shape = by(0, -100)
        shape = affinity.translate(shape, s_left - 20 - shape.bounds[2], barb + 16 - shape.bounds[3])
        doc.add(shape.buffer(4.2, join_style=1), "#000000"); doc.add(shape, "#ffffff")
