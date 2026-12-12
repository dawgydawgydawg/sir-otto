#!/usr/bin/env python3
"""Draw the top bar's graffiti pieces as plain SVG (paths + gradients only, so Qt's SVG renderer can draw them).

  title      the app's name, "sir-otto", as a plain white wordmark in the font given (a heavy lower-case sans);
             --picture adds a picture to its right (a PNG, embedded in the SVG)
  signature  "by SOUL REBEL", a graffiti piece

For the piece, letter skeletons come from an open-licensed font; everything else (bounce, overlaps, outline,
block 3D, fade, highlights, halo, drips, arrows, stars) is built here with polygon geometry.
usage: gen_tag.py <title|signature> <letters.ttf> <out.svg> [--by <handwriting.ttf>] [--picture <file.png>]
"""
import base64, math, struct, sys, random
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from shapely.geometry import Polygon, MultiPolygon, Point, LineString, box
from shapely.ops import unary_union
from shapely import affinity

def flatten(font, ch, steps=6):
    gs = font.getGlyphSet(); name = font.getBestCmap()[ord(ch)]
    pen = DecomposingRecordingPen(gs); gs[name].draw(pen)
    contours, cur, start = [], [], None
    def quad(p0, p1, p2):
        return [((1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0], (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1])
                for t in (i/steps for i in range(1, steps+1))]
    def cubic(p0, p1, p2, p3):
        return [((1-t)**3*p0[0] + 3*(1-t)**2*t*p1[0] + 3*(1-t)*t*t*p2[0] + t**3*p3[0],
                 (1-t)**3*p0[1] + 3*(1-t)**2*t*p1[1] + 3*(1-t)*t*t*p2[1] + t**3*p3[1])
                for t in (i/steps for i in range(1, steps+1))]
    for op, args in pen.value:
        if op == "moveTo": cur = [args[0]]
        elif op == "lineTo": cur.append(args[0])
        elif op == "qCurveTo":
            pts = list(args)
            if pts[-1] is None:      # closed all-off-curve contour
                pts = pts[:-1]; first = ((pts[-1][0]+pts[0][0])/2, (pts[-1][1]+pts[0][1])/2); cur = [first]; pts.append(first)
            p0 = cur[-1]
            for i in range(len(pts) - 1):
                c = pts[i]; nxt = pts[i+1]
                end = nxt if i == len(pts) - 2 else ((c[0]+nxt[0])/2, (c[1]+nxt[1])/2)
                cur += quad(p0, c, end); p0 = end
        elif op == "curveTo": cur += cubic(cur[-1], *args)
        elif op in ("closePath", "endPath"):
            if len(cur) > 2: contours.append(cur)
            cur = []
    polys = [Polygon(c).buffer(0) for c in contours]
    signed = [sum(c[i][0]*c[(i+1) % len(c)][1] - c[(i+1) % len(c)][0]*c[i][1] for i in range(len(c))) for c in contours]
    big = max(range(len(polys)), key=lambda i: abs(signed[i]))
    outer = unary_union([p for p, s in zip(polys, signed) if (s > 0) == (signed[big] > 0)])
    holes = [p for p, s in zip(polys, signed) if (s > 0) != (signed[big] > 0)]
    g = outer.difference(unary_union(holes)) if holes else outer
    adv = font["hmtx"][name][0]
    return g, adv

def path(geom, prec=2):
    if geom.is_empty: return ""
    geoms = geom.geoms if hasattr(geom, "geoms") else [geom]
    d = []
    for p in geoms:
        if p.geom_type != "Polygon": continue
        for ring in [p.exterior] + list(p.interiors):
            pts = list(ring.coords)[:-1]
            d.append("M" + " L".join(f"{x:.{prec}f},{y:.{prec}f}" for x, y in pts) + "Z")
    return "".join(d)

def star(cx, cy, r, r2=None, n=4, rot=0):
    r2 = r2 or r * 0.28
    pts = []
    for i in range(n * 2):
        a = rot + math.pi * i / n; rr = r if i % 2 == 0 else r2
        pts.append((cx + rr * math.sin(a), cy - rr * math.cos(a)))
    return Polygon(pts)

def arrow(x0, y0, length, w, head_w, head_l, angle=0):
    a = Polygon([(0, -w/2), (length - head_l, -w/2), (length - head_l, -head_w/2), (length, 0),
                 (length - head_l, head_w/2), (length - head_l, w/2), (0, w/2)])
    return affinity.translate(affinity.rotate(a, angle, origin=(0, 0)), x0, y0)

def crown(cx, cy, w, h, rot=0):
    pts = [(-w/2, h/2), (-w/2, -h*0.25), (-w*0.25, h*0.12), (0, -h/2), (w*0.25, h*0.12), (w/2, -h*0.25), (w/2, h/2)]
    c = unary_union([Polygon(pts)] + [Point(x, y).buffer(w * 0.075) for x, y in ((-w/2, -h*0.25), (0, -h/2), (w/2, -h*0.25))])
    return affinity.translate(affinity.rotate(c, rot, origin=(0, 0)), cx, cy)

def glint(cx, cy, r):
    return unary_union([star(cx, cy, r, r * 0.2), Point(cx, cy).buffer(r * 0.32)])

def drip(x, y, length, w):
    return unary_union([box(x - w/2, y - 1, x + w/2, y + length), Point(x, y + length).buffer(w * 0.62)])

# per piece. style: per character of the text (rotation deg, scale, raise, squeeze into the previous letter);
# drips: (letter, where across it 0..1, length, width); glints: (letter, x 0..1, y 0..1, radius). Letters count without spaces.
PIECES = {
    # "DJ" is small: capital letters at the height of the lower-case ones.
    "signature": dict(
        text="DJ SouL RebeL", gaps={2: 14, 7: 28},
        style={0: (-6, 0.74, 0, 0), 1: (5, 0.74, -2, 6),
               3: (-8, 1.2, 3, 0), 4: (5, 1.06, -3, 10), 5: (-5, 1.06, 3, 9), 6: (7, 1.1, -2, 9),
               8: (-7, 1.18, 3, 0), 9: (5, 1.06, -3, 9), 10: (-6, 1.06, 4, 8), 11: (5, 1.06, -3, 8), 12: (-7, 1.14, 2, 8)},
        arrows=("right",), crown=False,
        drips=((3, 0.45, 15, 8), (5, 0.3, 11, 7), (7, 0.55, 13, 8), (9, 0.4, 16, 8)),
        glints=((2, 0.62, 0.1, 13), (6, 0.2, 0.12, 12), (10, 0.16, 0.14, 10), (4, 0.25, 0.2, 7))),
}

def word_shape(font, text, cap, lean=0, gap=0):
    """A word in a font's own shapes, as one geometry: baseline at y = 0, y down, starting at x = 0."""
    k = cap / (getattr(font["OS/2"], "sCapHeight", 0) or 0.7 * font["head"].unitsPerEm)
    parts, x = [], 0.0
    for ch in text:
        if ch == " ":
            x += cap * 0.38; continue
        g, adv = flatten(font, ch)
        parts.append(affinity.translate(affinity.scale(g, k, -k, origin=(0, 0)), x, 0)); x += adv * k + gap
    w = unary_union(parts)
    return affinity.skew(w, xs=lean, origin=(0, 0)) if lean else w

def png_size(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "the picture must be a PNG"
    return struct.unpack(">II", data[16:24])

def wordmark(fontfile, text="sir-otto", picture=None):
    """The name in white, in the font's own letters set a little tight; the picture, if any, to its right."""
    H = 200.0                                    # the bar's height in drawing units; the picture fills it
    font = TTFont(fontfile)
    asc = 84.0                                   # height of the tall letters
    w = word_shape(font, text, asc, gap=-1.5)
    b = w.bounds
    w = affinity.translate(w, 2 - b[0], (H - (b[3] - b[1])) / 2 - b[1] + 3)
    width = w.bounds[2] + 2
    image = ""
    if picture:
        data = open(picture, "rb").read()
        pw, ph = png_size(data)
        iw = H * pw / ph
        image = (f'<image x="{width + 12:.1f}" y="0" width="{iw:.1f}" height="{H:.1f}" '
                 f'xlink:href="data:image/png;base64,{base64.b64encode(data).decode()}"/>')
        width += 12 + iw
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'viewBox="0 0 {width:.1f} {H:.1f}" width="{width:.1f}" height="{H:.1f}">'
           f'<path d="{path(w.simplify(0.05), 1)}" fill="#ffffff" fill-rule="evenodd"/>' + image + "</svg>")
    return svg, (0, 0, width, H)

def build(piece, fontfile, by_font=None, picture=None):
    if piece == "title":
        return wordmark(fontfile, picture=picture)
    spec = PIECES[piece]
    font = TTFont(fontfile); upm = font["head"].unitsPerEm
    rnd = random.Random(7)
    CAP = 100.0                      # working size: cap height 100 units
    capu = getattr(font["OS/2"], "sCapHeight", 0) or 0.7 * upm
    k = CAP / capu
    text, style = spec["text"], spec["style"]
    letters, x, word_gap = [], 0.0, None
    for i, ch in enumerate(text):
        if ch == " ":
            x += spec.get("gaps", {}).get(i, 30); word_gap = len(letters); continue
        g, adv = flatten(font, ch)
        rot, sc, up, squeeze = style[i]
        g = affinity.scale(g, k * sc, -k * sc, origin=(0, 0))          # y down
        g = affinity.skew(g, xs=-9, origin=(0, 0))                      # lean forward
        x -= squeeze
        minx, miny, maxx, maxy = g.bounds
        g = affinity.translate(g, x - minx, -up)
        g = affinity.rotate(g, rot, origin=g.centroid)
        letters.append(g.buffer(1.2).buffer(-1.2))                       # soften the font's sharp corners a little
        x = g.bounds[2]
    # paint details that are part of the letters: arrows off the ends, drips
    sb = letters[0].bounds
    if "right" in spec["arrows"]:
        lb = letters[-1].bounds
        letters[-1] = unary_union([letters[-1], arrow(lb[2] - 26, lb[3] - 13, 92, 17, 46, 40, angle=-7)]).buffer(2).buffer(-2)
    if "left" in spec["arrows"]:
        letters[0] = unary_union([letters[0], arrow(sb[0] + 20, sb[3] - 12, 58, 15, 40, 34, angle=172)]).buffer(2).buffer(-2)
    for idx, fx, ln, w in spec["drips"]:
        b = letters[idx].bounds
        xx = b[0] + (b[2] - b[0]) * fx
        col = LineString([(xx, b[1]), (xx, b[3] + 5)]).intersection(letters[idx])
        if col.is_empty: continue
        yb = col.bounds[3]
        letters[idx] = unary_union([letters[idx], drip(xx, yb - 3, ln, w)]).buffer(1.5).buffer(-1.5)

    OW = 5.5                                      # outline
    outl = [g.buffer(OW, join_style=1) for g in letters]
    word = unary_union(outl)
    DX, DY, steps = 15.0, 13.0, 30
    block = unary_union([affinity.translate(word, DX * t / steps, DY * t / steps) for t in range(steps + 1)]).simplify(0.3)
    block_side = unary_union([affinity.translate(word, DX * t / steps, DY * t / steps) for t in range(1, steps + 1)]).difference(word)
    halo = block.buffer(4.5, join_style=1)
    halo2 = halo.buffer(3.2, join_style=1)
    # stars / sparkles around the piece
    hb = halo2.bounds
    if word_gap is not None:
        gapx = (letters[word_gap - 1].bounds[2] + letters[word_gap].bounds[0]) / 2
        stars = [star(gapx + 3, -60, 25, 6.5, rot=0.2), star(hb[2] - 64, hb[1] + 24, 15, 4, rot=0.3),
                 star(gapx - 6, 16, 9, 2.6), star(hb[2] - 22, hb[1] + 50, 9, 2.6), star(hb[0] + 12, hb[3] - 20, 9, 2.6)]
    else:
        stars = [star(hb[0] + 12, hb[3] - 20, 9, 2.6)]
    star_out = [s.buffer(3.4, join_style=1) for s in stars]
    extra_out = list(star_out)
    crn = None
    if spec["crown"]:
        crn = crown(sb[0] + 14, sb[1] + 6, 46, 28, rot=-20)
        crn_out = crn.buffer(4.2, join_style=1)
        extra_out.append(crn_out)
        halo2 = unary_union([halo2, crn_out.buffer(7.7, join_style=1)]); halo = unary_union([halo, crn_out.buffer(4.5, join_style=1)])
    # glints on the top-left shoulders of a few letters
    glints = []
    for idx, fx, fy, r in spec["glints"]:
        b = letters[idx].bounds
        glints.append(glint(b[0] + (b[2]-b[0]) * fx, b[1] + (b[3]-b[1]) * fy, r))
    # "by", written with a marker, in front of the small "DJ"
    by = None
    if by_font:
        by = word_shape(TTFont(by_font), "by", 62, lean=-8, gap=2)
        by = affinity.rotate(by, -9, origin=(0, 0))
        bb = by.bounds
        dj = unary_union(letters[:2]).bounds
        by = affinity.translate(by, hb[0] - 12 - bb[2], (dj[1] + dj[3]) / 2 - (bb[1] + bb[3]) / 2 + 2)
        by_out = by.buffer(4.6, join_style=1)
        extra_out.append(by_out)

    miny = min(g.bounds[1] for g in letters); maxy = max(g.bounds[3] for g in letters)
    out = []
    P = lambda geom, fill, extra="": out.append(f'<path d="{path(geom.simplify(0.12), 1)}" fill="{fill}" fill-rule="evenodd"{extra}/>') if not geom.is_empty else None
    P(halo2.simplify(0.2), "#12b5ff")
    P(halo.simplify(0.2), "#ffffff")
    P(block, "#000000")
    P(block_side.buffer(-1.6), "url(#side)")
    for g, o in zip(letters, outl):
        P(o, "#000000")
        P(g, "url(#fade)")
        inner = g.buffer(-2.0)
        # bubbles low in the letter, a classic fill
        b = g.bounds; dots = []
        for _ in range(5):
            cx = rnd.uniform(b[0], b[2]); cy = rnd.uniform(b[1] + (b[3]-b[1]) * 0.6, b[3]); r = rnd.uniform(4, 8)
            dots.append(Point(cx, cy).buffer(r))
        P(unary_union(dots).intersection(inner), "#ffd23c", ' fill-opacity="0.5"')
        # highlight rim along the top-left edges
        rim = inner.difference(affinity.translate(inner, 3.6, 3.6))
        rim = rim.intersection(affinity.translate(inner, -40, -40).union(inner)).buffer(-0.25)
        P(rim, "#ffffff", ' fill-opacity="0.92"')
        # low light along the bottom-right edges
        low = inner.difference(affinity.translate(inner, -2.6, -2.6)).buffer(-0.2)
        P(low, "#b3003c", ' fill-opacity="0.55"')
    for gl in glints:
        P(gl, "#ffffff")
    if crn is not None:
        P(crn_out, "#000000"); P(crn, "url(#gold)")
        P(crn.buffer(-2.2).difference(affinity.translate(crn.buffer(-2.2), 2.4, 2.4)), "#ffffff", ' fill-opacity="0.9"')
    for s, so in zip(stars, star_out):
        P(so, "#000000"); P(s, "#ffffff")
    if by is not None:
        P(by_out, "#000000"); P(by, "#ffffff")
    allg = unary_union([halo2] + extra_out)
    x0, y0, x1, y1 = allg.bounds
    pad = 3
    x0 -= pad; y0 -= pad; x1 += pad; y1 += pad
    image = ""
    if picture:                      # to the right, as tall as the piece, standing on its bottom edge
        data = open(picture, "rb").read()
        pw, ph = png_size(data)
        h = y1 - y0; w = h * pw / ph
        image = (f'<image x="{x1 - 4:.1f}" y="{y0:.1f}" width="{w:.1f}" height="{h:.1f}" '
                 f'xlink:href="data:image/png;base64,{base64.b64encode(data).decode()}"/>')
        x1 += w - 4
    vb = (x0, y0, x1 - x0, y1 - y0)
    defs = (f'<defs><linearGradient id="fade" gradientUnits="userSpaceOnUse" x1="0" y1="{miny:.1f}" x2="0" y2="{maxy:.1f}">'
            '<stop offset="0" stop-color="#fff66e"/><stop offset="0.3" stop-color="#ffd000"/>'
            '<stop offset="0.58" stop-color="#ff8a00"/><stop offset="0.82" stop-color="#ff3d1f"/>'
            '<stop offset="1" stop-color="#f0145a"/></linearGradient>'
            '<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff66e"/>'
            '<stop offset="1" stop-color="#ffa800"/></linearGradient>'
            f'<linearGradient id="side" gradientUnits="userSpaceOnUse" x1="0" y1="{miny:.1f}" x2="0" y2="{maxy + DY:.1f}">'
            '<stop offset="0" stop-color="#27c4ff"/><stop offset="1" stop-color="#0057d9"/></linearGradient></defs>')
    # Mixxx replaces an SVG's viewBox with one that starts at 0,0, so the drawing is moved to start there
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'viewBox="0 0 {vb[2]:.1f} {vb[3]:.1f}" width="{vb[2]:.1f}" height="{vb[3]:.1f}">' + defs
           + f'<g transform="translate({-vb[0]:.1f},{-vb[1]:.1f})">' + "".join(out) + image + "</g></svg>")
    return svg, vb

# ---------------------------------------------------------------------------------------------------------
# Three more styles for the signature (--style piece | wild | 3d). The first one above is "classic".
TEXT = "DJ SouL RebeL"          # characters 0-12; letters (no spaces) 0-10: D J S o u L R e b e L
GAPS = {2: 14, 7: 26}

def lay(font, style, lean=-9, soft=1.2, cap=100.0):
    """The letters of TEXT, each turned, sized, raised and pushed into the one before: (rot, scale, raise, squeeze)."""
    k = cap / (getattr(font["OS/2"], "sCapHeight", 0) or 0.7 * font["head"].unitsPerEm)
    letters, x = [], 0.0
    for i, ch in enumerate(TEXT):
        if ch == " ":
            x += GAPS[i]; continue
        g, adv = flatten(font, ch)
        rot, sc, up, squeeze = style[i]
        g = affinity.scale(g, k * sc, -k * sc, origin=(0, 0))
        g = affinity.skew(g, xs=lean, origin=(0, 0))
        x -= squeeze
        g = affinity.translate(g, x - g.bounds[0], -up)
        g = affinity.rotate(g, rot, origin=g.centroid)
        letters.append(g.buffer(soft).buffer(-soft) if soft else g.buffer(0))
        x = g.bounds[2]
    return letters

def corner(g, sx, sy):
    """The point of a shape furthest in a direction: (-1, 1) = bottom left (y runs down)."""
    polys = g.geoms if hasattr(g, "geoms") else [g]
    return max((p for poly in polys for p in poly.exterior.coords), key=lambda p: sx * p[0] + sy * p[1])

def spike(p, ang, length, w, head=0):
    """A tapering point out of p, or with head > 0 a bar with an arrow head. Angle in degrees, clockwise from right."""
    a = math.radians(ang); d = (math.cos(a), math.sin(a)); n = (-d[1], d[0])
    b0 = (p[0] - d[0] * w * 0.7, p[1] - d[1] * w * 0.7)
    if not head:
        tip = (p[0] + d[0] * length, p[1] + d[1] * length)
        return Polygon([(b0[0] + n[0] * w / 2, b0[1] + n[1] * w / 2), tip, (b0[0] - n[0] * w / 2, b0[1] - n[1] * w / 2)])
    return arrow(b0[0], b0[1], length + w * 0.7, w * 0.55, head, head * 0.9, angle=ang)

def by_word(by_font, left, mid_y, cap=62, text="by"):
    by = word_shape(TTFont(by_font), text, cap, lean=-8, gap=2)
    by = affinity.rotate(by, -9, origin=(0, 0))
    bb = by.bounds
    return affinity.translate(by, left - 12 - bb[2], mid_y - (bb[1] + bb[3]) / 2 + 2)

class Doc:
    def __init__(self): self.out, self.defs, self.geoms = [], [], []
    def add(self, geom, fill, extra="", tol=0.12):
        if geom is None or geom.is_empty: return
        self.geoms.append(geom)
        self.out.append(f'<path d="{path(geom.simplify(tol), 1)}" fill="{fill}" fill-rule="evenodd"{extra}/>')
    def grad(self, name, y0, y1, stops, x0=0, x1=0):
        self.defs.append(f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{x0:.1f}" y1="{y0:.1f}" '
                         f'x2="{x1:.1f}" y2="{y1:.1f}">'
                         + "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops) + "</linearGradient>")
        return f"url(#{name})"
    def svg(self, pad=3):
        x0, y0, x1, y1 = unary_union(self.geoms).bounds
        x0 -= pad; y0 -= pad; x1 += pad; y1 += pad
        vb = (x0, y0, x1 - x0, y1 - y0)
        return ('<svg xmlns="http://www.w3.org/2000/svg" '
                f'viewBox="0 0 {vb[2]:.1f} {vb[3]:.1f}" width="{vb[2]:.1f}" height="{vb[3]:.1f}"><defs>'
                + "".join(self.defs) + f'</defs><g transform="translate({-x0:.1f},{-y0:.1f})">' + "".join(self.out)
                + "</g></svg>"), vb

def block_of(word, dx, dy, steps=30):
    return unary_union([affinity.translate(word, dx * t / steps, dy * t / steps) for t in range(steps + 1)]).simplify(0.3)

def piece_style(fontfile, by_font=None):
    """A piece: sharp letters with arrows, a green fill with blocks of darker and lighter green, a dark outline
    and block 3D, and a light blue cloud with drops and chips of colour behind it."""
    rnd = random.Random(21); doc = Doc()
    L = sharp_letters(fontfile, wild=False); M = MITRE
    DARK = "#0c2b3a"
    outl = [g.buffer(5.5, **M) for g in L]
    word = unary_union(outl)
    block = block_of(word, 15, 17)
    wb = block.bounds; cx = (wb[0] + wb[2]) / 2; cy = (wb[1] + wb[3]) / 2
    rx = (wb[2] - wb[0]) / 2; ry = (wb[3] - wb[1]) / 2
    # the cloud: an uneven ring of bubbles round the word, and drops flung off it
    bubbles = []
    for k in range(40):
        a = 2 * math.pi * k / 40 + rnd.uniform(-0.05, 0.05)
        reach = rnd.uniform(-8, 22)
        bubbles.append(Point(cx + math.cos(a) * (rx + reach - 14), cy + math.sin(a) * (ry + reach * 0.6 - 4)).buffer(rnd.uniform(14, 30)))
    oval = affinity.scale(Point(cx, cy).buffer(1, 48), rx - 4, ry + 2)
    cloud = unary_union(bubbles + [oval]).buffer(5).buffer(-5)
    cb = cloud.bounds
    drops = []
    for _ in range(16):
        a = rnd.uniform(0, 2 * math.pi)
        drops.append(Point(cx + math.cos(a) * (rx + rnd.uniform(26, 44)), cy + math.sin(a) * (ry + rnd.uniform(18, 30))).buffer(rnd.uniform(2.5, 6)))
    chips = []
    for _ in range(9):
        a = rnd.uniform(0, 2 * math.pi)
        c = (cx + math.cos(a) * (rx + rnd.uniform(10, 34)), cy + math.sin(a) * (ry + rnd.uniform(8, 24)))
        chips.append(affinity.rotate(Polygon([(c[0] - 7, c[1] + 5), (c[0] + 7, c[1] + 4), (c[0] + 1, c[1] - 8)]), rnd.uniform(0, 360), origin=c))
    miny = min(g.bounds[1] for g in L); maxy = max(g.bounds[3] for g in L)
    sky = doc.grad("pc", cb[1], cb[3], (("0", "#c9f1ff"), ("0.5", "#6fcdf7"), ("1", "#2f9fe6")))
    fade = doc.grad("pf", miny, maxy, (("0", "#eaff7a"), ("0.35", "#b9f04f"), ("0.7", "#7fdc55"), ("1", "#4fc46a")))
    sidec = doc.grad("ps", miny, maxy + 17, (("0", "#1f6f7a"), ("1", "#0f3b4c")))
    doc.add(cloud, sky)
    doc.add(unary_union(drops), "#6fcdf7")
    doc.add(unary_union(chips), "#6a4fd6")
    doc.add(block, DARK)
    doc.add(block.difference(word).buffer(-1.6), sidec)
    band0 = miny + (maxy - miny) * 0.5
    for g, o in zip(L, outl):
        doc.add(o, DARK); doc.add(g, fade)
        inner = g.buffer(-2.0, **M)
        b = g.bounds
        # a darker band through the middle, then blocks of darker and lighter green
        band = Polygon([(b[0] - 4, band0 - 3), (b[2] + 4, band0 - 11), (b[2] + 4, band0 + 13), (b[0] - 4, band0 + 21)])
        doc.add(band.intersection(inner), "#3fb56c", ' fill-opacity="0.55"')
        dark, lite = [], []
        for k in range(10):
            w, h = rnd.uniform(6, 15), rnd.uniform(5, 11)
            c = (rnd.uniform(b[0], b[2]), rnd.uniform(b[1], b[3]))
            r = affinity.rotate(box(c[0] - w / 2, c[1] - h / 2, c[0] + w / 2, c[1] + h / 2), rnd.uniform(-12, 12), origin=c)
            (dark if k % 2 else lite).append(r)
        doc.add(unary_union(dark).intersection(inner), "#2f9f66", ' fill-opacity="0.7"')
        doc.add(unary_union(lite).intersection(inner), "#f4ffb8", ' fill-opacity="0.7"')
        doc.add(inner.difference(affinity.translate(inner, 3.0, 3.0)).buffer(-0.2), "#f7ffd0", ' fill-opacity="0.95"')
        doc.add(inner.difference(affinity.translate(inner, -2.4, -2.4)).buffer(-0.2), "#1f7a55", ' fill-opacity="0.6"')
    for idx, fx, fy, r in ((2, 0.55, 0.12, 12), (6, 0.25, 0.12, 12), (10, 0.2, 0.16, 10)):
        b = L[idx].bounds
        doc.add(glint(b[0] + (b[2] - b[0]) * fx, b[1] + (b[3] - b[1]) * fy, r), "#ffffff")
    if by_font:
        dj = unary_union(L[:2]).bounds
        by = by_word(by_font, cb[0] - 2, (dj[1] + dj[3]) / 2)
        doc.add(by.buffer(4.6, join_style=1), "#000000"); doc.add(by, "#ffffff")
    return doc.svg()

MITRE = dict(join_style=2, mitre_limit=3.0)

def sharp_letters(fontfile, wild):
    """Sharp letters locked into each other, with kicks, spikes and arrows. wild: more of them, and breaks."""
    lc = 0.8                                       # this font's small letters are capitals: draw them smaller
    style = {0: (-9, 0.72, -6, 0), 1: (8, 0.72, 4, 4),
             3: (-12, 1.22, 4, 2), 4: (9, lc, -9, 15), 5: (-8, lc, 9, 13), 6: (11, 1.18, -3, 13),
             8: (-11, 1.24, 4, 2), 9: (9, lc, -10, 17), 10: (-9, lc + 0.06, 8, 13), 11: (10, lc, -9, 13), 12: (-10, 1.2, 2, 13)}
    L = lay(TTFont(fontfile), style, lean=-14, soft=0, cap=104)
    M = MITRE
    def add(idx, *parts):
        L[idx] = unary_union([L[idx]] + list(parts)).buffer(0.8, **M).buffer(-0.8, **M)
    add(1, spike(corner(L[1], -1, 1), 128, 30, 13))
    add(2, spike(corner(L[2], 1, -1), -38, 34, 15, head=30), spike(corner(L[2], -1, 1), 140, 44, 17))
    add(5, spike(corner(L[5], -1, -1), 262, 38, 15), spike(corner(L[5], 1, 1), 24, 30, 15, head=28))
    add(6, spike(corner(L[6], -1, 1), 142, 46, 17), spike(corner(L[6], 1, 1), 40, 34, 15))
    add(8, spike(corner(L[8], -1, -1), 268, 34, 14, head=26))
    lb = L[10].bounds
    add(10, arrow(lb[2] - 24, lb[3] - 12, 92, 15, 48, 44, angle=-9), spike(corner(L[10], -1, -1), 238, 32, 14))
    if wild:
        add(0, spike(corner(L[0], -1, -1), 222, 24, 13))
        add(3, spike(corner(L[3], -1, -1), 250, 22, 11))
        add(4, spike(corner(L[4], 1, 1), 52, 30, 13))
        add(6, spike(corner(L[6], -1, -1), 205, 28, 13))
        add(7, spike(corner(L[7], 1, -1), -58, 24, 11))
        add(9, spike(corner(L[9], -1, 1), 100, 28, 12))
        # breaks: a thin slanted cut through the tall letters
        for idx, fx, ang in ((2, 0.5, 58), (5, 0.42, 64), (6, 0.36, 60), (10, 0.4, 62)):
            b = L[idx].bounds; c = (b[0] + (b[2] - b[0]) * fx, (b[1] + b[3]) / 2)
            cut = affinity.rotate(box(c[0] - 80, c[1] - 1.7, c[0] + 80, c[1] + 1.7), ang, origin=c)
            L[idx] = L[idx].difference(cut)
        # drips off the bottoms
        for idx, fx, ln, w in ((2, 0.5, 20, 7), (4, 0.5, 14, 6), (6, 0.62, 24, 7), (8, 0.5, 16, 6), (10, 0.3, 20, 7)):
            b = L[idx].bounds; xx = b[0] + (b[2] - b[0]) * fx
            col = LineString([(xx, b[1]), (xx, b[3] + 5)]).intersection(L[idx])
            if not col.is_empty:
                L[idx] = unary_union([L[idx], drip(xx, col.bounds[3] - 3, ln, w)])
    return L

def wild_style(fontfile, by_font=None):
    """Wildstyle: sharp letters locked into each other, with kicks, spikes, arrows, breaks and drips, bars behind."""
    rnd = random.Random(5); doc = Doc()
    L = sharp_letters(fontfile, wild=True); M = MITRE
    outl = [g.buffer(5, **M) for g in L]
    word = unary_union(outl)
    wb = word.bounds
    # bars behind the letters, with arrow heads on both ends
    bars = []
    for y0, y1, w in ((-30, -54, 9),):
        ang = math.degrees(math.atan2(y1 - y0, wb[2] - wb[0]))
        mx = (wb[0] + wb[2]) / 2; my = (y0 + y1) / 2; half = (wb[2] - wb[0]) / 2 + 34
        bars.append(unary_union([arrow(mx, my, half, w, w * 3.2, w * 3.4, angle=ang), arrow(mx, my, half, w, w * 3.2, w * 3.4, angle=ang + 180)]))
    bars = unary_union(bars)
    bars_out = bars.buffer(4, **M)
    block = block_of(unary_union([word, bars_out]), 13, 15)
    miny = min(g.bounds[1] for g in L); maxy = max(g.bounds[3] for g in L)
    bb = block.bounds
    # patches of colour behind, with paint running down from them
    patches = []
    for fx, fy, r, col in ((0.16, 0.2, 38, "#ffd22e"), (0.42, 0.9, 34, "#1f5fe0"), (0.66, 0.12, 30, "#8f8f96"),
                           (0.8, 0.86, 36, "#ffd22e"), (0.04, 0.8, 30, "#1f5fe0"), (0.95, 0.3, 28, "#ff8a1f")):
        c = (bb[0] + (bb[2] - bb[0]) * fx, bb[1] + (bb[3] - bb[1]) * fy)
        blob = unary_union([Point(c[0] + rnd.uniform(-r, r) * 0.7, c[1] + rnd.uniform(-r, r) * 0.4).buffer(rnd.uniform(r * 0.4, r * 0.7)) for _ in range(5)])
        runs = [drip(c[0] + rnd.uniform(-r, r) * 0.6, c[1] + r * 0.2, rnd.uniform(26, 58), rnd.uniform(3, 6)) for _ in range(3)] if fy > 0.5 else []
        patches.append((unary_union([blob] + runs), col))
    fade = doc.grad("wf", miny, maxy, (("0", "#c0489c"), ("0.45", "#9a2f7c"), ("1", "#6d1c58")))
    PINK, INK = "#f6b0ea", "#0d0a14"
    for geom, col in patches:
        doc.add(geom, col)
    doc.add(block.buffer(2.5, **M), INK)
    doc.add(bars_out, INK); doc.add(bars, "#1f5fe0")
    for g, o in zip(L, outl):
        doc.add(o, PINK); doc.add(g, fade)
        inner = g.buffer(-1.8, **M)
        b = g.bounds
        dots = [Point(rnd.uniform(b[0], b[2]), rnd.uniform(b[1], b[3])).buffer(rnd.uniform(2.2, 4.2)) for _ in range(5)]
        doc.add(unary_union(dots[:3]).intersection(inner), "#ff8a1f")
        doc.add(unary_union(dots[3:]).intersection(inner), "#e86ac8")
        # thin white lines just inside the top left edges, and a darker lower right
        hl = inner.buffer(-2.2, **M)
        doc.add(hl.difference(affinity.translate(hl, 1.6, 1.6)).buffer(-0.1), "#ffffff", ' fill-opacity="0.9"')
        doc.add(inner.difference(affinity.translate(inner, -2.6, -2.6)).buffer(-0.2), "#3d0f33", ' fill-opacity="0.6"')
    for idx, fx, fy, r in ((2, 0.55, 0.12, 12), (6, 0.25, 0.12, 12), (10, 0.2, 0.16, 10), (8, 0.4, 0.2, 8)):
        b = L[idx].bounds
        doc.add(glint(b[0] + (b[2] - b[0]) * fx, b[1] + (b[3] - b[1]) * fy, r), "#ffffff")
    if by_font:
        dj = unary_union(L[:2]).bounds
        by = by_word(by_font, min(bb[0], min(g.bounds[0] for g, _ in patches)) - 2, (dj[1] + dj[3]) / 2)
        doc.add(by.buffer(4.6, join_style=1), "#000000"); doc.add(by, "#ffffff")
    return doc.svg()

def three_d_style(fontfile, by_font=None):
    """3D: no outlines. Sharp golden letters pushed back towards one vanishing point, every side shaded by where
    it faces, and a line of changing colour round the whole thing."""
    doc = Doc()
    L = [g.simplify(0.5) for g in sharp_letters(fontfile, wild=False)]
    wb = unary_union(L).bounds
    vp = ((wb[0] + wb[2]) / 2, wb[3] + 300); depth = 0.17
    back = lambda p: (p[0] + (vp[0] - p[0]) * depth, p[1] + (vp[1] - p[1]) * depth)
    light = (-0.64, -0.77)                        # from the top left
    tones = ["#8a4a00", "#b86a00", "#e08c00", "#f7ab0a", "#ffc93a"]          # dark .. light sides
    miny = min(g.bounds[1] for g in L); maxy = max(g.bounds[3] for g in L)
    gold = doc.grad("tf", miny, maxy, (("0", "#fffbd0"), ("0.25", "#fff06a"), ("0.6", "#ffd21f"), ("1", "#f5a400")))
    order = sorted(range(len(L)), key=lambda i: -abs((L[i].bounds[0] + L[i].bounds[2]) / 2 - vp[0]))
    layers = []                                   # (geometry, fill, extra), back to front
    for i in order:
        g = L[i]
        buckets = {}
        for poly in (g.geoms if hasattr(g, "geoms") else [g]):
            for ring in [poly.exterior] + list(poly.interiors):
                pts = list(ring.coords)
                area = sum(pts[k][0] * pts[k + 1][1] - pts[k + 1][0] * pts[k][1] for k in range(len(pts) - 1))
                hole = ring is not poly.exterior
                for k in range(len(pts) - 1):
                    a, b2 = pts[k], pts[k + 1]
                    ex, ey = b2[0] - a[0], b2[1] - a[1]; ln = math.hypot(ex, ey)
                    if ln < 1e-6: continue
                    n = (ey / ln, -ex / ln) if area > 0 else (-ey / ln, ex / ln)       # out of this ring
                    if hole: n = (-n[0], -n[1])                                        # out of the letter's body
                    m = ((a[0] + b2[0]) / 2, (a[1] + b2[1]) / 2)
                    if n[0] * (vp[0] - m[0]) + n[1] * (vp[1] - m[1]) <= 0: continue    # faces away from us
                    shade = n[0] * light[0] + n[1] * light[1]                          # -1 .. 1
                    t = min(len(tones) - 1, max(0, int((shade + 1) / 2 * len(tones))))
                    q = Polygon([a, b2, back(b2), back(a)])
                    if q.is_valid and q.area > 0.01: buckets.setdefault(t, []).append(q.buffer(0.15))
        for t in sorted(buckets):
            layers.append((unary_union(buckets[t]).difference(g), tones[t], ""))
        layers.append((g, gold, ""))
        inner = g.buffer(-1.6, **MITRE)
        layers.append((inner.difference(affinity.translate(inner, 2.8, 2.8)).buffer(-0.15), "#ffffff", ' fill-opacity="0.85"'))
        layers.append((inner.difference(affinity.translate(inner, -2.6, -2.6)).buffer(-0.15), "#e07a00", ' fill-opacity="0.55"'))
    body = unary_union([geom for geom, _, _ in layers if not geom.is_empty]).buffer(0.5)
    bb = body.bounds
    glow = doc.grad("tg", 0, 0, (("0", "#4f7dff"), ("0.35", "#8a4fd6"), ("0.7", "#f0344f"), ("1", "#ff9a1f")), x0=bb[0], x1=bb[2])
    doc.add(body.buffer(5.5, join_style=1), glow)
    for geom, fill, extra in layers:
        doc.add(geom, fill, extra, tol=0.2)
    for idx, fx, fy, r in ((2, 0.55, 0.12, 13), (6, 0.25, 0.12, 12), (10, 0.2, 0.16, 10)):
        b = L[idx].bounds
        doc.add(glint(b[0] + (b[2] - b[0]) * fx, b[1] + (b[3] - b[1]) * fy, r), "#ffffff")
    if by_font:
        dj = unary_union(L[:2]).bounds
        by = by_word(by_font, bb[0] - 6, (dj[1] + dj[3]) / 2)
        doc.add(by, "#ffffff")
    return doc.svg()

def bars_style(fontfile, by_font=None):
    """Letters built by hand from bending bars that lock together (tag_bars.py); the font is not used."""
    import tag_bars
    doc = Doc()
    tag_bars.paint(doc, by=(lambda left, mid_y: by_word(by_font, left, mid_y)) if by_font else None)
    return doc.svg()

def burner_style(fontfile, by_font=None, scheme="fire", flat=False):
    """Heavy hand-built letters packed into one mass (tag_burner.py); the font is not used."""
    import tag_burner
    doc = Doc()
    tag_burner.paint(doc, by=(lambda left, mid_y: by_word(by_font, left, mid_y, cap=44.5, text="by DJ")) if by_font else None, scheme=scheme, flat=flat)
    return doc.svg()

STYLES = {"piece": piece_style, "wild": wild_style, "3d": three_d_style, "bars": bars_style, "burner": burner_style,
          "burner-brave": lambda f, b=None: burner_style(f, b, "brave"), "burner-plum": lambda f, b=None: burner_style(f, b, "plum"),
          "burner-flat": lambda f, b=None: burner_style(f, None, "fire", True)}

if __name__ == "__main__":
    args = sys.argv[1:]
    opt = {}
    for name in ("--by", "--picture", "--style"):
        if name in args:
            i = args.index(name); opt[name] = args[i + 1]; del args[i:i + 2]
    if args[0] == "signature" and opt.get("--style", "classic") != "classic":
        svg, vb = STYLES[opt["--style"]](args[1], opt.get("--by"))
    else:
        svg, vb = build(args[0], args[1], opt.get("--by"), opt.get("--picture"))
    open(args[2], "w").write(svg)
    print("%s: size %.0f x %.0f, aspect %.2f, %d KB" % (args[0], vb[2], vb[3], vb[2] / vb[3], len(svg) // 1024))
