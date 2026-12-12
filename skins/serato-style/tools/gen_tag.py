#!/usr/bin/env python3
"""Draw a "SOUL REBEL" graffiti piece as plain SVG (paths + gradients only, so Qt's SVG renderer can draw it).

Letter skeletons come from an open-licensed font; everything else (bounce, overlaps, outline, block 3D, fade,
highlights, halo, drips, arrow, stars) is built here with polygon geometry.
usage: graf.py <font.ttf> <out.svg> [variant]
"""
import math, sys, random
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

def build(fontfile, variant="a"):
    font = TTFont(fontfile); upm = font["head"].unitsPerEm
    rnd = random.Random(7)
    CAP = 100.0                      # working size: cap height 100 units
    capu = getattr(font["OS/2"], "sCapHeight", 0) or 0.7 * upm
    k = CAP / capu
    text = "SOUL REBEL"
    # per letter: (rotation deg, scale, raise, squeeze into the previous letter)
    style = {0: (-8, 1.2, 3, 0), 1: (5, 1.0, -4, 13), 2: (-5, 1.02, 4, 13), 3: (7, 1.1, -2, 12),
             5: (-7, 1.18, 3, 0), 6: (5, 0.98, -4, 12), 7: (-6, 1.04, 5, 12), 8: (5, 0.98, -4, 13), 9: (-7, 1.14, 2, 11)}
    letters, x = [], 0.0
    for i, ch in enumerate(text):
        if ch == " ":
            x += 30; continue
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
    # paint details that are part of the letters: drips, the arrow off the last L, the kick on the R
    lb = letters[-1].bounds
    letters[-1] = unary_union([letters[-1], arrow(lb[2] - 26, lb[3] - 13, 92, 17, 46, 40, angle=-7)]).buffer(2).buffer(-2)
    sb = letters[0].bounds
    letters[0] = unary_union([letters[0], arrow(sb[0] + 20, sb[3] - 12, 58, 15, 40, 34, angle=172)]).buffer(2).buffer(-2)
    for idx, fx, ln, w in ((1, 0.45, 17, 9), (3, 0.3, 11, 7), (6, 0.55, 14, 8), (8, 0.4, 19, 9)):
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
    gapx = (letters[3].bounds[2] + letters[4].bounds[0]) / 2
    stars = [star(gapx + 3, -60, 25, 6.5, rot=0.2), star(hb[2] - 64, hb[1] + 24, 15, 4, rot=0.3),
             star(gapx - 6, 16, 9, 2.6), star(hb[2] - 22, hb[1] + 50, 9, 2.6), star(hb[0] + 12, hb[3] - 20, 9, 2.6)]
    star_out = [s.buffer(3.4, join_style=1) for s in stars]
    s0 = letters[0].bounds
    crn = crown(s0[0] + 14, s0[1] + 6, 46, 28, rot=-20)
    crn_out = crn.buffer(4.2, join_style=1)
    # glints on the top-left shoulders of a few letters
    glints = []
    for idx, fx, fy, r in ((0, 0.62, 0.1, 13), (4, 0.2, 0.12, 12), (8, 0.16, 0.14, 10), (2, 0.2, 0.2, 8)):
        b = letters[idx].bounds
        glints.append(glint(b[0] + (b[2]-b[0]) * fx, b[1] + (b[3]-b[1]) * fy, r))

    miny = min(g.bounds[1] for g in letters); maxy = max(g.bounds[3] for g in letters)
    out = []
    P = lambda geom, fill, extra="": out.append(f'<path d="{path(geom.simplify(0.12), 1)}" fill="{fill}" fill-rule="evenodd"{extra}/>') if not geom.is_empty else None
    halo2 = unary_union([halo2, crn_out.buffer(7.7, join_style=1)]); halo = unary_union([halo, crn_out.buffer(4.5, join_style=1)])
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
    P(crn_out, "#000000"); P(crn, "url(#gold)")
    P(crn.buffer(-2.2).difference(affinity.translate(crn.buffer(-2.2), 2.4, 2.4)), "#ffffff", ' fill-opacity="0.9"')
    for s, so in zip(stars, star_out):
        P(so, "#000000"); P(s, "#ffffff")
    allg = unary_union([halo2, crn_out] + star_out)
    x0, y0, x1, y1 = allg.bounds
    pad = 3
    vb = (x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad)
    defs = (f'<defs><linearGradient id="fade" gradientUnits="userSpaceOnUse" x1="0" y1="{miny:.1f}" x2="0" y2="{maxy:.1f}">'
            '<stop offset="0" stop-color="#fff66e"/><stop offset="0.3" stop-color="#ffd000"/>'
            '<stop offset="0.58" stop-color="#ff8a00"/><stop offset="0.82" stop-color="#ff3d1f"/>'
            '<stop offset="1" stop-color="#f0145a"/></linearGradient>'
            '<linearGradient id="gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff66e"/>'
            '<stop offset="1" stop-color="#ffa800"/></linearGradient>'
            f'<linearGradient id="side" gradientUnits="userSpaceOnUse" x1="0" y1="{miny:.1f}" x2="0" y2="{maxy + DY:.1f}">'
            '<stop offset="0" stop-color="#27c4ff"/><stop offset="1" stop-color="#0057d9"/></linearGradient></defs>')
    # Mixxx replaces an SVG's viewBox with one that starts at 0,0, so the drawing is moved to start there
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb[2]:.1f} {vb[3]:.1f}" '
           f'width="{vb[2]:.1f}" height="{vb[3]:.1f}">' + defs
           + f'<g transform="translate({-vb[0]:.1f},{-vb[1]:.1f})">' + "".join(out) + "</g></svg>")
    return svg, vb

if __name__ == "__main__":
    svg, vb = build(sys.argv[1], sys.argv[3] if len(sys.argv) > 3 else "a")
    open(sys.argv[2], "w").write(svg)
    print("size %.0f x %.0f, aspect %.2f, %d KB" % (vb[2], vb[3], vb[2] / vb[3], len(svg) // 1024))
