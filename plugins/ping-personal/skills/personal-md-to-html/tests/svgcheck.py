"""Approximate text layout of a v2 SVG, to catch text over text and text outside the picture.

`problems(svg)` returns a list of strings: "outside", "overlap" and "ellipsis" findings. The width of
a line is estimated as characters x font size x 0.56 (bold a little more), the same rule `shapes.wrap`
uses to wrap, so a finding means the drawing really packs the text too tightly.
"""
import html
import re

FS = {"tx": 13, "ot": 13, "nt": 11, "mk": 15, "bl": 18, "pn": 12, "qn": 13, "big": 96, "bigu": 32, "bigc": 48}
LH = {"tx": 16, "ot": 16, "nt": 14, "mk": 17, "bl": 26, "pn": 14, "qn": 16, "big": 100, "bigu": 36, "bigc": 52}
TEXT = re.compile(r"<text class=\"([^\"]+)\" x=\"([-\d.]+)\" y=\"([-\d.]+)\"(?: text-anchor=\"(\w+)\")?(?: style=\"font-size:([\d.]+)px\")?>(.*?)</text>", re.S)
NARROW_FS = {11: 14.5, 12: 15, 13: 16, 15: 17.5, 18: 21}
ROTATED = re.compile(r"<g transform=\"rotate.*?</g>", re.S)


def boxes(svg):
    """List of (x0, y0, x1, y1, text) for every horizontal text element."""
    svg = ROTATED.sub("", svg)
    out = []
    narrow = "vv-narrow" in svg
    for cls, x, y, anchor, size, inner in TEXT.findall(svg):
        names = cls.split()
        base = names[0]
        fs = 12 if "sm" in names else FS.get(base, 13)
        lh = LH.get(base, 16)
        if size:
            fs = float(size)
        elif narrow:
            fs, lh = NARROW_FS.get(fs, fs * 1.12), lh * 1.2
        lines = [html.unescape(t) for t in re.findall(r"<tspan[^>]*>(.*?)</tspan>", inner)] or [html.unescape(re.sub(r"<[^>]+>", "", inner))]
        k = .62 if base in ("big", "bigc", "bigu") else (.58 if "bd" in names else .56)
        w = max(len(t) for t in lines) * fs * k
        x, y = float(x), float(y)
        x0 = x - w / 2 if anchor == "middle" else (x - w if anchor == "end" else x)
        out.append((x0, y - fs * .8, x0 + w, y + (len(lines) - 1) * lh + fs * .25, " / ".join(lines)))
    return out


RECT = re.compile(r'<rect class="bx(?![^"]*bar)[^"]*" x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"')


def rect_clashes(svg):
    """Boxes that partly overlap. A box wholly inside another (nested rings) is fine."""
    rs = [(float(x), float(y), float(x) + float(w), float(y) + float(h)) for x, y, w, h in RECT.findall(svg)]
    found = []
    for i, a in enumerate(rs):
        for b in rs[i + 1:]:
            ox, oy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
            inside = (a[0] <= b[0] and a[1] <= b[1] and a[2] >= b[2] and a[3] >= b[3]) or (b[0] <= a[0] and b[1] <= a[1] and b[2] >= a[2] and b[3] >= a[3])
            if ox > 3 and oy > 3 and not inside:
                found.append(f"boxes overlap: {a} x {b}")
    return found


NUM = re.compile(r"-?\d+(?:\.\d+)?")
SHAPE = re.compile(r"<(circle|rect|line|polygon|path)\b([^>]*)/>")
MARGIN = 4


def _attr(attrs, name):
    m = re.search(rf'\b{name}="([^"]*)"', attrs)
    return m.group(1) if m else None


def path_points(d):
    """Corner points of an absolute path (M L H V C Q A); arcs add only their end point, so the bounds are approximate."""
    pts, x, y = [], 0.0, 0.0
    for cmd, args in re.findall(r"([MLHVCQAZ])([^MLHVCQAZ]*)", d):
        n = [float(v) for v in NUM.findall(args)]
        if cmd in "ML" and len(n) >= 2:
            x, y = n[-2], n[-1]
            pts += [(x, y)]
        elif cmd == "H" and n:
            x = n[-1]
            pts += [(x, y)]
        elif cmd == "V" and n:
            y = n[-1]
            pts += [(x, y)]
        elif cmd in "CQ" and len(n) >= 4:
            pts += [(n[i], n[i + 1]) for i in range(0, len(n) - 1, 2)]
            x, y = n[-2], n[-1]
        elif cmd == "A" and len(n) >= 7:
            x, y = n[-2], n[-1]
            pts += [(x, y)]
    return pts


def shape_bounds(svg):
    """(kind, x0, y0, x1, y1) for every drawn shape; defs, clip paths and frames are skipped."""
    svg = re.sub(r"<(defs|clipPath|pattern)\b.*?</\1>", "", svg, flags=re.S)
    out = []
    for kind, attrs in SHAPE.findall(svg):
        if "fr" in (_attr(attrs, "class") or "").split():
            continue
        f = lambda n: float(_attr(attrs, n) or 0)  # noqa: E731
        if kind == "circle":
            b = (f("cx") - f("r"), f("cy") - f("r"), f("cx") + f("r"), f("cy") + f("r"))
        elif kind == "rect":
            b = (f("x"), f("y"), f("x") + f("width"), f("y") + f("height"))
        elif kind == "line":
            b = (min(f("x1"), f("x2")), min(f("y1"), f("y2")), max(f("x1"), f("x2")), max(f("y1"), f("y2")))
        elif kind == "polygon":
            pts = [tuple(map(float, q.split(","))) for q in (_attr(attrs, "points") or "").split()]
            b = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) if pts else None
        else:
            pts = path_points(_attr(attrs, "d") or "")
            b = (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)) if pts else None
        if b:
            out.append((kind,) + b)
    return out


def clipped(svg):
    """Shapes closer than MARGIN px to the viewBox edge, or outside it."""
    vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    width, height = float(vb.group(1)), float(vb.group(2))
    return [f"clipped {k} ({x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}) in {width:.0f}x{height:.0f}" for k, x0, y0, x1, y1 in shape_bounds(svg)
            if x0 < MARGIN - .01 or y0 < MARGIN - .01 or x1 > width - MARGIN + .01 or y1 > height - MARGIN + .01]


PILL = re.compile(r'<rect class="pill" x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"')
ANYRECT = re.compile(r'<rect class="(?!pill)(bx[^"]*)" x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"')
GROUP = re.compile(r'<g class="it[^"]*"[^>]*>(.*?)</g>', re.S)
LINE = re.compile(r'<line class="ln[^"]*" x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)"')
STRAIGHT = re.compile(r'<path class="ln[^"]*" d="(M[^"A-Za-z]*(?:[HVL][^"A-Za-z]*)+)"')


def pill_problems(svg):
    """A label pill must not touch a box border (it may sit wholly inside a box) or cross another connector."""
    found = []
    boxes_ = [tuple(float(v) for v in m[1:]) for m in ANYRECT.findall(svg)]
    boxes_ = [(x, y, x + w, y + h) for x, y, w, h in boxes_]
    groups = GROUP.findall(svg)
    segs = []
    for gi, body in enumerate(groups):
        for x1, y1, x2, y2 in LINE.findall(body):
            segs.append((gi, (float(x1), float(y1)), (float(x2), float(y2))))
        for d in STRAIGHT.findall(body):
            pts = path_points(d)
            segs += [(gi, a, b) for a, b in zip(pts, pts[1:])]
    for gi, body in enumerate(groups):
        for m in PILL.findall(body):
            x, y, w, h = (float(v) for v in m)
            r = (x - 2, y - 2, x + w + 2, y + h + 2)
            for b in boxes_:
                inter = min(r[2], b[2]) - max(r[0], b[0]) > 0 and min(r[3], b[3]) - max(r[1], b[1]) > 0
                if inter and not (b[0] <= r[0] and b[1] <= r[1] and b[2] >= r[2] and b[3] >= r[3]):
                    found.append(f"pill on a box border: pill ({x:.0f},{y:.0f},{w:.0f}x{h:.0f}) box {tuple(round(v) for v in b)}")
            for sg, (x1, y1), (x2, y2) in segs:
                if sg == gi:
                    continue
                n = int(max(abs(x2 - x1), abs(y2 - y1)) / 2) + 1
                if any(r[0] <= x1 + (x2 - x1) * i / n <= r[2] and r[1] <= y1 + (y2 - y1) * i / n <= r[3] for i in range(n + 1)):
                    found.append(f"pill crossed by another connector: pill ({x:.0f},{y:.0f},{w:.0f}x{h:.0f})")
                    break
    return found


PADDING = 8
BOXRECT = re.compile(r'<rect class="(bx[^"]*)" x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"')


def padding_problems(svg, margin=PADDING - 3):
    """Text inside a box must keep PADDING user units from its edges (owner rule). The estimate of the drawn text is a
    little rough, so `margin` leaves 3 units of slack; the browser check in overlap.js is the exact one."""
    rects = [(float(x), float(y), float(x) + float(w), float(y) + float(h)) for _, x, y, w, h in BOXRECT.findall(svg)]
    narrow = "vv-narrow" in svg
    found = []
    for x0, y0, x1, y1, t in boxes(svg):
        # boxes() gives a tight box around the glyphs; the drawn line box is about 0.3 em taller above and below
        fs = 14.5 if narrow else 13
        bx0, by0, bx1, by1 = x0, y0 - fs * .2, x1, y1 + fs * .1
        cx, cy = (bx0 + bx1) / 2, (by0 + by1) / 2
        enclosing = [r for r in rects if r[0] < cx < r[2] and r[1] < cy < r[3]]
        if not enclosing:
            continue
        r = min(enclosing, key=lambda q: (q[2] - q[0]) * (q[3] - q[1]))
        d = min(bx0 - r[0], r[2] - bx1, by0 - r[1], r[3] - by1)
        if d < margin:
            found.append(f"text too close to its box edge ({d:.1f} < {PADDING}): {t!r}")
    return found


def problems(svg):
    found = rect_clashes(svg) + clipped(svg) + pill_problems(svg) + padding_problems(svg)
    vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    width, height = float(vb.group(1)), float(vb.group(2))
    items = boxes(svg)
    for x0, y0, x1, y1, t in items:
        if x0 < -1 or y0 < -1 or x1 > width + 1 or y1 > height + 1:
            found.append(f"outside: {t!r} ({x0:.0f},{y0:.0f},{x1:.0f},{y1:.0f}) in {width:.0f}x{height:.0f}")
        if t.endswith("...") or "..." in t:
            found.append(f"ellipsis: {t!r}")
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            ox, oy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
            if ox > 2 and oy > 2:
                found.append(f"overlap: {a[4]!r} x {b[4]!r}")
    return found
