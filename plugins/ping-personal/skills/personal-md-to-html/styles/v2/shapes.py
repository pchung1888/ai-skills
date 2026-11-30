"""Draw one v2 diagram from an author's data block, so the picture shows structure.

`draw(type_name, data, uid, desc, bold)` returns (svg markup, extra). `data` is the dict from a
fenced `vv` block; its fields per type are listed in DATA-SHAPES.md and shown in examples.json.
`extra` holds "kind" (the bold style name, or "") and "controls" (HTML placed under the picture).
Looks 1 to 3 come from CSS classes only (.bx box, .dot, .ln line, .focal). Look 4 is a bold
redraw that exists for the types in BOLD.
Run `python shapes.py` to draw every example and check the output is well-formed.
"""
import html
import json
import math
import textwrap

W = 760
FS = {"tx": 13, "ot": 13, "nt": 11, "mk": 15}  # px per class; mk is mono, so it counts wider
LH = {"tx": 16, "ot": 16, "nt": 14, "mk": 17}


def E(value):
    return html.escape(str(value))


def norm(item, key="label"):
    """A list item may be a plain string or a dict; return a dict either way."""
    return dict(item) if isinstance(item, dict) else {key: item}


NARROW_ON = [False]  # True while a phone drawing is built: every font and line height is a little larger
NARROW_FS = {11: 14.5, 12: 15, 13: 16, 15: 17.5, 18: 21}


def K():
    """Line-height factor: 1 for the wide drawing, a little more on the phone drawing."""
    return 1.2 if NARROW_ON[0] else 1.0


def _f(fs):
    return NARROW_FS.get(fs, fs * 1.12) if NARROW_ON[0] else fs


def wrap(value, px, fs=13, max_lines=None):
    """Wrap at spaces only. A label is never cut or ended with "..."; `max_lines` is kept for old callers and ignored."""
    fs = _f(fs)
    width = max(5, int(px / (fs * 0.60)))  # wide enough for the widest look font, so no look pushes text onto a border
    lines = textwrap.wrap(str(value), width, break_long_words=False, break_on_hyphens=False) or [""]
    if any(len(t) > width for t in lines):  # a long hyphenated word may break after its hyphen, never inside a word
        lines = textwrap.wrap(str(value), width, break_long_words=False, break_on_hyphens=True) or [""]
    return lines


def text(x, y, value, px=140, cls="tx", anchor="middle", max_lines=3, v="mid"):
    """Wrapped text. v: 'mid' centers the block on y, 'top' starts at y, 'bot' ends at y."""
    base = cls.split()[0]
    fs = 12 if "sm" in cls.split() else FS[base]
    lh = LH[base] * K()
    lines = wrap(value, px, fs, max_lines)
    n = len(lines)
    y0 = {"mid": y - (n - 1) * lh / 2 + _f(fs) * .35, "top": y, "bot": y - (n - 1) * lh}[v]
    spans = "".join(f'<tspan x="{x:.1f}" dy="{0 if k == 0 else lh}">{E(t)}</tspan>' for k, t in enumerate(lines))
    return f'<text class="{cls}" x="{x:.1f}" y="{y0:.1f}" text-anchor="{anchor}">{spans}</text>'


def g(i, body, focal=False, cls="", attrs=""):
    return f'<g class="it{" focal" if focal else ""}{" " + cls if cls else ""}" style="--i:{i}"{attrs}>{body}</g>'


def box(x, y, w, h, cls="bx", rx=6):
    return f'<rect class="{cls}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}"/>'


def line(x1, y1, x2, y2, cls="ln"):
    return f'<line class="{cls}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>'


def poly(points, cls):
    return f'<polygon class="{cls}" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}"/>'


def head(x, y, ang, s=8):
    """Arrowhead with its tip at (x, y), pointing along the angle `ang` (radians)."""
    a, b = ang + 2.7, ang - 2.7
    return (f'<path class="hd" d="M{x:.1f} {y:.1f} L{x + s * math.cos(a):.1f} {y + s * math.sin(a):.1f} '
            f'L{x + s * math.cos(b):.1f} {y + s * math.sin(b):.1f}Z"/>')


def arrow(x1, y1, x2, y2, cls="ln", s=8):
    ang = math.atan2(y2 - y1, x2 - x1)
    return line(x1, y1, x2 - s / 2 * math.cos(ang), y2 - s / 2 * math.sin(ang), cls) + head(x2, y2, ang, s)


def edge(a, b, cls="ln"):
    """Arrow between two boxes given as (cx, cy, half width, half height), clipped at their sides."""
    def leave(src, dst):
        dx, dy = dst[0] - src[0], dst[1] - src[1]
        t = min(src[2] / abs(dx) if dx else 9e9, src[3] / abs(dy) if dy else 9e9)
        return src[0] + dx * t, src[1] + dy * t
    (x1, y1), (x2, y2) = leave(a, b), leave(b, a)
    return arrow(x1, y1, x2, y2, cls), ((x1 + x2) / 2, (y1 + y2) / 2)


# ---- one function per catalog type: (data, uid) -> (width, height, svg body, extra) ----

def _clamp_x(x, value, px, fs=13, pad=6):
    """Move a centered label sideways so its estimated box stays inside the picture."""
    w = max(len(t) for t in wrap(value, px, fs)) * fs * .58
    return min(max(x, w / 2 + pad), W - w / 2 - pad)


def timeline(d, uid):
    events = [norm(e) for e in d["events"]]
    n, now = len(events), d.get("now")
    focal = d.get("focal", now)  # the accented event, by number
    br = d.get("bracket")
    dy = (len(wrap(br["label"], 460, 13)) * 16 + 30) if br else 0
    ya = 130 + dy
    step = 700 / n
    out, low = [line(30, ya, 730, ya)], 250 + dy
    for i, e in enumerate(events):
        cx, up = 30 + step * (i + .5), i % 2 == 0
        when = str(e.get("time", "")) + (" (now)" if now == i + 1 else "")
        px = min(220, step * 1.9)
        nl = len(wrap(e["label"], px, 13))
        end = max(ya - 46, dy + (nl - 1) * 16 + 30) if up else ya + 46
        if not up:
            low = max(low, end + 18 + (nl - 1) * 16 + 14)
        out.append(g(i, line(cx, ya, cx, end) + f'<circle class="dot" cx="{cx:.1f}" cy="{ya}" r="7"/>'
                     + text(_clamp_x(cx, when, px, 15), ya + 20 if up else ya - 12, when, px, "mk", v="top")
                     + text(_clamp_x(cx, e["label"], px), end - 8 if up else end + 18, e["label"], px, "ot", v="bot" if up else "top"),
                     bool(e.get("focal")) or focal == i + 1))
    if br:  # one labelled brace over the events from..to
        a, b = 30 + step * (int(br["from"]) - .5), 30 + step * (int(br["to"]) - .5)
        out.append(g(n, f'<path class="ln" d="M{a:.1f} {dy - 4} V{dy - 14} H{b:.1f} V{dy - 4}"/>'
                     + text((a + b) / 2, dy - 22, br["label"], 460, "ot bd", v="bot"), True, "lk"))
    return W, low, "".join(out), {}


def pipeline(d, uid):
    steps = [norm(s) for s in d["steps"]]
    cells = ([("io", {"label": d["input"]})] if d.get("input") else []) + [("step", s) for s in steps]
    cells += [("io", {"label": d["output"]})] if d.get("output") else []
    n, gap = len(cells), 34
    tail = gap if cells[-1][1].get("guard") else 0
    room = 720 - tail - gap * (n - 1)
    # Each box is at least as wide as its longest word, so a long word never pushes text onto a border.
    mins = [max(len(w) for w in str(c["label"]).split()) * 13 * .66 + 2 * PAD for _, c in cells]
    if sum(mins) <= room:
        extra = (room - sum(mins)) / n
        ws = [m + extra for m in mins]
    else:
        ws = [room / n] * n
    xs = [20 + sum(ws[:i]) + gap * i for i in range(n)]
    bh = max(68, max(_need(c["label"], ws[i]) for i, (_, c) in enumerate(cells)))
    open_gates = d.get("gates") == "open"
    focal = None if open_gates else next((s for s in steps if s.get("focal")), None)
    gate = "gate open" if open_gates else "gate"
    ty, mid = 12, 12 + bh / 2
    text_h = max([len(wrap(c["guard"], ws[i] + gap - 14, 11)) * 14 for i, (_, c) in enumerate(cells) if c.get("guard")] or [0])
    out = []
    for i, (kind, s) in enumerate(cells):
        x, w = xs[i], ws[i]
        body = arrow(x - gap + 2, mid, x - 2, mid) if i else ""
        body += _cell(x, ty, w, bh, s["label"], cls="bx gh" if kind == "io" else "bx", tcls="tx")
        if s.get("guard"):  # a gate across the path out of this step, its full text under the row
            gx = x + w + gap / 2
            if i == n - 1:
                body += arrow(x + w + 2, mid, x + w + gap - 2, mid)
            body += f'<rect class="{gate}" x="{gx - 3:.1f}" y="{mid - 24:.1f}" width="6" height="48"/>'
            body += line(gx, mid + 24, gx, ty + bh + 12, "ln faint") + text(gx, ty + bh + 26, s["guard"], w + gap - 14, "nt", v="top")
        out.append(g(i, body, s is focal))
    return W, ty + bh + (30 + text_h if text_h else 12), "".join(out), {}


def staircase(d, uid):
    steps = [norm(s) for s in d["steps"]]
    n = len(steps)
    cur = int(d.get("current", n))
    step, base = 720 / n, 300
    out = []
    if d.get("goal"):
        out.append(line(20, 30, 740, 30, "ln dash") + text(740, 22, "Goal: " + str(d["goal"]), 600, "ot bd", "end", 1, "top"))
    for i, s in enumerate(steps):
        bh = 56 + i * (170 / max(1, n - 1))
        x, w, by = 20 + i * step + 4, step - 8, base - bh
        body = box(x, by, w, bh, rx=0) + text(x + w / 2, by - 7, s["label"], w + 4, "ot bd", max_lines=2, v="bot")
        if s.get("adds"):
            body += text(x + w / 2, by + bh / 2, s["adds"], w - 8, "nt in", max_lines=max(1, int((bh - 10) / 14)))
        if s.get("undo"):
            body += text(x + w / 2, base + 16, "can undo", w, "nt", v="top")
        out.append(g(i, body, i + 1 == cur))
    return W, 325, "".join(out), {}


def before_after(d, uid):
    sides = [d["before"], d["after"]]
    rows = max(len(s["points"]) for s in sides)
    same = {int(r) for r in d.get("same", [])}
    marked = same if d.get("accent") == "same" else ({int(d["changed"])} if d.get("changed") else set())
    out = [text(180, 24, sides[0]["title"], 300, "ot bd", v="top"), text(580, 24, sides[1]["title"], 300, "ot bd", v="top")]
    for r in range(rows):
        y, body = 38 + r * 58, ""
        for col, side in enumerate(sides):
            if r < len(side["points"]):
                x = 20 if col == 0 else 420
                cell = _cell(x, y, 320, 50, side["points"][r], tcls="tx")
                body += f'<g class="focal">{cell}</g>' if col == 1 and r + 1 in marked else cell
        if r + 1 in same:  # a row that stays is joined by a bar, not an arrow
            body += line(346, y + 25, 416, y + 25, "ln heavy") + text(381, y + 17, "stays", 70, "nt", v="bot")
        else:
            body += arrow(346, y + 25, 416, y + 25)
        out.append(g(r, body))
    return W, 38 + rows * 58 + 4, "".join(out), {}


def _grid(row_labels, col_labels, cells, focal_col=None, note="", shade=()):
    lw = 170 if len(col_labels) < 6 else 130
    cw = (720 - lw) / len(col_labels)
    px = cw - 28

    def cell(value):
        return "" if value in (None, "", False) else value

    def height(values, widths):
        return 16 * max(len(wrap(v, w, 13, 4)) for v, w in zip(values, widths)) + 26

    head_h = height(col_labels, [px] * len(col_labels))
    row_hs = [height([row_labels[r]] + [cell(c) for c in cells[r]], [lw - 16] + [px] * len(cells[r])) for r in range(len(row_labels))]
    total = head_h + sum(row_hs)
    ys = [10 + head_h + sum(row_hs[:r]) for r in range(len(row_labels))]
    out = []
    for j, name in enumerate(col_labels):
        x = 20 + lw + j * cw
        body = box(x + 3, 10, cw - 6, total) + text(x + cw / 2, 10 + head_h / 2, name, px, "tx bd", max_lines=4)
        for r in range(len(row_labels)):
            value = cells[r][j] if j < len(cells[r]) else ""
            mid = ys[r] + row_hs[r] / 2
            if (r + 1, j + 1) in shade:
                body += f'<rect class="shade" x="{x + 6:.1f}" y="{ys[r] + 3:.1f}" width="{cw - 12:.1f}" height="{row_hs[r] - 6:.1f}" rx="3"/>'
            if value is True:
                body += f'<circle class="dot in" cx="{x + cw / 2:.1f}" cy="{mid:.1f}" r="6"/>'
            else:
                body += text(x + cw / 2, mid, cell(value), px, "tx", max_lines=4)
        out.append(g(j + 1, body, focal_col == j))
    rows = ""
    for r, name in enumerate(row_labels):
        rows += line(20, ys[r], 740, ys[r]) + text(26, ys[r] + row_hs[r] / 2, name, lw - 16, "ot bd", "start", 4)
    out.append(g(0, rows))
    h = 10 + total + 8
    if note:
        out.append(text(20, h + 12, note, 720, "nt", "start", 2, "top"))
        h += 40
    return W, h, "".join(out), {}


def comparison_table(d, uid):
    cols, rows = d["columns"], [norm(r) for r in d["rows"]]
    rec = d.get("recommended")
    note = (f"Recommended: {rec}" + (f" - {d['reason']}" if d.get("reason") else "")) if rec else ""
    return _grid([r["label"] for r in rows], cols, [r["cells"] for r in rows], cols.index(rec) if rec in cols else None, note)


def _matrix_gaps(d):
    """The `gaps` of a matrix as a set of (row, column), counted from 1; a cell outside the grid is an error."""
    out = set()
    for r, c in d.get("gaps", []):
        r, c = int(r), int(c)
        if not (1 <= r <= len(d["rows"]) and 1 <= c <= len(d["columns"])):
            raise ValueError(f"gap [{r}, {c}] is outside the grid: rows and columns count from 1 ({len(d['rows'])} rows, {len(d['columns'])} columns)")
        out.add((r, c))
    return out


def matrix(d, uid):
    return _grid(d["rows"], d["columns"], d["cells"], None, d.get("note", ""), _matrix_gaps(d))


STATES = ("old", "mixed", "new", "same")


def _seg(points, state, uid, cls=""):
    state = state if state in STATES else "same"
    style = f' style="fill:url(#vvh{uid})"' if state == "old" else ""
    return f'<polygon class="sg sg-{state}{cls}"{style} points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in points)}"/>'


def _legend(y, uid, x0=200):
    out = ""
    for k, state in enumerate(STATES[:3] + ("same in every release",)):
        x = x0 + k * 90
        out += _seg([(x, y), (x + 22, y), (x + 22, y + 12), (x, y + 12)], state.split()[0], uid, " lg") + text(x + 28, y + 10, state, 200, "nt", "start", 1, "top")
    return out


def _hatch(uid):
    return (f'<defs><pattern id="vvh{uid}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
            '<line class="ln" x1="0" y1="0" x2="0" y2="6"/></pattern></defs>')


def _layer_side(layer, with_text):
    """Left column of a layer row: its name, then its note (and its text when the bar holds parts instead)."""
    note = "; ".join(str(x) for x in ((layer.get("text") if with_text else None), layer.get("note")) if x)
    return layer["name"], note


def layered(d, uid):
    layers = [norm(l, "name") for l in d["layers"]]
    rel = d.get("releases") or []
    weights = [float(l["weight"]) for l in layers if l.get("weight")]
    top = 40 if rel else 12
    sw = 540 / max(1, len(rel))
    out = [_hatch(uid)]
    out += [text(200 + sw * (j + .5), 26, r, sw, "mk", max_lines=1, v="top") for j, r in enumerate(rel)]
    y = top
    for i, layer in enumerate(layers):
        states = layer.get("states") or []
        parts = [norm(x)["label"] for x in layer.get("parts", [])] if not (rel and states) else []
        name, note = _layer_side(layer, bool(parts))
        openb = bool(layer.get("open"))
        inbar = layer.get("text", "")
        if openb:  # an open band is thin and dashed: its size is not known
            inbar, note = "; ".join(str(x) for x in (layer.get("text"), layer.get("note")) if x), ""
        side = len(wrap(name, 170, 13)) * 16 + (len(wrap(note, 170, 11)) * 14 + 10 if note else 0)
        pw = (520 - 8 * (len(parts) - 1)) / len(parts) if parts else 0
        bh = max(46, side + 16, (max(_need(x, pw) for x in parts) + 16) if parts else 0)
        if layer.get("weight"):  # band height in proportion to its weight among the weighted layers
            bh = max(bh, float(layer["weight"]) / max(weights) * 160)
        if openb:
            bh = max(38, side + 16)
        top_y = y + (bh - side) / 2
        nlines = len(wrap(name, 170, 13))
        body = text(20, top_y + nlines * 8, name, 170, "ot bd", "start", 2)
        if note:
            body += text(20, top_y + nlines * 16 + 14, note, 170, "nt", "start", 2, "top")
        body += box(200, y, 540, bh, "bx gh" if openb else "bx", rx=4)
        if rel and states:
            for j, state in enumerate(states[:len(rel)]):
                x = 200 + j * sw
                body += _seg([(x + 2, y + 3), (x + sw - 2, y + 3), (x + sw - 2, y + bh - 3), (x + 2, y + bh - 3)], state, uid)
        elif parts:
            for j, label in enumerate(parts):
                body += _cell(210 + j * (pw + 8), y + 8, pw, bh - 16, label, tcls="tx")
        else:
            body += text(470, y + bh / 2, inbar, 520, "tx")
        out.append(g(i, body, bool(layer.get("focal"))))
        y += bh + 8
    h = y
    if rel:
        out.append(_legend(h + 6, uid))
        h += 30
    return W, h + 4, "".join(out), {}


def iso_stack(d, uid):
    """Bold look: each layer is a flat plate in isometric view, cut into one segment per release."""
    layers = [norm(l, "name") for l in d["layers"]]
    rel = d.get("releases") or [""]
    n, r = len(layers), len(rel)
    lx, ly, vx, vy, thick, gap = 272, 136, 40, -20, 10, 58
    sx, sy = lx / r, ly / r
    out = [_hatch(uid)]
    for j, name in enumerate(rel):
        out.append(text(330 + vx + sx * (j + .5) + 8, 80 + vy + sy * (j + .5) - 8, name, 90, "mk", "start", 1, "top"))
    for i, layer in enumerate(layers):
        ax, ay = 330, 80 + i * gap
        bx_, by_ = ax + lx, ay + ly
        states = layer.get("states") or ["same"] * r
        body = poly([(ax, ay), (bx_, by_), (bx_, by_ + thick), (ax, ay + thick)], "sd")
        body += poly([(bx_, by_), (bx_ + vx, by_ + vy), (bx_ + vx, by_ + vy + thick), (bx_, by_ + thick)], "sd")
        for j in range(r):
            px, py = ax + j * sx, ay + j * sy
            body += _seg([(px, py), (px + sx, py + sy), (px + sx + vx, py + sy + vy), (px + vx, py + vy)],
                         states[j] if j < len(states) else "same", uid)
        body += poly([(ax, ay), (bx_, by_), (bx_ + vx, by_ + vy), (ax + vx, ay + vy)], "bx")
        plate = f'<g class="plate" style="--dy:{-i * (gap - thick)}px">{body}</g>'
        label = line(306, ay, ax, ay) + text(300, ay - 2, layer["name"], 270, "ot bd", "end", 1, "top")
        if layer.get("note"):
            label += text(300, ay + 13, layer["note"], 270, "nt", "end", 2, "top")
        out.append(g(i, plate + label, bool(layer.get("focal"))))
    h = 80 + (n - 1) * gap + ly + thick + 20
    out.append(_legend(h, uid))
    return W, h + 28, "".join(out), {"kind": "iso-stack"}


def router_map(d, uid, bold=False):
    """Input, a switch with its rule, 2 to 4 branches and an optional shared part. bold = Sankey fork."""
    sw, branches, shared = norm(d["switch"]), [norm(b) for b in d["branches"]], d.get("shared")
    n = len(branches)
    bh, gap = 62, 26
    total = n * bh + (n - 1) * gap
    h = max(210, total + 70)
    cy, top = h / 2, (h - total) / 2
    bw = 180 if shared else 290
    live = next((k for k, b in enumerate(branches) if b.get("live")), None)
    if bold and live is None:
        live = 0
    out = []
    if bold:
        out.append(f'<path class="band on" d="M150 {cy:.1f} H210"/>')
    else:
        out.append(arrow(152, cy, 208, cy))
    out.append(g(0, box(20, cy - 31, 130, 62) + text(85, cy, d["input"], 120)))
    for k, b in enumerate(branches):
        y = top + k * (bh + gap)
        by = y + bh / 2
        curve = f"M360 {cy:.1f} C405 {cy:.1f} 405 {by:.1f} 450 {by:.1f}"
        tail = f" H{662 if shared else 450 + bw:.0f}"
        if bold:
            body = f'<path class="band" d="{curve}{tail if shared else ""}"/>'
            body += f'<circle class="tok" r="5" style="offset-path:path(\'{curve}{tail}\')"/>'
        else:
            body = f'<path class="ln" d="{curve}"/>' + head(450, by, 0)
            body += arrow(450 + bw + 2, by, 660, by) if shared else ""
        body += box(450, y, bw, bh)
        body += text(450 + bw / 2, by - (8 if b.get("note") else 0), b["label"], bw - 12, "tx bd", max_lines=2)
        if b.get("note"):
            body += text(450 + bw / 2, by + 20, b["note"], bw - 12, "nt in", max_lines=1, v="top")
        if b.get("when"):
            body += text(452, y - 6, b["when"], bw, "nt", "start", 1, "top")
        on = k == live
        out.append(g(k + 2, body, on, "br live" if bold and on else "br", f' data-k="{k}"'))
    body = box(210, cy - 40, 150, 80) + text(285, cy - (10 if sw.get("rule") else 0), sw["label"], 138, "tx bd", max_lines=2)
    if sw.get("rule"):
        body += text(285, cy + 18, sw["rule"], 138, "nt in", max_lines=2, v="top")
    out.append(g(1, body))
    if shared:
        out.append(g(n + 2, box(662, 24, 78, h - 48, "bx sh") + text(701, cy, shared, 70, "tx", max_lines=6)))
    extra = {}
    if bold:
        buttons = "".join(f'<button type="button" data-k="{k}" aria-pressed="{str(k == live).lower()}">{E(b.get("when") or b["label"])}</button>'
                          for k, b in enumerate(branches))
        extra = {"kind": "sankey", "controls": f'<div class="vv-ctl">{buttons}</div>'
                 '<p class="vv-note">Band width shows the live path, not traffic.</p>'}
    return W, h, "".join(out), extra


def sankey(d, uid):
    return router_map(d, uid, bold=True)


def iso_stairs(d, uid):
    """Bold look: isometric steps rising to the right, a marker on the current step, a goal flag."""
    steps = [norm(s) for s in d["steps"]]
    n, goal = len(steps), d.get("goal")
    cur = min(n, max(1, int(d.get("current", 1))))
    m = n + (1 if goal else 0)
    hw, hh, x0 = 36, 18, 330
    floor0 = 60 + 40 * (m - 1) + 28
    blocks, labels, at = [], [], {}
    for i in range(m - 1, -1, -1):
        cx, fl = x0 + hw * i, floor0 - hh * i
        tp = fl - (28 + 22 * i)
        at[i] = (cx, tp)
        faces = (poly([(cx - hw, tp), (cx, tp + hh), (cx, fl + hh), (cx - hw, fl)], "bx sd")
                 + poly([(cx, tp + hh), (cx + hw, tp), (cx + hw, fl), (cx, fl + hh)], "bx sd")
                 + poly([(cx, tp - hh), (cx + hw, tp), (cx, tp + hh), (cx - hw, tp)], "bx"))
        lead = line(256, tp, cx, tp) + f'<circle class="dot" cx="{cx}" cy="{tp}" r="2.5"/>'
        if i == n:  # the goal landing
            flag = line(cx, tp, cx, tp - 34, "ln pole") + poly([(cx, tp - 34), (cx + 20, tp - 28), (cx, tp - 22)], "flag")
            blocks.append(g(i, faces + flag, cls="stp goal"))
            labels.append(lead + text(250, tp - 8, "Goal", 230, "ot bd", "end", 1, "top") + text(250, tp + 6, goal, 230, "nt", "end", 2, "top"))
        else:
            state = "focal" if i + 1 == cur else ("done" if i + 1 < cur else "")
            blocks.append(g(i, faces, cls=f"stp {state}".strip(), attrs=f' data-k="{i + 1}" data-x="{cx}" data-y="{tp}"'))
            labels.append(lead + text(250, tp + 4, steps[i]["label"], 230, "ot bd", "end", 1, "top"))
    cx, tp = at[cur - 1]
    # The marker is drawn twice: a wide surface-colored copy under it keeps it readable on the accent.
    body = '<circle cx="0" cy="-24" r="5"/><path d="M0 -19 V-8 M0 -8 L-5 2 M0 -8 L5 2 M-6 -14 H6"/>'
    man = (f'<g class="climber" style="transform:translate({cx}px,{tp}px)"><g class="halo">{body}</g>'
           f'<g class="man">{body}</g></g>')
    here = ' aria-current="step"'
    items = "".join(f'<li{here if k + 1 == cur else ""}><b>{E(s["label"])}</b> {E(s.get("adds", ""))}'
                    f'{" (can undo)" if s.get("undo") else ""}</li>' for k, s in enumerate(steps))
    controls = ('<div class="vv-ctl"><button type="button" data-go="-1">Previous</button>'
                f'<button type="button" data-go="1">Next</button><output>Step {cur} of {n}</output></div>'
                f'<ol class="vv-panel">{items}</ol>')
    return W, floor0 + hh + 14, "".join(blocks) + "".join(labels) + man, {"kind": "climber", "controls": controls, "fig": f' data-cur="{cur}"'}


def _lanes(d):
    lanes = [norm(l, "name") for l in d["lanes"]]
    names = [l["name"] for l in lanes]
    steps = []
    for s in d["steps"]:
        s = norm(s)
        s["li"] = s["lane"] - 1 if isinstance(s["lane"], int) else names.index(s["lane"])
        steps.append(s)
    return lanes, names, steps, [norm(l) for l in d.get("loops", [])]


def swimlane(d, uid):
    """Lanes are columns and steps run down the page, with handoff arrows and dashed loop-backs."""
    lanes, names, steps, loops = _lanes(d)
    gut = 16 + len(loops) * 22 + 96 if loops else 0
    lw = (740 - gut) / len(names)
    w = lw - 14
    bh = max(54, max(len(wrap(f'{i + 1}. {st["label"]}', w - 8, 12)) for i, st in enumerate(steps)) * 16 + 24)  # tall enough for the longest label
    rh = bh + 20
    xg = 10 + len(names) * lw
    h = 50 + len(steps) * rh
    out = []
    for k, name in enumerate(names):
        x = 10 + k * lw
        out.append(box(x + 4, 6, lw - 8, 30, "lh", 4) + text(x + lw / 2, 21, name, lw - 14, "ot bd sm", max_lines=2)
                   + (line(x, 44, x, h, "ln dash faint") if k else ""))
    pos = []
    for i, s in enumerate(steps):
        x, y = 10 + s["li"] * lw + 7, 50 + i * rh
        pos.append((x, y))
        body = box(x, y, w, bh) + text(x + w / 2, y + bh / 2, f'{i + 1}. {s["label"]}', w - 8, "tx sm", max_lines=3)
        if i:
            px, py = pos[i - 1][0] + w / 2, pos[i - 1][1] + bh
            cx = x + w / 2
            if abs(px - cx) < 1:
                body += arrow(cx, py, cx, y)
            else:
                body += f'<path class="ln" d="M{px:.1f} {py} V{py + 10} H{cx:.1f} V{y - 4}"/>' + head(cx, y, math.pi / 2)
        out.append(g(i, body, bool(s.get("gate"))))
    for k, loop in enumerate(loops):
        (fx, fy), (tx, ty) = pos[loop["from"] - 1], pos[loop["to"] - 1]
        gx = xg + 16 + k * 22
        out.append(g(len(steps) + k, f'<path class="ln dash" d="M{fx + w:.1f} {fy + bh / 2} H{gx:.1f} V{ty + bh / 2} H{tx + w + 4:.1f}"/>'
                     + head(tx + w, ty + bh / 2, math.pi)
                     + text(xg + 16 + len(loops) * 22, fy + bh / 2 - 12, loop.get("label", ""), 92, "nt", "start", 3, "top"), cls="lp"))
    if any(s.get("gate") for s in steps):
        out.append(text(10, h + 12, "Thick outline: a person must approve this step.", 700, "nt", "start", 1, "top"))
        h += 18
    return W, h + 4, "".join(out), {}


def swim_run(d, uid):
    """Bold look: steps run left to right in two bands (people who approve above, the work below)."""
    lanes, names, steps, loops = _lanes(d)
    front = {k for k, l in enumerate(lanes) if l.get("front")} or {s["li"] for s in steps if s.get("gate")} or {0}
    n, sp = len(steps), 76
    w = max(W, 60 + n * sp)
    yf, mid, yb = 120, 205, 290
    pts = [(60 + i * sp, yf if s["li"] in front else yb) for i, s in enumerate(steps)]
    top_names = " / ".join(names[k] for k in sorted(front))
    bot_names = " / ".join(nm for k, nm in enumerate(names) if k not in front)
    out = [line(20, mid, w - 20, mid, "ln heavy"),
           text(20, mid - 8, top_names, 400, "nt bd", "start", 1, "top"),
           text(20, mid + 16, bot_names, 400, "nt bd", "start", 1, "top")]
    names_r = 20 + max(len(t) for v in (top_names, bot_names) for t in wrap(v, 400, 11)) * 11 * .58 + 10  # right edge of the lane names
    names_b = mid + 16 + len(wrap(bot_names, 400, 11)) * 14  # bottom of the lane names
    path = "".join(f'{"M" if i == 0 else "H"}{x:.0f}' + (f" {y}" if i == 0 else "") + (f' H{(x + pts[i + 1][0]) / 2:.0f} V{pts[i + 1][1]}' if i < n - 1 else "")
                   for i, (x, y) in enumerate(pts))
    out.append(f'<path class="ln" d="{path}"/>')
    for k, loop in enumerate(loops):
        (fx, fy), (tx, ty) = pts[loop["from"] - 1], pts[loop["to"] - 1]
        # The arc bows toward the middle line; each loop bows a little further so labels do not stack.
        qx = (fx + tx) / 2
        if fy == ty:
            bow = (90 + k * 36) * (1 if fy == yf else -1)
            qy, laby = fy + bow, fy + bow / 2 - 5
        else:
            qx, qy = qx - 30 - k * 20, mid
            laby = mid + (-8 - k * 14 if ty > fy else 18 + k * 14)
        ang = math.atan2(ty - qy, tx - qx)
        ex, ey = tx - 15 * math.cos(ang), ty - 15 * math.sin(ang)
        # A label that would land on the lane names at the left edge moves right, clear of them.
        lab = loop.get("label", "")
        ls = wrap(lab, 200, 11)
        lw_ = max(len(t) for t in ls) * 11 * .56
        labx = qx
        if qx - lw_ / 2 < names_r and laby - 10 < names_b and laby + len(ls) * 14 > mid - 20:
            labx = names_r + lw_ / 2
        out.append(g(n + k, f'<path class="ln dash" d="M{fx} {fy} Q{qx:.0f} {qy:.0f} {ex:.1f} {ey:.1f}"/>' + head(ex, ey, ang)
                     + text(labx, laby, lab, 200, "nt", max_lines=1, v="top"), cls="lp", attrs=f' data-k="{k}"'))
    for i, s in enumerate(steps):
        x, y = pts[i]
        up = y == yf
        body = f'<circle class="bx nd" cx="{x}" cy="{y}" r="18"/>' + text(x, y, i + 1, 30, "tx bd sm", max_lines=1)
        body += text(x, y - 36 if up else y + 48, s["label"], sp - 4, "ot sm", max_lines=4, v="bot" if up else "top")
        body += text(x, y - 22 if up else y + 32, names[s["li"]], sp + 20, "nt", max_lines=1, v="top")
        out.append(g(i, body, bool(s.get("gate"))))
    out.append('<circle class="tk" r="7"/>')
    runs = '<button type="button" data-run="-1" aria-pressed="true">Clean run</button>' + "".join(
        f'<button type="button" data-run="{k}" aria-pressed="false">{E(l.get("label", f"Loop {k + 1}"))}</button>' for k, l in enumerate(loops))
    controls = (f'<div class="vv-ctl">{runs}<button type="button" data-act="play">Play</button>'
                '<button type="button" data-act="pause">Pause</button><span>Steps run again: <output>0</output></span></div>')
    attrs = f" data-pts='{json.dumps(pts)}' data-loops='{json.dumps([[l['from'], l['to']] for l in loops])}'"
    return w, 410, "".join(out), {"kind": "run", "controls": controls, "svg": attrs}


def decision_tree(d, uid):
    def kids(node):
        return node.get("answers", [])

    def leaves(node):
        return sum(leaves(a) for a in kids(node)) if kids(node) else 1

    def items(node):
        v = node.get("outcome")
        return v if isinstance(v, list) else None

    slot = 720 / leaves(d)
    bw = min(170, slot - 12)

    def height(node):
        if items(node):
            return sum(max(30, _need(i, bw - 20)) + 6 for i in items(node)) + 10
        return max(50, _need(node.get("question") or node.get("outcome") or "", bw))

    row_h = {}

    def measure(node, depth):
        row_h[depth] = max(row_h.get(depth, 0), height(node))
        for a in kids(node):
            measure(a, depth + 1)

    measure(d, 0)
    tops, y = {}, 12
    for k in range(len(row_h)):
        tops[k] = y
        y += row_h[k] + 56
    slots, out = [0], []

    def place(node, depth):
        top, h = tops[depth], height(node)
        ch = [(a, place(a, depth + 1)) for a in kids(node)]
        if ch:
            x = sum(c[1][0] for c in ch) / len(ch)
        else:
            x = 20 + slot * (slots[0] + .5)
            slots[0] += 1
        body = ""
        for a, (kx, ktop, _) in ch:
            body += arrow(x, top + h, kx, ktop)
            if a.get("label"):  # the condition sits beside the connector, on its outer side
                mx, my = (x + kx) / 2, (top + h + ktop) / 2
                ddx, ddy = kx - x, ktop - (top + h)
                size = math.hypot(ddx, ddy) or 1
                nx, ny = ddy / size, -ddx / size  # a normal to the line, flipped to point up or out
                if ny > 0:
                    nx, ny = -nx, -ny
                anchor = "middle" if abs(nx) < .5 else ("start" if nx > 0 else "end")
                body += text(mx + nx * 10, my + ny * 10 - (6 if anchor == "middle" else 0), a["label"], max(60, slot - 24), "nt", anchor, v="bot" if anchor == "middle" else "mid")
        if items(node):
            body += box(x - bw / 2, top, bw, h, "bx lf", 14)
            yy = top + 8
            for it in items(node):
                chip = max(30, _need(it, bw - 20))
                body += _cell(x - bw / 2 + 10, yy, bw - 20, chip, it, tcls="tx")
                yy += chip + 6
        else:
            label = node.get("question") or node.get("outcome") or ""
            body += _cell(x - bw / 2, top, bw, h, label, cls="bx" if ch else "bx lf", tcls="tx bd" if ch else "tx", rx=6 if ch else 22)
        out.append(g(depth, body, bool(node.get("recommended")) and not ch))
        return x, top, h

    place(d, 0)
    return W, y - 56 + 10, "".join(reversed(out)), {}


def debugging_trail(d, uid):
    checks = [norm(c, "test") for c in d["checks"]]
    step = 700 / len(checks)
    out = [text(30, 22, "Symptom: " + str(d["symptom"]), 700, "ot bd", "start", 1, "top"), line(30, 74, 730, 74)]
    for i, c in enumerate(checks):
        cx = 30 + step * (i + .5)
        hit = str(c.get("verdict", "ruled out")).lower().startswith("confirm")
        lines = len(wrap(c["test"], step - 10, 13, 3))
        body = f'<circle class="dot{"" if hit else " ho"}" cx="{cx:.1f}" cy="74" r="8"/>'
        body += text(cx, 58, "confirmed" if hit else "ruled out", step, "mk", max_lines=1, v="top")
        body += text(cx, 102, c["test"], step - 10, "ot", v="top")
        if c.get("result"):
            body += text(cx, 104 + lines * 16, c["result"], step - 10, "nt", v="top")
        out.append(g(i, body, hit))
    n = len(checks)
    out.append(g(n, box(30, 206, 340, 58) + text(200, 235, "Root cause: " + str(d["cause"]), 320), True))
    if d.get("fix"):
        out.append(g(n + 1, arrow(374, 235, 396, 235) + box(400, 206, 330, 58) + text(565, 235, "Fix: " + str(d["fix"]), 310)))
    return W, 276, "".join(out), {}


def learning_path(d, uid):
    topics = [norm(t) for t in d["topics"]]
    n = len(topics)
    names = [t["label"] for t in topics]
    pts = [(170 + 420 * i / max(1, n - 1), 330 - 270 * i / max(1, n - 1)) for i in range(n)]
    out = ['<path class="ln" d="M' + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + '"/>']
    for i, t in enumerate(topics):
        x, y = pts[i]
        left = i % 2 == 0
        tx, anchor = (x - 14, "end") if left else (x + 14, "start")
        after = str(t.get("after", "")) + (f' ({t["time"]})' if t.get("time") else "")
        body = f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="8"/>'
        if left:
            rows = len(wrap(after, 150, 11, 2)) if after else 0
            body += text(tx, y - 8 - rows * 14 - (2 if rows else 0), t["label"], 150, "ot bd", anchor, 2, "bot")
            body += text(tx, y - 8, after, 150, "nt", anchor, 2, "bot")
        else:
            body += text(tx, y + 18, t["label"], 150, "ot bd", anchor, 1, "top") + text(tx, y + 33, after, 150, "nt", anchor, 2, "top")
        need = t.get("needs")
        if need in names and names.index(need) != i - 1:
            px, py = pts[names.index(need)]
            body += f'<path class="ln dash" d="M{px:.1f} {py:.1f} Q{(px + x) / 2 + 50:.1f} {(py + y) / 2 + 50:.1f} {x:.1f} {y:.1f}"/>'
        out.append(g(i, body, i == n - 1))
    return W, 390, "".join(out), {}


def story_spine(d, uid):
    beats = [norm(b, "text") for b in d["beats"]]
    n = len(beats)
    step = 720 / n
    dips = [40, 90, 60, 10, 0, 0, 0, 0]
    focal = next((i for i, b in enumerate(beats) if b.get("focal")),
                 next((i for i, b in enumerate(beats) if str(b.get("label", "")).lower() == "turn"), n - 1))
    out = []
    for i, b in enumerate(beats):
        x, y, w = 20 + i * step + 5, 30 + dips[i], step - 10
        body = box(x, y, w, 118) + text(x + w / 2, y + 59, b["text"], w - 12, "tx sm", max_lines=6)
        body += text(x + w / 2, y - 8, b.get("label", ""), w, "mk", max_lines=1, v="top")
        if b.get("quote"):
            body += text(x + w / 2, y + 134, b["quote"], w, "nt", max_lines=2, v="top")
        out.append(g(i, body, i == focal))
    return W, 290, "".join(out), {}


def journey(d, uid):
    stages = [norm(s) for s in d["stages"]]
    n = len(stages)
    step = 700 / n
    feel = [min(5, max(1, float(s.get("feeling", 3)))) for s in stages]
    focal = next((i for i, s in enumerate(stages) if s.get("focal")), feel.index(min(feel)))
    pts = [(30 + step * (i + .5), 200 - (f - 3) * 26) for i, f in enumerate(feel)]
    out = [text(30, 20, d.get("person", ""), 700, "ot bd", "start", 1, "top"), line(30, 200, 730, 200, "ln dash faint"),
           text(730, 20, "the line shows the feeling: higher is better", 400, "nt", "end", 1, "top"),
           '<path class="ln" d="M' + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + '"/>']
    for i, s in enumerate(stages):
        x, y = pts[i]
        body = text(x, 48, s["label"], step - 8, "ot bd", max_lines=2, v="top")
        body += text(x, 84, s.get("does", ""), step - 8, "nt", max_lines=3, v="top")
        body += f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="8"/>'
        if s.get("touchpoint"):
            body += text(x, 282, s["touchpoint"], step, "mk", max_lines=1, v="top")
        out.append(g(i, body, i == focal))
    return W, 296, "".join(out), {}


def _limit(d):
    """The optional threshold of a chart: (value, label) or None. Its label is printed as "--- label"."""
    lim = d.get("limit")
    if lim is None:
        return None
    if not isinstance(lim, dict) or "value" not in lim:
        raise ValueError("limit needs a value (and an optional label)")
    return float(lim["value"]), str(lim.get("label", f'{float(lim["value"]):g}'))


def chart(d, uid):
    series = [norm(s) for s in d["series"]]
    n, unit = len(series), str(d.get("unit", ""))
    step = 700 / n
    lim = _limit(d)
    top = max([float(s["value"]) for s in series] + ([lim[0]] if lim else [])) or 1
    out = [text(30, 20, unit, 400, "mk", "start", 1, "top"), line(30, 220, 730, 220)]
    if lim:  # a dashed line across the bars at the threshold; its label sits in the header row, right
        ly = 220 - lim[0] / top * 160
        out.append(line(30, ly, 730, ly, "ln dash heavy"))
        out.append(text(730, 20, "--- " + lim[1], 290, "nt", "end", 1, "top"))
    for i, s in enumerate(series):
        w = min(70, step - 14)
        cx = 30 + step * (i + .5)
        bh = max(2, float(s["value"]) / top * 160)
        body = box(cx - w / 2, 220 - bh, w, bh, rx=2) + text(cx, 212 - bh, f'{float(s["value"]):g}', step, "ot bd", max_lines=1, v="top")
        body += text(cx, 240, s["label"], step - 6, "ot", max_lines=2, v="top")
        out.append(g(i, body, s["label"] == d.get("callout")))
    if d.get("source"):
        out.append(text(30, 286, "Source: " + str(d["source"]), 700, "nt", "start", 1, "top"))
    return W, 296, "".join(out), {}


def _ring(names, cx, cy, rx, ry, hw, hh):
    n = len(names)
    return [(cx + rx * math.cos(-math.pi / 2 + 2 * math.pi * i / n), cy + ry * math.sin(-math.pi / 2 + 2 * math.pi * i / n), hw, hh) for i in range(n)]


def _zone_map(d, uid):
    """Parts grouped in dashed zones, left to right. Links between neighbouring zones are short; labels sit above them."""
    zones = [str(z) for z in d["zones"]]
    nz = len(zones)
    parts = [norm(p, "name") for p in d["parts"]]
    for p in parts:
        if p.get("zone") not in zones:
            raise ValueError(f'part {p["name"]!r} needs a zone from {zones}')
    gap = {2: 180, 3: 150}.get(nz, 84)
    cw = (720 - gap * (nz - 1)) / nz
    inner = cw - 24
    stacks = [[p for p in parts if p["zone"] == z] for z in zones]
    # Inside a zone, put linked parts next to each other when the stack is small enough to try every order,
    # so a link never has to jump over a part (its label would then fight the connectors between zones).
    import itertools
    for si, st in enumerate(stacks):
        names_ = [q["name"] for q in st]
        inner_links = [(l["from"], l["to"]) for l in d.get("links", []) if l["from"] in names_ and l["to"] in names_]
        if inner_links and len(st) <= 6:
            def score(order):
                return (-sum(abs(order.index(f) - order.index(t)) == 1 for f, t in inner_links), sum(abs(order.index(n) - i) for i, n in enumerate(names_)))
            best = min(itertools.permutations(names_), key=lambda o: score(list(o)))
            stacks[si] = [next(q for q in st if q["name"] == n) for n in best]
    need = {p["name"]: max(44, _need(p["name"], inner, p.get("note", ""))) for p in parts}
    # Two links between the same two parts in different zones run side by side; make both parts tall enough
    # that the connectors on that side sit 36 px apart, so each label pill stays clear of the other line.
    zone_of = {p["name"]: p["zone"] for p in parts}
    cross = [(l["from"], l["to"]) for l in d.get("links", []) if zone_of[l["from"]] != zone_of[l["to"]]]
    for f, t in set(cross):
        if sum({f, t} == {a, b} for a, b in cross) > 1:
            for nm in (f, t):
                need[nm] = max(need[nm], (sum(nm in (a, b) for a, b in cross) + 1) * 36)
    th =max(len(wrap(z, cw - 16, 13)) for z in zones) * 16 + 22
    pg = 14
    for link in d.get("links", []):
        zs = {q["name"]: z for z, st in zip(zones, stacks) for q in st}
        order = [q["name"] for st in stacks for q in st if zs[q["name"]] == zs[link["from"]]]
        if link.get("label") and zs[link["from"]] == zs[link["to"]] and abs(order.index(link["from"]) - order.index(link["to"])) == 1:
            pg = max(pg, len(wrap(link["label"], 100, 11)) * 14 + 12 + 16)
    col = max(sum(need[p["name"]] for p in st) + pg * (len(st) - 1) for st in stacks)
    pos, out = {}, []
    for k, (z, st) in enumerate(zip(zones, stacks)):
        x = 20 + k * (cw + gap)
        body = box(x, 8, cw, th + col + 28, "bx gh", 8) + text(x + cw / 2, 8 + th / 2 + 3, z, cw - 16, "ot bd")
        h_each = (col - pg * (len(st) - 1)) / max(1, len(st))
        y = 8 + th + 14
        for p in st:
            pos[p["name"]] = (x + 12, y, inner, h_each, k)
            body += _cell(x + 12, y, inner, h_each, p["name"], p.get("note", "")) if p["name"] != d.get("focal") else ""
            y += h_each + pg
        out.append(g(k, body))
    for p in parts:
        if p["name"] == d.get("focal"):
            x, y, w, h, _ = pos[p["name"]]
            out.append(g(nz, _cell(x, y, w, h, p["name"], p.get("note", "")), True))
    zrect = [(20 + k * (cw + gap), 8, 20 + k * (cw + gap) + cw, 8 + th + col + 28) for k in range(nz)]
    prect = [(x, y, x + w, y + h) for x, y, w, h, _ in pos.values()]

    def pill_rect(cx_, cy_, label, px_):
        ls = wrap(label, px_, 11)
        w_, h_ = max(len(t) for t in ls) * 11 * .56 + 2 * PAD, len(ls) * 14 + 12
        return (cx_ - w_ / 2, cy_ - h_ / 2, cx_ + w_ / 2, cy_ + h_ / 2)

    def seg_hits(seg, r):
        (x1, y1), (x2, y2) = seg
        n = int(math.hypot(x2 - x1, y2 - y1) / 2) + 1
        return any(r[0] - 1 <= x1 + (x2 - x1) * i / n <= r[2] + 1 and r[1] - 1 <= y1 + (y2 - y1) * i / n <= r[3] + 1 for i in range(n + 1))

    # first every connector, so a label can be kept off every other connector
    links, drawn = d.get("links", []), []
    att = {}  # connectors that meet one side of a part are spread along that side, so they do not converge on one point
    for k, link in enumerate(links):
        pa, pb = pos[link["from"]], pos[link["to"]]
        if pa[4] != pb[4]:
            fwd = pb[4] > pa[4]
            att.setdefault((link["from"], "r" if fwd else "l"), []).append((pb[1] + pb[3] / 2, k, "from"))
            att.setdefault((link["to"], "l" if fwd else "r"), []).append((pa[1] + pa[3] / 2, k, "to"))

    def attach(name, side, k, role):
        lst = sorted(att[(name, side)])
        i = next(j for j, t in enumerate(lst) if t[1] == k and t[2] == role)
        _, y_, _, h_, _ = pos[name]
        return y_ + h_ * (i + 1) / (len(lst) + 1)

    for k, link in enumerate(links):
        ax, ay, aw, ah, az = pos[link["from"]]
        bx_, by_, bw_, bh_, bz = pos[link["to"]]
        if az == bz:
            order = [q["name"] for q in stacks[az]]
            if abs(order.index(link["from"]) - order.index(link["to"])) == 1:
                down = by_ > ay
                x1, y1, x2, y2 = ax + aw / 2, (ay + ah if down else ay), bx_ + bw_ / 2, (by_ if down else by_ + bh_)
                drawn.append((arrow(x1, y1, x2, y2), [((x1, y1), (x2, y2))], [((x1 + x2) / 2, (y1 + y2) / 2)], "in", 100))
            else:  # a link that skips a part runs down the side of the zone, label in the gap beside it
                last = az == nz - 1
                xr, sgn = (ax if last else ax + aw), (-1 if last else 1)
                ya_, yb_ = ay + ah / 2 + 6, by_ + bh_ / 2 + 6
                shaft = (f'<path class="ln" d="M{xr:.1f} {ya_:.1f} H{xr + 7 * sgn:.1f} V{yb_:.1f} H{xr + sgn:.1f}"/>' + head(xr, yb_, 0 if last else math.pi))
                segs = [((xr, ya_), (xr + 7 * sgn, ya_)), ((xr + 7 * sgn, ya_), (xr + 7 * sgn, yb_)), ((xr + 7 * sgn, yb_), (xr, yb_))]
                lw_ = pill_rect(0, 0, link.get("label", "x"), 100)[2]
                cands = [(xr + sgn * (24 + lw_), (ya_ + yb_) / 2 + dy_) for dy_ in (0, -20, 20, -40, 40, -60, 60, -80, 80, -100, 100, -120, 120)]
                drawn.append((shaft, segs, cands, "side", 100))
        else:
            fwd = bz > az
            x1, x2 = (ax + aw if fwd else ax), (bx_ if fwd else bx_ + bw_)
            y1, y2 = attach(link["from"], "r" if fwd else "l", k, "from"), attach(link["to"], "l" if fwd else "r", k, "to")
            cands = [(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t) for t in sorted((i / 20 for i in range(1, 20)), key=lambda v: abs(v - .5))]
            drawn.append((arrow(x1, y1, x2, y2), [((x1, y1), (x2, y2))], cands, "cross", gap * abs(bz - az) - 16 - 2 * PAD))
    placed = []
    for k, (link, (shaft, segs, cands, kind, px_)) in enumerate(zip(links, drawn)):
        label, out_label = link.get("label", ""), ""
        others = [sg for j, dr in enumerate(drawn) if j != k for sg in dr[1]]
        best = None
        for cx_, cy_ in (cands if label else []):
            r_ = pill_rect(cx_, cy_, label, px_)
            r_ = (r_[0] - 3, r_[1] - 3, r_[2] + 3, r_[3] + 3)  # a pill keeps 3 px clear of every border and connector
            bad = sum(_rect_hit(r_, o) for o in prect) + sum(_rect_hit(r_, o) for o in placed) + sum(seg_hits(sg, r_) for sg in others)
            bad += not (6 <= r_[0] and r_[2] <= W - 6 and 6 <= r_[1] and r_[3] <= 8 + th + col + 28 + 2)  # inside the picture
            if kind != "in":  # between zones and beside them a label stays out of every zone border
                bad += sum(_rect_hit(r_, z) for z in zrect)
            if best is None or bad < best[0]:
                best = (bad, cx_, cy_, r_)
            if bad == 0:
                break
        if label:
            placed.append(best[3])
            out_label = _pill(best[1], best[2], label, px_)
        out.append(g(nz + 1 + k, shaft + out_label, bool(link.get("focal")), "lk"))
    return W, 8 + th + col + 28 + 8, "".join(out), {}


def system_map(d, uid):
    if d.get("zones"):
        return _zone_map(d, uid)
    parts = [norm(p, "name") for p in d["parts"]]
    names = [p["name"] for p in parts]
    hw = 65 if len(names) <= 8 else 52
    boxes = _ring(names, 380, 210, 380 - hw - 22, 160, hw, 22)
    focal = d.get("focal")
    out = []
    links = d.get("links", [])
    pair = [tuple(sorted((l["from"], l["to"]))) for l in links]
    shafts = []
    for k, link in enumerate(links):
        a, b = boxes[names.index(link["from"])], boxes[names.index(link["to"])]
        # Links that join the same two parts run side by side, shifted along the normal of the pair,
        # so each one keeps its own line and its own label.
        same = [j for j in range(len(links)) if pair[j] == pair[k]]
        p, q = boxes[names.index(pair[k][0])], boxes[names.index(pair[k][1])]
        size = math.hypot(q[0] - p[0], q[1] - p[1]) or 1
        nx, ny = -(q[1] - p[1]) / size, (q[0] - p[0]) / size
        lim = abs(nx) * hw + abs(ny) * 22 - 6  # a shifted line still leaves from inside both boxes
        ext = max([abs(nx) * s[0] / 2 + abs(ny) * s[1] / 2 for s in (_pill_size(links[j]["label"], 120) for j in same if links[j].get("label"))] or [0])
        step = min(2 * lim / max(1, len(same) - 1), 2 * ext + 10)  # far enough apart that a label pill clears the next line
        off = (same.index(k) - (len(same) - 1) / 2) * step

        def clip(src, dst):
            x0, y0 = src[0] + off * nx, src[1] + off * ny
            dx, dy = dst[0] - src[0], dst[1] - src[1]
            t = min((src[0] + math.copysign(hw, dx) - x0) / dx if dx else 9e9, (src[1] + math.copysign(22, dy) - y0) / dy if dy else 9e9)
            return x0 + dx * t, y0 + dy * t
        (x1, y1), (x2, y2) = clip(a, b), clip(b, a)
        shafts.append((x1, y1, x2, y2))
    placed = []
    brect = [(x - hw, y - hh, x + hw, y + hh) for x, y, _, hh in boxes]
    for k, link in enumerate(links):
        x1, y1, x2, y2 = shafts[k]
        label = ""
        if link.get("label"):
            # The label sits on its own line, at the middle when that spot is free of other labels, lines and boxes.
            pw, ph = _pill_size(link["label"], 120)
            best = None
            for t in sorted((i / 20 for i in range(4, 17)), key=lambda v: abs(v - .5)):
                cx, cy = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
                r = (cx - pw / 2 - 3, cy - ph / 2 - 3, cx + pw / 2 + 3, cy + ph / 2 + 3)
                bad = sum(_rect_hit(r, o) for o in placed + brect)
                bad += sum(any(r[0] <= s[0] + (s[2] - s[0]) * i / 40 <= r[2] and r[1] <= s[1] + (s[3] - s[1]) * i / 40 <= r[3] for i in range(41))
                           for j, s in enumerate(shafts) if j != k)
                if best is None or bad < best[0]:
                    best = (bad, cx, cy, r)
                if bad == 0:
                    break
            placed.append(best[3])
            label = _pill(best[1], best[2], link["label"], 120)
        out.append(g(len(names) + k, arrow(x1, y1, x2, y2) + label, bool(link.get("focal")), "lk"))
    for i, (x, y, _, hh) in enumerate(boxes):
        out.append(g(i, box(x - hw, y - hh, hw * 2, hh * 2) + text(x, y, names[i], hw * 2 - 10, "tx", max_lines=2), names[i] == focal))
    return W, 420, "".join(out), {}


def loop(d, uid):
    stages = [norm(s) for s in d["stages"]]
    names = [s["label"] for s in stages]
    n = len(names)
    boxes = _ring(names, 380, 175, 200, 105, 66, 22)
    leave = names.index(d["exit"]) if d.get("exit") in names else n - 1
    out = []
    for i in range(n):
        out.append(g(i, edge(boxes[i], boxes[(i + 1) % n])[0]))
    for i, (x, y, hw, hh) in enumerate(boxes):
        out.append(g(i, box(x - hw, y - hh, hw * 2, hh * 2) + text(x, y, names[i], hw * 2 - 10, "tx", max_lines=2),
                     names[i] == d.get("gate") or bool(stages[i].get("gate"))))
    if d.get("start"):
        out.append(arrow(150, 40, boxes[0][0] - 70, boxes[0][1] - 8) + text(20, 28, "Start: " + str(d["start"]), 220, "ot", "start", 2, "top"))
    if d.get("end"):
        right = boxes[leave][0] >= 380  # the exit arrow leaves toward the nearer bottom corner
        shaft, _ = edge(boxes[leave], (650 if right else 110, 322, 1, 1), "ln dash")
        out.append(shaft + text(740 if right else 20, 340, "Ends: " + str(d["end"]), 300, "ot", "end" if right else "start", 1, "top"))
    return W, 362, "".join(out), {}


def annotated_screenshot(d, uid):
    marks = [norm(m, "text") for m in d["marks"]]
    h = W * float(d.get("height", 428)) / float(d.get("width", 760))
    out = [f'<image href="{E(d["image"])}" x="0" y="0" width="{W}" height="{h:.0f}" preserveAspectRatio="xMidYMid slice"/>',
           box(0.5, 0.5, W - 1, h - 1, "fr", 4)]
    for k, m in enumerate(marks):
        x, y, ly = W * float(m["x"]) / 100, h * float(m["y"]) / 100, h + 26 + k * 26
        body = f'<circle class="pin" cx="{x:.1f}" cy="{y:.1f}" r="13"/>' + text(x, y, k + 1, 30, "pn", max_lines=1)
        body += f'<circle class="pin" cx="14" cy="{ly:.1f}" r="10"/>' + text(14, ly, k + 1, 30, "pn", max_lines=1)
        body += text(34, ly, m["text"], 700, "ot", "start", 1)
        out.append(g(k, body, bool(m.get("focal"))))
    return W, h + 26 + len(marks) * 26, "".join(out), {}


FS["pn"], LH["pn"] = 12, 14
FS["bl"], LH["bl"] = 18, 26  # big-number label
FS["qn"], LH["qn"] = 13, 16  # quadrant corner name


# ---- round 2: eight shapes whose drawing carries the message ----
PAD = 12  # room between any text block and the border of its box, in px; the drawn text is a little taller than its block


def _need(label, w, note="", max_lines=3):
    """Height of a box of width `w` that holds `label` (and a small `note`) with PAD px on every side."""
    px = w - 2 * PAD - 6
    h = len(wrap(label, px, 13, max_lines)) * 16 * K()
    if note:
        h += 4 + len(wrap(note, px, 11, 2)) * 14 * K()
    return h + 2 * PAD


def _cell(x, y, w, h, label, note="", cls="bx", tcls="tx bd", max_lines=3, rx=6):
    """A box with its label (and note) centered inside; size it with `_need` so the text never touches the border."""
    px = w - 2 * PAD - 6
    lh = len(wrap(label, px, 13, max_lines)) * 16 * K()
    nh = 4 + len(wrap(note, px, 11, 2)) * 14 * K() if note else 0
    top = y + (h - lh - nh) / 2
    out = box(x, y, w, h, cls, rx) + text(x + w / 2, top + lh / 2, label, px, tcls, max_lines=max_lines)
    if note:
        out += text(x + w / 2, top + lh + 4 + (nh - 4) / 2, note, px, "nt in", max_lines=2)
    return out


def _bez(p, t):
    """Point at t on a cubic Bezier given four (x, y) points."""
    a, b, c, e = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
    return tuple(a * p[0][k] + b * p[1][k] + c * p[2][k] + e * p[3][k] for k in (0, 1))


def _pill_size(label, px=110):
    """Width and height of a label pill; on the phone drawing the text is larger, so the pill is too."""
    lines = wrap(label, px, 11, 3)
    return max(len(s) for s in lines) * _f(11) * .56 + 2 * PAD, len(lines) * 14 * K() + 12


def _pill(cx, cy, label, px=110):
    """A small label sitting on a line, with room around the text."""
    w, h = _pill_size(label, px)
    return box(cx - w / 2, cy - h / 2, w, h, "pill", 4) + text(cx, cy, label, px, "nt", max_lines=3)


def _pill_left(x, cy, label, px=110):
    """A pill whose left edge is at x; returns (svg, width, height)."""
    w, h = _pill_size(label, px)
    return _pill(x + w / 2, cy, label, px), w, h


def fork(d, uid):
    """A question the input must answer: a diamond sized to it, then 2 or 3 paths labelled with their condition."""
    br = [norm(b) for b in d["branches"]]
    n = len(br)
    if not 2 <= n <= 3:
        raise ValueError("fork needs 2 or 3 branches")
    shared = d.get("shared")
    cx, bw, col = 380, 220, (240 if n == 3 else 280)
    ih = _need(d["input"], 280)
    qlines = wrap(d["question"], 200, 13, 3)
    a, b = max(len(t) for t in qlines) * 7.6 / 2 + PAD, len(qlines) * 16 / 2 + PAD
    hw = max(110, a + 2 * b)  # the text box (2a by 2b) must fit inside the diamond: a/hw + b/hh <= 1 with hh = hw/2
    hh = hw / 2
    dtop = 8 + ih + 26
    cy = dtop + hh
    ys = cy + hh + 120
    bh = max(_need(x["label"], bw, x.get("result", "")) for x in br)
    live = next((k for k, x in enumerate(br) if x.get("live") or (d.get("accent") and d["accent"] == x["label"])), None)  # none live: nothing accented
    out = [g(0, _cell(cx - 140, 8, 280, ih, d["input"]) + arrow(cx, 8 + ih, cx, dtop))]
    out.append(g(1, poly([(cx, dtop), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy)], "bx") + text(cx, cy, d["question"], 200, "tx bd", max_lines=3)))
    for k, x in enumerate(br):
        bx = cx + (k - (n - 1) / 2) * col
        on = k == live
        hs = 14 if on else 8  # the live path gets the bigger arrowhead
        p = [(cx, cy + hh), (cx, cy + hh + 50), (bx, ys - 60), (bx, ys - hs / 2)]
        path = (f'<path class="ln" d="M{p[0][0]} {p[0][1]:.1f} C{p[1][0]} {p[1][1]:.1f} {bx:.1f} {p[2][1]:.1f} {bx:.1f} {p[3][1]:.1f}"/>'
                + head(bx, ys, math.pi / 2, hs))
        mx, my = _bez(p, .78)
        body = path + _cell(bx - bw / 2, ys, bw, bh, x["label"], x.get("result", "")) + (_pill(mx, my, x["when"]) if x.get("when") else "")
        if shared:
            body += arrow(bx, ys + bh, bx, ys + bh + 44, "ln", hs)
        out.append(g(k + 2, body, on, "lk br"))
    h = ys + bh + 8
    if shared:
        sy = ys + bh + 48
        sh = _need(shared, 700)
        out.append(g(n + 2, _cell(20, sy, 720, sh, shared, cls="bx sh", tcls="tx"), d.get("accent") == "shared"))
        h = sy + sh + 8
    return W, h, "".join(out), {}


def _leave(cx, cy, R, a, box_, step):
    """Walk along a circle from angle `a` until the point is outside the box (center x, y, half w, half h)."""
    for _ in range(600):
        a += step
        if abs(cx + R * math.cos(a) - box_[0]) > box_[2] + 5 or abs(cy + R * math.sin(a) - box_[1]) > box_[3] + 5:
            break
    return a


def cycle(d, uid):
    """Stages on a circle, arrows round it (last back to first), the point in the middle, an optional entry and exit."""
    st = [norm(s) for s in d["stages"]]
    n = len(st)
    if not 3 <= n <= 6:
        raise ValueError("cycle needs 3 to 6 stages")
    R, bw = (150, 150) if n <= 4 else (170, 130)
    hs = [max(44, _need(s["label"], bw, s.get("note", ""))) for s in st]
    names = [s["label"] for s in st]
    ex, entry = d.get("exit") or {}, d.get("entry") or {}
    ei = names.index(ex["from"]) if ex.get("from") in names else n - 1
    angs = [-math.pi / 2 + 2 * math.pi * i / n for i in range(n)]
    up, down = bool(ex) and math.sin(angs[ei]) < -.5, bool(ex) and math.sin(angs[ei]) > .5
    cx = 380 + ((90 if math.cos(angs[ei]) < -.35 else -90 if math.cos(angs[ei]) > .35 else 0) if ex else 0)  # room for the exit label
    cy = (104 if up else 28) + R + max(hs) / 2
    boxes = [(cx + R * math.cos(a), cy + R * math.sin(a), bw / 2, hs[i] / 2) for i, a in enumerate(angs)]
    out = []
    for i, a in enumerate(angs):
        a0 = _leave(cx, cy, R, a, boxes[i], .01)
        a1 = _leave(cx, cy, R, a + 2 * math.pi / n, boxes[(i + 1) % n], -.01)
        if a1 - a0 < .12:
            continue
        end = a1 - 7 / R
        x0, y0, x1, y1 = cx + R * math.cos(a0), cy + R * math.sin(a0), cx + R * math.cos(end), cy + R * math.sin(end)
        tip = (cx + R * math.cos(a1), cy + R * math.sin(a1))
        out.append(g(i, f'<path class="ln" d="M{x0:.1f} {y0:.1f} A{R} {R} 0 0 1 {x1:.1f} {y1:.1f}"/>'
                     + head(tip[0], tip[1], a1 + math.pi / 2 + .05), cls="lp"))
    out.append(g(n, text(cx, cy, d["center"], 130, "ot bd", max_lines=4)))
    for i, (x, y, hw, hh) in enumerate(boxes):
        out.append(g(i, _cell(x - hw, y - hh, hw * 2, hh * 2, names[i], st[i].get("note", "")), names[i] == d.get("focal")))
    if entry:  # one arrow from outside into the first stage, from the left
        bx_, by_, hw, hh = boxes[0]
        ax = bx_ - hw - 60
        lab = text(ax - 8, by_ - (8 if entry.get("note") else 0), entry.get("label", ""), max(90, min(200, ax - 28)), "ot bd", "end")
        if entry.get("note"):
            lab += text(ax - 8, by_ + 14, entry["note"], max(90, min(200, ax - 28)), "nt", "end", v="top")
        out.append(g(n + 2, arrow(ax, by_, bx_ - hw, by_) + lab, False, "lk"))
    if ex:
        ux, uy = math.cos(angs[ei]), math.sin(angs[ei])
        bx_, by_, hw, hh = boxes[ei]
        r0 = 0
        while abs(r0 * ux) <= hw and abs(r0 * uy) <= hh:
            r0 += 1
        x0, y0, x1, y1 = bx_ + ux * r0, by_ + uy * r0, bx_ + ux * (r0 + 58), by_ + uy * (r0 + 58)
        anchor = "start" if ux > .35 else ("end" if ux < -.35 else "middle")
        px = 740 - x1 if anchor == "start" else (x1 - 20 if anchor == "end" else 220)
        label = text(x1 + ux * 8, y1 + uy * 8, ex.get("label", ""), min(220, px), "ot bd", anchor, 3,
                     "mid" if anchor != "middle" else ("top" if uy > 0 else "bot"))
        out.append(g(n + 1, arrow(x0, y0, x1, y1) + label, True, "lk"))
    return W, cy + R + max(hs) / 2 + (104 if down else 28), "".join(out), {}


def shared_base(d, uid):
    """Columns of parts standing on one slab; each column header carries its state as a distinct fill."""
    cols = d["columns"]
    n = len(cols)
    if not 2 <= n <= 4:
        raise ValueError("shared-base needs 2 to 4 columns")
    gap = 16
    cw = (720 - gap * (n - 1)) / n
    tn = max(_need(c["title"], cw, max_lines=2) for c in cols)
    hh = 12 + tn + 40
    parts = [[norm(p)["label"] for p in c.get("parts", [])] for c in cols]
    heights = [[_need(p, cw - 16) for p in col] for col in parts]
    stack = max(sum(h) + 8 * (len(h) - 1) for h in heights)
    sp_h = _need(d["span"], 720) if d.get("span") else 0
    slab = 10 + hh + 18 + stack + 14 + (sp_h + 12 if sp_h else 0)
    out = [_hatch(uid)]
    for k, c in enumerate(cols):
        x = 20 + k * (cw + gap)
        state = c.get("state") if c.get("state") in STATES else "same"
        body = box(x, 10, cw, hh) + _seg([(x, 10), (x + cw, 10), (x + cw, 22), (x, 22)], state, uid)
        body += text(x + cw / 2, 22 + tn / 2, c["title"], cw - 2 * PAD - 6, "tx bd", max_lines=2)
        body += text(x + cw / 2, 22 + tn + 20, c.get("state", ""), cw - 2 * PAD, "mk", max_lines=1)
        y = slab - 14 - (sp_h + 12 if sp_h else 0)
        for p, ph in reversed(list(zip(parts[k], heights[k]))):
            y -= ph
            body += _cell(x + 8, y, cw - 16, ph, p, tcls="tx")
            y -= 8
        out.append(g(k, body))
    if sp_h:
        out.append(g(n + 1, _cell(20, slab - 12 - sp_h, 720, sp_h, d["span"], cls="bx gh", tcls="tx")))
    sh = _need(d["base"], 700)
    out.append(g(n, _cell(20, slab, 720, sh, d["base"]), True, "bs"))
    h = slab + sh + 6
    if d.get("note"):
        out.append(text(20, h + 12, d["note"], 720, "nt", "start", 2, "top"))
        h += 40
    return W, h + 4, "".join(out), {}


def _numeral_px(s, size):
    """Width of a numeral string in px: digits .62 em, a percent sign 1 em, separators .32 em, anything else .7 em."""
    return sum(size * (.32 if c in ".,: " else .62 if c.isdigit() else 1.0 if c == "%" else .7) for c in s)


def _bn_main(d, oy, lw):
    """The figure block of a big number, every y shifted by `oy`. Returns (svg parts, height from oy)."""
    val, unit = str(d["value"]), str(d.get("unit", ""))
    inline = bool(unit) and len(unit) <= 6  # a short unit sits beside the numeral, a long one is a line under it
    out, x0 = [], 40
    frm = d.get("from")
    flab_px = 120
    if frm:  # from-value (smaller), an arrow, then the numeral
        fw = _numeral_px(str(frm["value"]), 48)
        flab_px = max(120, fw + 40)
        out.append(f'<text class="bigc num" x="40" y="{oy + 106}">{E(frm["value"])}</text>')
        out.append(text(40, oy + 136, frm.get("label", ""), flab_px, "ot", "start", 3, "top"))
        ax = 40 + max(fw, 90) + 24
        out.append(arrow(ax, oy + 90, ax + 50, oy + 90, "ln", 12))
        x0 = ax + 74
    vw = _numeral_px(val, 96)
    out.append(f'<text class="big num" x="{x0:.0f}" y="{oy + 110}">{E(val)}</text>')
    if inline:
        out.append(f'<text class="bigu" x="{x0 + 10 + vw:.0f}" y="{oy + 110}">{E(unit)}</text>')
    main_w = x0 + vw + (20 + len(unit) * 32 * .62 if inline else 0)
    cmp_ = d.get("compare")
    side = bool(cmp_) and main_w <= 470 and lw > 600
    lw = max(200, (440 if side else lw) - (x0 - 40))
    ly = oy + (156 if not frm else max(156, 136 + len(wrap(frm.get("label", ""), flab_px)) * 16 + 14))
    if unit and not inline:
        out.append(text(x0, ly, unit, lw, "bl bd", "start", 3, "top"))
        ly += len(wrap(unit, lw, 18)) * 26
    out.append(text(x0, ly, d["label"], lw, "bl", "start", 3, "top"))
    h = ly + len(wrap(d["label"], lw, 18)) * 26 + 12
    if cmp_ and side:
        out.append(f'<text class="bigc num" x="740" y="{oy + 96}" text-anchor="end">{E(cmp_["value"])}</text>')
        out.append(text(740, oy + 128, cmp_.get("label", ""), 230, "ot", "end", 3, "top"))
        h = max(h, oy + 128 + len(wrap(cmp_.get("label", ""), 230)) * 16 + 12)
    elif cmp_:
        out.append(f'<text class="bigc num" x="40" y="{h + 44}">{E(cmp_["value"])}</text>')
        out.append(text(40, h + 80, cmp_.get("label", ""), min(lw + 200, 680), "ot", "start", 3, "top"))
        h += 84 + len(wrap(cmp_.get("label", ""), min(lw + 200, 680))) * 16
    return "".join(out), h - oy


def _bn_side(d, x, oy, px):
    """Points and the grid of cells, set in a column starting at x. Returns (svg, height)."""
    out, h = [], 0
    for pt in d.get("points", []):
        out.append(text(x, oy + h + 14, pt, px, "ot", "start", v="top"))
        h += len(wrap(pt, px)) * 16 + 8
    if d.get("grid"):
        gr = d["grid"]
        tot, blank = int(gr["total"]), int(gr["blank"])
        per = min(tot, max(1, int((px + 8) // 48)))
        cw = min(64, (px - 8 * (per - 1)) / per)
        cells = "".join(box(x + (k % per) * (cw + 8), oy + h + 12 + (k // per) * 42, cw, 34, "bx gh" if k >= tot - blank else "bx cellf", 4) for k in range(tot))
        out.append(f'<g class="grid">{cells}</g>')
        h += 12 + ((tot + per - 1) // per) * 42 + 8
        if gr.get("blank_label"):
            out.append(text(x, oy + h + 14, gr["blank_label"], px, "ot", "start", v="top"))
            h += len(wrap(gr["blank_label"], px)) * 16 + 10
    return "".join(out), h


def big_number(d, uid):
    """One very large numeral, its unit and label; optional from-value, comparison, points and a grid of cells.

    With `points` or `grid` the figure sits in the left half and the points or cells in the right half, each centred
    on the other's height, so no band of empty space sits above the figure."""
    two = bool(d.get("points") or d.get("grid"))
    out = []
    if two:
        _, lh0 = _bn_main(d, 0, 340)
        _, rh0 = _bn_side(d, 430, 0, 310)
        cl = lh0 - 30  # the numeral's glyph top is about 30 px below the block's top
        H = max(cl, rh0)
        left, _ = _bn_main(d, 2 + (H - cl) / 2, 340)
        right, _ = _bn_side(d, 430, 8 + (H - rh0) / 2, 310)
        out += [left, right]
        h = 8 + H + 40
    else:
        left, lh_ = _bn_main(d, 24, 700)
        out.append(left)
        h = lh_ + 24
    if d.get("source"):
        out.append(text(40, h + 14, "Source: " + str(d["source"]), 700, "nt", "start", 1, "top"))
        h += 30
    return W, h + 4, g(0, "".join(out), True), {}


def two_routes(d, uid):
    """The same start and end reached by a deep grey zigzag (the long way) and by one short bold line."""
    lg, sh = d["long"], d["short"]
    ls = [norm(s)["label"] for s in lg.get("stops", [])]
    ss = [norm(s)["label"] for s in sh.get("stops", [])]
    x0, x1, y = 190, 590, 100
    dx = (x1 - x0) / (len(ss) + 1)
    near = [x0 + dx * (i + 1) for i in range(len(ss))]
    sp = (x1 - x0) / (len(ls) + 1)
    far = [(x0 + sp * (i + 1), 300 if i % 2 == 0 else 220) for i in range(len(ls))]  # the first stop is low, so the way down is clear
    ends = text(x0, y - 24, d["start"], 150, "tx bd", v="bot") + text(x1, y - 24, d["end"], 150, "tx bd", v="bot")
    nodes = "".join(f'<circle class="dot" cx="{x}" cy="{y}" r="10"/>' for x in (x0, x1))
    path = "M" + " L".join(f"{px:.0f} {py:.0f}" for px, py in [(x0, y)] + far + [(x1, y)])
    longg = f'<path class="ln" d="{path}"/>' + "".join(f'<circle class="dot" cx="{px:.0f}" cy="{py}" r="6"/>' for px, py in far)
    if far:  # the route name sits just left of its first stop
        longg += text(far[0][0] - 30, far[0][1] - 44, lg["label"], max(90, far[0][0] - 50), "ot bd", "end", 4)
    for i, s in enumerate(ls):
        low = i % 2 == 0
        px, py = far[i]
        if not low and i in (0, len(ls) - 1):  # an upper end stop sits next to the diagonal, so its label goes to the side
            side = i == len(ls) - 1
            longg += text(px + (14 if side else -14), py, s, 100, "nt", "start" if side else "end", 2)
        else:
            longg += text(px, py + (16 if low else -16), s, min(130, sp * 2 - 8), "nt", max_lines=2, v="top" if low else "bot")
    shortg = f'<path class="ln" d="M{x0} {y} H{x1}"/>' + "".join(f'<circle class="dot" cx="{px:.0f}" cy="{y}" r="7"/>' for px in near)
    shortg += text(380, y - 24, sh["label"], 160, "ot bd", max_lines=2, v="bot")
    for i, s in enumerate(ss):
        shortg += text(near[i], y + 22, s, min(220, dx - 10), "nt", max_lines=3, v="top")
    return W, 370, g(0, ends + nodes) + g(1, longg) + g(2, shortg, True, "lk"), {}


def _venn_states(d, uid):
    """The same two circles drawn once per state, side by side; an empty list leaves that outer part empty."""
    sets, states = [norm(s) for s in d["sets"]], d["states"]
    if len(sets) != 2 or len(states) != 2:
        raise ValueError("venn states need 2 sets and 2 states")
    r, dist = 104, 116  # each panel is 350 wide; two circles span 2r + dist = 324
    out = []
    for k, stt in enumerate(states):
        pc = 195 + k * 370  # the panel's center
        ax, ay, bx_ = pc - dist / 2, 190, pc + dist / 2
        out.append(f'<defs><clipPath id="vc{uid}-{k}"><circle cx="{ax}" cy="{ay}" r="{r}"/></clipPath></defs>')
        out.append(f'<circle class="vn vn1" cx="{ax}" cy="{ay}" r="{r}"/><circle class="vn vn2" cx="{bx_}" cy="{ay}" r="{r}"/>')
        out.append(f'<g clip-path="url(#vc{uid}-{k})"><circle class="ov" cx="{bx_}" cy="{ay}" r="{r}"/></g>')
        body = text(pc, 22, stt["title"], 330, "ot bd", v="top")
        for j, cxx in enumerate((ax - 44, bx_ + 44)):
            its = [str(i) for i in (stt.get("items") or [[], []])[j]]
            blk = sum(len(wrap(i, 96)) * 16 + 4 for i in its)
            yy = ay - blk / 2
            for i in its:
                m = len(wrap(i, 96)) * 16
                body += text(cxx, yy + m / 2, i, 96, "tx")
                yy += m + 4
            body += text(ax if j == 0 else bx_, ay + r + 22, sets[j]["label"], 112, "ot bd", v="top")
        out.append(g(k, body))
        out.append(g(k + 2, text((ax + bx_) / 2, ay, d["overlap"], 84, "ot bd"), True))
    return W, 190 + r + 24 + max(len(wrap(x["label"], 112)) for x in sets) * 16 + 16, "".join(out), {}


def venn(d, uid):
    """Overlapping translucent circles with items in each set and the overlap named in the shared part."""
    if d.get("states"):
        return _venn_states(d, uid)
    sets = [norm(s) for s in d["sets"]]
    n = len(sets)
    if not 2 <= n <= 3:
        raise ValueError("venn needs 2 or 3 sets")
    r = 130 if n == 2 else 118
    xy = [(295, 190), (465, 190)] if n == 2 else [(310, 175), (450, 175), (380, 296)]
    mid = (sum(p[0] for p in xy) / n, sum(p[1] for p in xy) / n)
    clips = "".join(f'<clipPath id="vc{uid}-{k}"><circle cx="{p[0]}" cy="{p[1]}" r="{r}"/></clipPath>' for k, p in enumerate(xy))
    out = [f"<defs>{clips}</defs>"]
    labels = items = ""
    for k, (s, (x, y)) in enumerate(zip(sets, xy)):
        out.append(f'<circle class="vn vn{k + 1}" cx="{x}" cy="{y}" r="{r}"/>')
        size = math.hypot(x - mid[0], y - mid[1]) or 1
        ux, uy = ((x - mid[0]) / size, (y - mid[1]) / size) if n == 3 else (0, -1)
        anchor = "start" if ux > .3 else ("end" if ux < -.3 else "middle")
        labels += text(x + ux * (r + 10), y + uy * (r + 10), s["label"], 170, "ot bd", anchor, 2, "bot" if uy <= 0 else "top")
        ix, iy = (x + (-48 if k == 0 else 48), y) if n == 2 else (x + ux * 58, y + uy * 52)
        its = [norm(i)["label"] for i in s.get("items", [])]
        yy = iy - sum(len(wrap(i, 110, 13, 2)) * 16 + 4 for i in its) / 2
        for it_ in its:
            m = len(wrap(it_, 110, 13, 2)) * 16
            items += text(ix, yy + m / 2, it_, 110, "tx", max_lines=2)
            yy += m + 4
    # The overlap is drawn by clipping the last circle to every other one in turn.
    lens = f'<circle class="ov" cx="{xy[-1][0]}" cy="{xy[-1][1]}" r="{r}"/>'
    for k in range(n - 2, -1, -1):
        lens = f'<g clip-path="url(#vc{uid}-{k})">{lens}</g>'
    out += [lens, g(0, items + labels), g(1, text(mid[0], mid[1] + (0 if n == 2 else 6), d["overlap"], 84, "ot bd", max_lines=3), True)]
    return W, (xy[-1][1] + r + 40) if n == 3 else 190 + r + 24, "".join(out), {}


def converge(d, uid):
    """Several independent pressures aimed at one thing: boxes round a center, one arrow each, nothing between them.

    A force with `focal: true` takes the accent and its arrow is heavier; the center is then neutral.
    `layout: "row"` puts every force in one row above the center."""
    fs = [norm(f) for f in d["forces"]]
    n = len(fs)
    if not 3 <= n <= 7:
        raise ValueError("converge needs 3 to 7 forces")
    one = next((i for i, f in enumerate(fs) if f.get("focal")), None)
    ch = max(60, _need(d["center"], 200))
    cx = 380
    if d.get("layout") == "row":
        bw = min(210, (720 - 16 * (n - 1)) / n)
        hs = [max(44, _need(f["label"], bw, f.get("note", ""))) for f in fs]
        top = 24
        base = top + max(hs)
        cy = base + 96
        out = [g(0, _cell(cx - 100, cy, 200, ch, d["center"]), one is None)]
        for i, f in enumerate(fs):
            bx = 20 + i * (bw + (720 - n * bw) / max(1, n - 1)) if n > 1 else 20
            mid = bx + bw / 2
            tx = cx + (mid - cx) * .45
            on = i == one
            body = _cell(bx, top, bw, hs[i], f["label"], f.get("note", "")) + arrow(mid, top + hs[i], tx, cy - 1, "ln", 14 if on else 8)
            out.append(g(i + 1, body, on, "fc lk"))
        h = cy + ch + 24
    else:
        bw, rx, ry = (170, 290, 175) if n > 5 else (180, 250, 150)
        hs = [max(44, _need(f["label"], bw, f.get("note", ""))) for f in fs]
        angs = [math.radians(a) for a in ([-90, 30, 150] if n == 3 else [-90 + 360 * i / n for i in range(n)])]
        cy = 24 + ry + max(hs) / 2
        boxes = [(cx + rx * math.cos(a), cy + ry * math.sin(a), bw / 2, hs[i] / 2) for i, a in enumerate(angs)]
        mid = (cx, cy, 100, ch / 2)
        out = [g(0, _cell(cx - 100, cy - ch / 2, 200, ch, d["center"]), one is None)]
        for i, (x, y, hw, hh) in enumerate(boxes):
            shaft, _ = edge(boxes[i], mid, "ln heavy" if i == one else "ln")
            out.append(g(i + 1, _cell(x - hw, y - hh, hw * 2, hh * 2, fs[i]["label"], fs[i].get("note", "")) + shaft, i == one, "fc lk"))
        h = cy + ry + max(hs) / 2 + 24
    if d.get("note"):
        out.append(text(20, h, d["note"], 720, "nt", "start", 2, "top"))
        h += 36
    return W, h, "".join(out), {}


def _rect_hit(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def quadrant(d, uid, narrow=False):
    """A 2 by 2 field with an axis at each end; labels move apart when they overlap, and a leader joins a moved label to its dot."""
    fx0, fx1, fy0, fy1 = (12, 308, 12, 12 + max(338, 66 * len(d['points']))) if narrow else (120, 730, 30, 330)
    lab = 100 if narrow else 150
    xa, ya = d["x"], d["y"]
    midx, midy = (fx0 + fx1) / 2, (fy0 + fy1) / 2
    out = [box(fx0, fy0, fx1 - fx0, fy1 - fy0, "bx fld", 4), line(midx, fy0, midx, fy1, "ln dash faint"), line(fx0, midy, fx1, midy, "ln dash faint")]
    h = fy1 + 62
    if narrow:
        legend = [f'Across: {xa["label"]}, from {xa.get("low", "")} to {xa.get("high", "")}', f'Up: {ya["label"]}, from {ya.get("low", "")} to {ya.get("high", "")}']
        yy = fy1 + 14
        for t in legend:
            out.append(text(8, yy, t, 304, "nt", "start", v="top"))
            yy += len(wrap(t, 304, 11)) * 14 * K() + 6
        h = yy + 6
    else:
        out += [text(110, fy0 + 6, ya.get("high", ""), 84, "nt", "end", 3, "top") + text(110, fy1 - 4, ya.get("low", ""), 84, "nt", "end", 3, "bot"),
                f'<g transform="rotate(-90 14 {midy:.0f})">{text(14, midy, ya["label"], 280, "ot bd", max_lines=1)}</g>',
                text(fx0, fy1 + 18, xa.get("low", ""), 180, "nt", "start", 2, "top") + text(fx1, fy1 + 18, xa.get("high", ""), 180, "nt", "end", 2, "top")
                + text(midx, fy1 + 18, xa["label"], 220, "ot bd", max_lines=1, v="top")]
    taken = []
    names = d.get("names") or []  # top left, top right, bottom left, bottom right
    npx = 120 if narrow else 220
    for name, (nx, ny, anchor, v) in zip(names, [(fx0 + 14, fy0 + 14, "start", "top"), (fx1 - 14, fy0 + 14, "end", "top"),
                                                 (fx0 + 14, fy1 - 14, "start", "bot"), (fx1 - 14, fy1 - 14, "end", "bot")]):
        ls = wrap(str(name), npx, 13)
        w = max(len(t) for t in ls) * _f(13) * .62
        nh = len(ls) * 16 * K()
        out.append(text(nx, ny + (11 if v == "top" else 0) - (0 if v == "top" else (len(ls) - 1) * 16 * 0), name, npx, "qn", anchor, 1, v))
        x0 = nx if anchor == "start" else nx - w
        taken.append((x0, ny, x0 + w, ny + nh) if v == "top" else (x0, ny - nh, x0 + w, ny))
    pts = [(fx0 + 14 + (fx1 - fx0 - 28) * float(p["x"]) / 100, fy1 - 14 - (fy1 - fy0 - 28) * float(p["y"]) / 100, p) for p in d["points"]]
    dots = [(x - 9, y - 9, x + 9, y + 9) for x, y, _ in pts]  # every dot keeps its own space free of labels
    for k, (x, y, p) in enumerate(pts):
        lines = wrap(p["label"], lab, 13)
        w, hh = max(len(s) for s in lines) * _f(13) * .58 + 4, len(lines) * 16 * K()
        right = x < fx1 - lab - 30
        for shift in [0] + [sg * 20 * m for m in range(1, 9) for sg in (1, -1)]:
            ly = min(fy1 - hh / 2 - 4, max(fy0 + hh / 2 + 4, y + shift))
            x0 = x + 13 if right else x - 13 - w
            rect = (x0, ly - hh / 2, x0 + w, ly + hh / 2)
            if not any(_rect_hit(rect, o) for o in taken + [r for j, r in enumerate(dots) if j != k]):
                break
        taken.append(rect)
        lead = line(x, y, x0 if right else x0 + w, ly, "ln") if abs(ly - y) > 9 else ""
        out.append(g(k, lead + f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="7"/>'
                     + text(x + 13 if right else x - 13, ly, p["label"], lab, "ot hl", "start" if right else "end"), bool(p.get("focal"))))
    return (NW if narrow else W), h, "".join(out), {}


def nested(d, uid, narrow=False):
    """Concentric rounded rectangles, outer to inner; each label sits in a band above the next ring.

    A top-level `door` cuts one opening in the outer ring with an arrow through it. A ring's own `door: {label}`
    cuts an opening in that ring's left wall with its label beside it: an exception to that wall.
    `focal` names the accented ring."""
    rings = [norm(r) for r in d["rings"]]
    n = len(rings)
    total, x0, inset, width = (304, 8, 14, 320) if narrow else (720, 20, 36, W)
    ws = [total - 2 * inset * k for k in range(n)]
    dl = [(_lines_h(r["door"]["label"], ws[k] - 40, 11, 14) + 14) if r.get("door") else 0 for k, r in enumerate(rings)]
    bands = [_need(r["label"], ws[k] - 16, r.get("note", ""), 2) + dl[k] for k, r in enumerate(rings)]
    hs = [0] * n
    hs[-1] = max(bands[-1] + 16, 60)
    for k in range(n - 2, -1, -1):
        hs[k] = hs[k + 1] + bands[k] + 14
    door = d.get("door")
    dy = max(50, _lines_h(door["label"], 250) + 34) if door else 0
    fi = next((k for k, r in enumerate(rings) if r["label"] == d.get("focal")), None) if d.get("focal") else n - 1
    out, y = [], 8 + dy
    cuts = ""
    for k, r in enumerate(rings):
        x = x0 + inset * k
        lab = ""
        if r.get("door"):  # the door label sits just inside the wall, with the opening beside it
            dh = _lines_h(r["door"]["label"], ws[k] - 40, 11, 14)
            lab = text(x + 16, y + 14 + dh / 2, r["door"]["label"], ws[k] - 40, "nt bd", "start")
            cuts += f'<rect class="cut" x="{x - 3}" y="{y + 12:.1f}" width="6" height="{dh + 4:.1f}"/>'
        top = y + 6 + dl[k]
        if k == n - 1:
            out.append(g(k, _cell(x, y, ws[k], hs[k], r["label"], r.get("note", ""), rx=10) + lab, fi == k))
        else:
            out.append(g(k, box(x, y, ws[k], hs[k], "bx", 16) + lab))
            out.append(g(k, _cell(x + 8, top, ws[k] - 16, bands[k] - dl[k], r["label"], r.get("note", ""), cls="bx" if fi == k else "band2", rx=8), fi == k))
        y += bands[k] + 6
    if cuts:
        out.append(g(n + 2, cuts))
    if door:
        xd = x0 + (34 if narrow else 60)
        body = f'<rect class="cut" x="{xd - 14}" y="{8 + dy - 3}" width="28" height="6"/>' + arrow(xd, 10, xd, 8 + dy + 24, "ln", 10)
        body += text(xd + 16, 8 + (dy - 8) / 2, door["label"], 250, "ot bd", "start")
        out.append(g(n + 1, body, True, "lk"))
    return width, 8 + dy + hs[0] + 8, "".join(out), {}


# ---- phone layouts: the same shapes drawn 320 wide, stacked, so 13px labels stay 13px on a phone ----
NW = 320
IN = 304  # inner width, x from 8 to 312


def _lines_h(value, px, fs=13, lh=16):
    return len(wrap(value, px, fs)) * lh * K()


def pipeline_n(d, uid):
    steps = [norm(s) for s in d["steps"]]
    cells = ([("io", {"label": d["input"]})] if d.get("input") else []) + [("step", s) for s in steps]
    cells += [("io", {"label": d["output"]})] if d.get("output") else []
    open_gates = d.get("gates") == "open"
    focal = None if open_gates else next((s for s in steps if s.get("focal")), None)
    gate = "gate open" if open_gates else "gate"
    out, y = [], 8
    for i, (kind, s) in enumerate(cells):
        h = max(44, _need(s["label"], IN))
        body = _cell(8, y, IN, h, s["label"], cls="bx gh" if kind == "io" else "bx", tcls="tx")
        y += h
        guard = s.get("guard")
        if i < len(cells) - 1 or guard:
            gh = max(34, _lines_h(guard, 240, 11, 14) + 16) if guard else 34
            mid = y + gh / 2
            body += arrow(40, y, 40, y + gh)
            if guard:
                body += f'<rect class="{gate}" x="28" y="{mid - 3:.1f}" width="24" height="6"/>' + text(64, mid, guard, 240, "nt", "start")
            y += gh
        out.append(g(i, body, s is focal))
    return NW, y + 8, "".join(out), {}


def timeline_n(d, uid):
    events, now = [norm(e) for e in d["events"]], d.get("now")
    focal = d.get("focal", now)
    br = d.get("bracket")
    out, y, first, last, bys = [], 22, None, None, {}
    for i, e in enumerate(events):
        when = str(e.get("time", "")) + (" (now)" if now == i + 1 else "")
        n = len(wrap(e["label"], 250, 13))
        if br and int(br["from"]) == i + 1:  # the brace label sits above the first event it covers
            bys["from"] = y
            out.append(g(i + 1, text(44, y + 4, br["label"], 262, "ot bd", "start", v="top"), True, "lk"))
            y += _lines_h(br["label"], 262) + 10
        body = f'<circle class="dot" cx="36" cy="{y + 6}" r="7"/>' + text(52, y + 12, when, 252, "mk", "start", v="top")
        body += text(52, y + 34, e["label"], 252, "ot", "start", v="top")
        first = y + 6 if first is None else first
        last = y + 6
        out.append(g(i + 1, body, bool(e.get("focal")) or focal == i + 1))
        if br and int(br["to"]) == i + 1:
            bys["to"] = y + 34 + (n - 1) * 16 + 4
        y += 34 + (n - 1) * 16 + 24
    extra = ""
    if br and "from" in bys:
        extra = f'<path class="ln" d="M16 {bys["from"] + 2} H8 V{bys.get("to", y) :.1f} H16"/>'
    return NW, y - 6, g(0, line(36, first, 36, last) + extra) + "".join(out), {}


def _rail(x, y0, y1):
    return f'<path class="ln" d="M{x} {y0:.1f} V{y1:.1f}"/>'


def fork_n(d, uid):
    br = [norm(b) for b in d["branches"]]
    n = len(br)
    if not 2 <= n <= 3:
        raise ValueError("fork needs 2 or 3 branches")
    shared = d.get("shared")
    ih = _need(d["input"], 240)
    ql = wrap(d["question"], 110, 13)
    a, b = max(len(t) for t in ql) * _f(13) * .55 / 2 + PAD, len(ql) * 16 * K() / 2 + PAD
    hw = min(152, max(100, a + 2 * b))
    hh = hw / 2
    cx, y = 160, 8
    out = [g(0, _cell(cx - 120, y, 240, ih, d["input"]) + arrow(cx, y + ih, cx, y + ih + 22))]
    dtop = y + ih + 22
    cy = dtop + hh
    out.append(g(1, poly([(cx, dtop), (cx + hw, cy), (cx, cy + hh), (cx - hw, cy)], "bx") + text(cx, cy, d["question"], 110, "tx bd")))
    live = next((k for k, x in enumerate(br) if x.get("live") or (d.get("accent") and d["accent"] == x["label"])), None)
    if n == 2:
        return _fork_split_n(d, br, shared, live, out, cx, cy, hh)
    bw, bx = 240, 44
    y = cy + hh + 14
    rows, mids = [], []
    for k, x in enumerate(br):
        wh = (_pill_size(x["when"], 220)[1] + 6) if x.get("when") else 0
        h = _need(x["label"], bw, x.get("result", ""))
        rows.append((y, wh, h))
        mids.append(y + wh + h / 2)
        y += wh + h + 16
    out.append(g(2, f'<path class="ln" d="M{cx - hw} {cy:.1f} H20 V{mids[-1]:.1f}"/>'))
    end, rail_x = y - 16, 308
    for k, x in enumerate(br):
        ry, wh, h = rows[k]
        on = k == live
        body = arrow(20, mids[k], bx, mids[k], "ln", 14 if on else 8)
        if x.get("when"):  # the edge label is a pill, not a line of text
            body += _pill_left(bx, ry + wh / 2 - 3, x["when"], 220)[0]
        body += _cell(bx, ry + wh, bw, h, x["label"], x.get("result", ""))
        if shared:
            body += f'<path class="ln" d="M{bx + bw} {mids[k]:.1f} H{rail_x}"/>'
        out.append(g(k + 3, body, on, "lk br"))
    if shared:
        sy = end + 30
        sh = _need(shared, IN)
        out.append(g(n + 3, _rail(rail_x, mids[0], sy - 4) + head(rail_x, sy, math.pi / 2) + _cell(8, sy, IN, sh, shared, cls="bx sh", tcls="tx"), d.get("accent") == "shared"))
        end = sy + sh
    return NW, end + 8, "".join(out), {}


def _fork_split_n(d, br, shared, live, out, cx, cy, hh):
    """Two branches side by side under the diamond, each with its edge label in a pill."""
    bw = 148
    ph = max([_pill_size(x["when"], 120)[1] for x in br if x.get("when")] or [0])
    ys = cy + hh + int(ph * 1.5) + 100  # room above the boxes for the tallest edge-label pill
    bh = max(_need(x["label"], bw, x.get("result", "")) for x in br)
    for k, x in enumerate(br):
        bx = 82 if k == 0 else 238
        on = k == live
        hs = 14 if on else 8
        p = [(cx, cy + hh), (cx, cy + hh + 40), (bx, ys - 50), (bx, ys - hs / 2)]
        path = f'<path class="ln" d="M{p[0][0]} {p[0][1]:.1f} C{p[1][0]} {p[1][1]:.1f} {bx} {p[2][1]:.1f} {bx} {p[3][1]:.1f}"/>' + head(bx, ys, math.pi / 2, hs)
        mx, my = _bez(p, .78)
        body = path + _cell(bx - bw / 2, ys, bw, bh, x["label"], x.get("result", "")) + (_pill(mx, my, x["when"], 120) if x.get("when") else "")
        if shared:
            body += arrow(bx, ys + bh, bx, ys + bh + 40, "ln", hs)
        out.append(g(k + 2, body, on, "lk br"))
    end = ys + bh
    if shared:
        sy = end + 44
        sh = _need(shared, IN)
        out.append(g(4, _cell(8, sy, IN, sh, shared, cls="bx sh", tcls="tx"), d.get("accent") == "shared"))
        end = sy + sh
    return NW, end + 8, "".join(out), {}


def converge_n(d, uid):
    fs = [norm(f) for f in d["forces"]]
    n = len(fs)
    if not 3 <= n <= 7:
        raise ValueError("converge needs 3 to 7 forces")
    one = next((i for i, f in enumerate(fs) if f.get("focal")), None)
    bw = min(232, 308 - 12 * (n - 1) - 22)
    ys, y = [], 8
    for f in fs:
        h = max(44, _need(f["label"], bw, f.get("note", "")))
        ys.append((y, h))
        y += h + 14
    ch = max(54, _need(d["center"], IN))
    cy = y + 10
    out = []
    for i, f in enumerate(fs):
        top, h = ys[i]
        lane = 308 - 12 * i  # the top force takes the outer lane, so no arrow crosses another force
        body = _cell(8, top, bw, h, f["label"], f.get("note", "")) + f'<path class="ln" d="M{8 + bw} {top + h / 2:.1f} H{lane} V{cy - 4}"/>' + head(lane, cy, math.pi / 2, 14 if i == one else 8)
        out.append(g(i + 1, body, i == one, "fc lk"))
    out.append(g(0, _cell(8, cy, IN, ch, d["center"]), one is None))
    h = cy + ch + 8
    if d.get("note"):
        out.append(text(8, h + 4, d["note"], IN, "nt", "start", v="top"))
        h += _lines_h(d["note"], IN, 11, 14) + 12
    return NW, h, "".join(out), {}


def _ring_slots(n):
    """(row, column) of each stage, clockwise; column 0 left, 1 right, 'c' centred."""
    return {3: [(0, "c"), (1, 1), (1, 0)], 4: [(0, 0), (0, 1), (1, 1), (1, 0)], 5: [(0, "c"), (1, 1), (2, 1), (2, 0), (1, 0)]}.get(n)


def _clip(rect, toward):
    """The point where the line from a rectangle's centre to `toward` leaves the rectangle."""
    cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    dx, dy = toward[0] - cx, toward[1] - cy
    t = min((rect[2] - rect[0]) / 2 / abs(dx) if dx else 9e9, (rect[3] - rect[1]) / 2 / abs(dy) if dy else 9e9)
    return cx + dx * t, cy + dy * t


def cycle_n(d, uid):
    """Phone cycle: 3 to 5 stages placed round a ring with curved arrows; 6, or an exit in a middle row, falls back to a list."""
    st = [norm(s) for s in d["stages"]]
    names = [s["label"] for s in st]
    n = len(st)
    if not 3 <= n <= 6:
        raise ValueError("cycle needs 3 to 6 stages")
    ex, entry = d.get("exit") or {}, d.get("entry") or {}
    ei = names.index(ex["from"]) if ex.get("from") in names else n - 1
    slots = _ring_slots(n)
    if slots is None:
        return _cycle_list_n(d, uid)
    nrows = max(r for r, _ in slots) + 1
    if (ex and slots[ei][0] not in (0, nrows - 1)) or (ex and entry and ei == 0):
        return _cycle_list_n(d, uid)
    wid = lambda c: 150 if c == "c" else 128  # noqa: E731
    left = lambda c: 85 if c == "c" else (8 if c == 0 else 184)  # noqa: E731
    hs = [max(44, _need(s["label"], wid(slots[i][1]), s.get("note", ""))) for i, s in enumerate(st)]
    rh = [max(hs[i] for i in range(n) if slots[i][0] == r) for r in range(nrows)]
    ch = _lines_h(d["center"], 150) if d.get("center") else 0
    mid_gap = (nrows - 1) // 2
    gaps = [max(ch + 30, 56) if r == mid_gap else 52 for r in range(nrows - 1)]
    lab_w = 130

    def block(label, note):
        return _lines_h(label, lab_w) + (_lines_h(note, lab_w, 11, 14) + 6 if note else 0)

    top_h = max([block(entry.get("label", ""), entry.get("note", "")) if entry else 0, block(ex.get("label", ""), "") if ex and slots[ei][0] == 0 else 0])
    bot_h = block(ex.get("label", ""), "") if ex and slots[ei][0] == nrows - 1 else 0
    y = 8 + (top_h + 36 if top_h else 0)
    tops = []
    for r in range(nrows):
        tops.append(y)
        y += rh[r] + (gaps[r] if r < nrows - 1 else 0)
    rects = []
    for i, (r, c) in enumerate(slots):
        rects.append((left(c), tops[r], left(c) + wid(c), tops[r] + rh[r]))
    ring = (sum((q[0] + q[2]) / 2 for q in rects) / n, sum((q[1] + q[3]) / 2 for q in rects) / n)
    out = []
    for i in range(n):
        a, b = rects[i], rects[(i + 1) % n]
        ca, cb = ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2), ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        p0, p1 = _clip(a, cb), _clip(b, ca)
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        ox, oy = mx - ring[0], my - ring[1]
        size = math.hypot(ox, oy) or 1
        c1 = (mx + ox / size * 26, my + oy / size * 26)
        ang = math.atan2(p1[1] - c1[1], p1[0] - c1[0])
        tip = (p1[0], p1[1])
        end = (tip[0] - 5 * math.cos(ang), tip[1] - 5 * math.sin(ang))
        out.append(g(i, f'<path class="ln" d="M{p0[0]:.1f} {p0[1]:.1f} Q{c1[0]:.1f} {c1[1]:.1f} {end[0]:.1f} {end[1]:.1f}"/>' + head(tip[0], tip[1], ang), cls="lp"))
    if d.get("center"):
        cy = tops[mid_gap] + rh[mid_gap] + gaps[mid_gap] / 2
        out.append(g(n, text(160, cy, d["center"], 150, "ot bd")))
    for i, (r, c) in enumerate(slots):
        q = rects[i]
        out.append(g(i, _cell(q[0], q[1], q[2] - q[0], q[3] - q[1], names[i], st[i].get("note", "")), names[i] == d.get("focal")))
    if entry:  # one labelled arrow down into the first stage
        q = rects[0]
        cx_ = min(max((q[0] + q[2]) / 2, 8 + lab_w / 2), 312 - lab_w / 2)
        lh_ = _lines_h(entry.get("label", ""), lab_w)
        body = text(cx_, 8 + lh_ / 2, entry.get("label", ""), lab_w, "ot bd")
        if entry.get("note"):
            nh_ = _lines_h(entry["note"], lab_w, 11, 14)
            body += text(cx_, 8 + lh_ + 8 + nh_ / 2, entry["note"], lab_w, "nt")
        out.append(g(n + 2, body + arrow((q[0] + q[2]) / 2, 8 + top_h + 8, (q[0] + q[2]) / 2, q[1]), False, "lk"))
    if ex:
        q = rects[ei]
        qx = (q[0] + q[2]) / 2
        cx_ = min(max(qx, 8 + lab_w / 2), 312 - lab_w / 2)
        if slots[ei][0] == 0:
            body = arrow(qx, q[1], qx, q[1] - 30) + text(cx_, q[1] - 36, ex.get("label", ""), lab_w, "ot bd", v="bot")
        else:
            body = arrow(qx, q[3], qx, q[3] + 30) + text(cx_, q[3] + 36 + 12, ex.get("label", ""), lab_w, "ot bd", v="top")
        out.append(g(n + 1, body, True, "lk"))
    h = tops[-1] + rh[-1] + (bot_h + 52 if bot_h else 8)
    return NW, h, "".join(out), {}


def _cycle_list_n(d, uid):
    st = [norm(s) for s in d["stages"]]
    names = [s["label"] for s in st]
    n = len(st)
    if not 3 <= n <= 6:
        raise ValueError("cycle needs 3 to 6 stages")
    ex, entry = d.get("exit") or {}, d.get("entry") or {}
    ei = names.index(ex["from"]) if ex.get("from") in names else n - 1
    x0, bw = 28, 262
    out, y = [], 8
    if d.get("center"):
        ch = _lines_h(d["center"], IN)
        out.append(g(n + 3, text(160, y + ch / 2, d["center"], IN, "ot bd")))
        y += ch + 16
    if entry:
        lh_ = _lines_h(entry.get("label", ""), IN)
        eh = lh_ + (_lines_h(entry["note"], IN, 11, 14) + 12 if entry.get("note") else 0)
        body = text(160, y + lh_ / 2, entry.get("label", ""), IN, "ot bd")
        if entry.get("note"):
            body += text(160, y + lh_ + 14 * K(), entry["note"], IN, "nt", v="top")
        body += arrow(160, y + eh + 2, 160, y + eh + 26)
        out.append(g(n + 2, body, False, "lk"))
        y += eh + 30
    hs = [max(44, _need(s["label"], bw, s.get("note", ""))) for s in st]
    tops = []
    for i in range(n):
        tops.append(y)
        y += hs[i] + 30
    y -= 30
    mids = [tops[i] + hs[i] / 2 for i in range(n)]
    for i in range(n):
        body = _cell(x0, tops[i], bw, hs[i], names[i], st[i].get("note", ""))
        if i < n - 1:
            body += arrow(x0 + bw / 2, tops[i] + hs[i], x0 + bw / 2, tops[i + 1])
        out.append(g(i, body, names[i] == d.get("focal")))
    out.append(g(n, f'<path class="ln" d="M{x0 + bw} {mids[-1]:.1f} H306 V{mids[0]:.1f} H{x0 + bw + 8}"/>' + head(x0 + bw, mids[0], math.pi), cls="lp"))
    end = y
    if ex:
        ye = y + 34
        eh = _need(ex.get("label", ""), IN)
        out.append(g(n + 1, f'<path class="ln" d="M{x0} {mids[ei]:.1f} H14 V{ye - 4}"/>' + head(14, ye, math.pi / 2)
                     + _cell(8, ye, IN, eh, ex.get("label", ""), cls="bx", tcls="tx bd"), True, "lk"))
        end = ye + eh
    return NW, end + 8, "".join(out), {}


def _chain(cx, y, labels, accent_cls, spacing, px, lab_x):
    """A vertical chain of stop circles from y down; labels sit to the right. Returns (svg, y after the last stop)."""
    out = ""
    for s in labels:
        out += f'<circle class="dot" cx="{cx}" cy="{y + spacing / 2:.1f}" r="6"/>' + text(lab_x, y + spacing / 2, s, px, "nt", "start")
        y += spacing
    return out, y


def two_routes_n(d, uid):
    lg, sh = d["long"], d["short"]
    ls = [norm(s)["label"] for s in lg.get("stops", [])]
    ss = [norm(s)["label"] for s in sh.get("stops", [])]
    out, y = [], 16
    sp = 44
    for kind, route, stops in (("short", sh, ss), ("long", lg, ls)):
        focal = kind == "short"
        body = text(8, y + 8, route["label"], IN, "ot bd", "start", v="top")
        y += _lines_h(route["label"], IN) + 6
        body += _cell(60, y, 200, 44, d["start"], cls="bx gh", tcls="tx")
        y0 = y + 44
        body += f'<path class="ln" d="M160 {y0} V{y0 + 8 + len(stops) * sp + 8}"/>'
        yy = y0 + 8
        for s in stops:
            body += f'<circle class="dot" cx="160" cy="{yy + sp / 2:.1f}" r="{7 if focal else 6}"/>'
            body += text(176, yy + sp / 2, s, 130, "nt", "start")
            yy += sp
        yy += 8
        body += arrow(160, yy - 8, 160, yy + 14)
        body += _cell(60, yy + 14, 200, 44, d["end"], cls="bx gh", tcls="tx")
        out.append(g(0 if focal else 1, body, focal, "lk"))
        y = yy + 14 + 44 + 24
    return NW, y - 12, "".join(out), {}


def shared_base_n(d, uid):
    cols = d["columns"]
    n = len(cols)
    if not 2 <= n <= 4:
        raise ValueError("shared-base needs 2 to 4 columns")
    w, x = 282, 30
    out, y = [_hatch(uid)], 8
    for k, c in enumerate(cols):
        tn = _need(c["title"], w)
        hh = 12 + tn + 40
        state = c.get("state") if c.get("state") in STATES else "same"
        body = box(x, y, w, hh) + _seg([(x, y), (x + w, y), (x + w, y + 12), (x, y + 12)], state, uid)
        body += text(x + w / 2, y + 12 + tn / 2, c["title"], w - 2 * PAD - 6, "tx bd") + text(x + w / 2, y + 12 + tn + 20, c.get("state", ""), w - 20, "mk", max_lines=1)
        yy = y + hh + 8
        for p in [norm(p)["label"] for p in c.get("parts", [])]:
            ph = _need(p, w - 16)
            body += _cell(x + 8, yy, w - 16, ph, p, tcls="tx")
            yy += ph + 8
        out.append(g(k, body))
        y = yy + 8
    if d.get("span"):  # one band across every column, above the base
        sp = _need(d["span"], IN)
        out.append(g(n + 1, _cell(8, y, IN, sp, d["span"], cls="bx gh", tcls="tx")))
        y += sp + 12
    sh = _need(d["base"], IN)
    out.append(g(n, f'<rect class="bx bar" x="8" y="8" width="12" height="{y - 8:.1f}"/>' + _cell(8, y, IN, sh, d["base"]), True, "bs"))
    h = y + sh + 8
    if d.get("note"):
        out.append(text(8, h + 4, d["note"], IN, "nt", "start", v="top"))
        h += _lines_h(d["note"], IN, 11, 14) + 12
    return NW, h, "".join(out), {}


def before_after_n(d, uid):
    """Phone layout: each box carries its side ("Before" grey, "After" tinted), every pair has the same arrow."""
    sides = [d["before"], d["after"]]
    rows = max(len(s["points"]) for s in sides)
    same = {int(r) for r in d.get("same", [])}
    marked = same if d.get("accent") == "same" else ({int(d["changed"])} if d.get("changed") else set())
    out, y = [], 8
    title = f'{sides[0]["title"]} to {sides[1]["title"]}'
    head_h = _lines_h(title, IN)
    out.append(g(0, text(160, y + head_h / 2, title, IN, "ot bd")))
    y += head_h + 14
    tag_h = 34 + 4 * K()
    for r in range(rows):
        body = ""
        for col, side in enumerate(sides):
            if r < len(side["points"]):
                label = side["points"][r]
                h = max(40, _need(label, IN)) + tag_h
                cell = (box(8, y, IN, h, "bx bf" if col == 0 else "bx af")
                        + text(20, y + 26, "Before" if col == 0 else "After", 120, "nt bd in", "start", v="top")
                        + _cell(8, y + tag_h, IN, h - tag_h, label, cls="band2", tcls="tx"))
                body += f'<g class="focal">{cell}</g>' if col == 1 and r + 1 in marked else cell
                y += h
                if col == 0:
                    body += arrow(160, y, 160, y + 26)
                    if r + 1 in same:
                        body += text(176, y + 13, "stays", 90, "nt", "start")
                    y += 26
        out.append(g(r + 1, body))
        y += 16
    return NW, y - 8, "".join(out), {}


def _cards(titles, lines, focal=None, note=""):
    """One card per title; each card lists (name, value, shade) lines, a blank value leaves the name muted."""
    out, y = [], 8
    for i, title in enumerate(titles):
        th = _lines_h(title, IN - 20)
        rows = []
        for name, value, shade in lines[i]:
            h = max(_lines_h(name, 140), _lines_h(value, 124) if value else 0) + 8
            rows.append((name, value, shade, h))
        h = 14 + th + 6 + sum(r[3] for r in rows) + 6
        body = box(8, y, IN, h) + text(20, y + 14 + th / 2, title, IN - 24, "tx bd", "start")
        yy = y + 14 + th + 6
        for name, value, shade, rh in rows:
            if shade:
                body += f'<rect class="shade" x="12" y="{yy:.1f}" width="{IN - 8}" height="{rh}" rx="3"/>'
            body += text(20, yy + rh / 2, name, 140, "tx" if value else "ot mu", "start")
            if value:
                body += text(298, yy + rh / 2, value, 124, "tx bd", "end")
            yy += rh
        out.append(g(i, body, focal == i))
        y += h + 12
    if note:
        out.append(text(8, y + 4, note, IN, "nt", "start", v="top"))
        y += _lines_h(note, IN, 11, 14) + 12
    return NW, y, "".join(out), {}


def _cell_text(value):
    return "yes" if value is True else ("" if value in (None, "", False) else str(value))


def matrix_n(d, uid):
    """Phone matrix: a real grid of marks. Many columns turn the grid on its side; heads are set upright and vertical."""
    cells = d["cells"]
    if any(isinstance(v, str) and len(v) > 3 for row in cells for v in row):
        return _matrix_cards_n(d, uid)  # text cells do not fit a narrow grid cell
    gaps = _matrix_gaps(d)
    rows, cols = [str(r) for r in d["rows"]], [str(c) for c in d["columns"]]
    flip = len(cols) > 5 and len(rows) <= 5
    across, down = (rows, cols) if flip else (cols, rows)

    def at(i, j):
        r, c = (j, i) if flip else (i, j)
        v = cells[r][c] if c < len(cells[r]) else ""
        return v not in (None, "", False), (r + 1, c + 1) in gaps

    lw = 112
    cw = (IN - lw) / len(across)
    head_h = min(150, max(len(h) for h in across) * _f(11) * .6 + 14)
    out, y = [], 8
    heads = ""
    for j, h in enumerate(across):
        cx = 8 + lw + j * cw + cw / 2
        heads += f'<g transform="rotate(-90 {cx + 5:.1f} {y + head_h:.1f})"><text class="nt" x="{cx + 5:.1f}" y="{y + head_h:.1f}" text-anchor="start">{E(h)}</text></g>'
    out.append(g(0, heads))
    y0 = y + head_h + 6
    ys = []
    for i, name in enumerate(down):
        rh = max(36, _lines_h(name, lw - 12) + 14)
        ys.append((y0 + sum(r for _, r in ys), rh))
    ys = [(sum(r for _, r in ys[:k]) + y0, ys[k][1]) for k in range(len(ys))]
    grid = line(8, y0, 312, y0, "ln faint")
    for i, name in enumerate(down):
        ry, rh = ys[i]
        body = text(14, ry + rh / 2, name, lw - 12, "tx", "start") + line(8, ry + rh, 312, ry + rh, "ln faint")
        for j in range(len(across)):
            mark, gap = at(i, j)
            x = 8 + lw + j * cw
            if gap:
                body += f'<rect class="shade" x="{x + 2:.1f}" y="{ry + 3:.1f}" width="{cw - 4:.1f}" height="{rh - 6:.1f}" rx="3"/>'
            if mark:
                body += f'<circle class="dot" cx="{x + cw / 2:.1f}" cy="{ry + rh / 2:.1f}" r="7"/>'
        out.append(g(i + 1, body))
    bottom = ys[-1][0] + ys[-1][1]
    seps = "".join(line(8 + lw + j * cw, y0, 8 + lw + j * cw, bottom, "ln faint") for j in range(len(across) + 1))
    out.append(g(len(down) + 1, grid + seps))
    h = bottom + 10
    if d.get("note"):
        out.append(text(8, h + 4, d["note"], IN, "nt", "start", v="top"))
        h += _lines_h(d["note"], IN, 11, 14) + 12
    return NW, h, "".join(out), {}


def _matrix_cards_n(d, uid):
    gaps = _matrix_gaps(d)
    lines = [[(c, _cell_text(d["cells"][r][j] if j < len(d["cells"][r]) else ""), (r + 1, j + 1) in gaps)
              for j, c in enumerate(d["columns"])] for r in range(len(d["rows"]))]
    return _cards([str(r) for r in d["rows"]], lines, None, d.get("note", ""))


def comparison_n(d, uid):
    cols, rows = d["columns"], [norm(r) for r in d["rows"]]
    rec = d.get("recommended")
    lines = [[(r["label"], _cell_text(r["cells"][j]) if j < len(r["cells"]) else "", False) for r in rows] for j in range(len(cols))]
    note = (f"Recommended: {rec}" + (f" - {d['reason']}" if d.get("reason") else "")) if rec else ""
    return _cards([str(c) for c in cols], lines, cols.index(rec) if rec in cols else None, note)


def decision_tree_n(d, uid):
    out, y = [], [8]

    def place(node, depth, via):
        x, w = 8 + 18 * depth, IN - 18 * depth
        kids = node.get("answers", [])
        its = node.get("outcome") if isinstance(node.get("outcome"), list) else None
        label = node.get("question") or (node.get("outcome") if not its else "") or ""
        top = y[0]
        off = (_pill_size(via, w - 30)[1] + 10) if via else 0  # the answer that leads here is a pill at the top of the box
        if its:
            chips = [max(30, _need(i, w - 20)) for i in its]
            h = off + sum(chips) + 6 * len(its) + 10
        else:
            chips = []
            h = max(40, _need(label, w)) + off
        y[0] += h + 16
        mids = [place(a, depth + 1, a.get("label", "")) for a in kids]
        body = box(x, top, w, h, "bx lf" if its else ("bx" if kids else "bx lf"), 14 if its else (6 if kids else 20))
        if via:
            body += _pill_left(x + 10, top + off / 2 + 2, via, w - 30)[0]
        if its:
            yy = top + off + 4
            for it, ch in zip(its, chips):
                body += _cell(x + 10, yy, w - 20, ch, it, tcls="tx")
                yy += ch + 6
        else:
            body += _cell(x, top + off, w, h - off, label, cls="band2", tcls="tx bd" if kids else "tx")
        if kids:
            body += f'<path class="ln" d="M{x + 9} {top + h:.1f} V{mids[-1][1]:.1f}"/>'
            for (cx_, cy_) in mids:
                body += arrow(x + 9, cy_, cx_, cy_)
        out.append(g(depth, body, bool(node.get("recommended")) and not kids))
        return x, top + h / 2

    place(d, 0, "")
    return NW, y[0] - 8, "".join(out), {}


def system_map_n(d, uid):
    parts = [norm(p, "name") for p in d["parts"]]
    zones = [str(z) for z in d.get("zones", [])]
    order = [(z, [p for p in parts if p.get("zone") == z]) for z in zones] if zones else [("", parts)]
    out, y, k = [], 18, 0
    for z, group in order:
        if z:
            out.append(g(k, text(8, y + 8, z, IN, "mk", "start", v="top")))
            y += _lines_h(z, IN, 15, 17) + 8
        for p in group:
            links = [(l.get("label", ""), l["to"]) for l in d.get("links", []) if l["from"] == p["name"]]
            nh = _lines_h(p["name"], IN - 20)
            rows = []
            for lab, to in links:  # one row per connector: its label in a pill, then where it goes
                ph = _pill_size(lab, 120)[1] if lab else 16 * K()
                rows.append((lab, to, max(ph, 16 * K()) + 6))
            h = max(44, 14 + nh + 6 + sum(r[2] for r in rows) + 12)
            body = box(8, y, IN, h) + text(20, y + 14 + nh / 2, p["name"], IN - 20, "tx bd", "start")
            yy = y + 14 + nh + 6
            for lab, to, rh in rows:
                px = 20
                if lab:
                    svg_, w_, _ = _pill_left(20, yy + rh / 2 - 3, lab, 120)
                    body += svg_
                    px = 20 + w_ + 8
                body += text(px, yy + rh / 2 - 3, "to " + to, 312 - px - 8, "tx", "start")
                yy += rh
            out.append(g(k, body, p["name"] == d.get("focal")))
            y += h + 10
            k += 1
        y += 6 if z else 0
    return NW, y - 2, "".join(out), {}


def _venn2_n(sets, items_per, overlap, uid, y0, tag):
    """Two circles one above the other, so the overlap is a wide lens that can hold its text."""
    def block(s, its, px):
        return _lines_h(s["label"], px) + 6 + sum(_lines_h(i, px) + 2 for i in its)

    hc = max([block(s, its, 190) for s, its in zip(sets, items_per)] + [0])
    ov = _lines_h(overlap, 190)
    sep = hc + 36
    r = max(130, (sep + max(70, ov + 30)) / 2)
    ya, yb = y0 + r + 4, y0 + r + 4 + sep
    out = [f'<defs><clipPath id="vc{uid}-{tag}"><circle cx="160" cy="{ya}" r="{r}"/></clipPath></defs>',
           f'<circle class="vn vn1" cx="160" cy="{ya}" r="{r}"/><circle class="vn vn2" cx="160" cy="{yb}" r="{r}"/>',
           f'<g clip-path="url(#vc{uid}-{tag})"><circle class="ov" cx="160" cy="{yb}" r="{r}"/></g>']
    body = ""
    for k, (s, its) in enumerate(zip(sets, items_per)):
        hb = block(s, its, 190)
        cap_mid = (ya - r + 0.5 * sep + 14) if k == 0 else (yb + r - 0.5 * sep - 14)
        yy = cap_mid - hb / 2
        body += text(160, yy + _lines_h(s["label"], 190) / 2, s["label"], 190, "tx bd")
        yy += _lines_h(s["label"], 190) + 6
        for i in its:
            body += text(160, yy + _lines_h(i, 190) / 2, i, 190, "tx")
            yy += _lines_h(i, 190) + 2
    out.append(g(0, body))
    out.append(g(1, text(160, (ya + yb) / 2, overlap, 190, "ot bd"), True))
    return "".join(out), yb + r + 8


def venn_n(d, uid):
    sets = [norm(s) for s in d["sets"]]
    n = len(sets)
    if not 2 <= n <= 3:
        raise ValueError("venn needs 2 or 3 sets")
    if d.get("states"):
        if n != 2 or len(d["states"]) != 2:
            raise ValueError("venn states need 2 sets and 2 states")
        out, y = [], 16
        for k, stt in enumerate(d["states"]):
            out.append(g(k, text(160, y + 8, stt["title"], IN, "ot bd", v="top")))
            body, y = _venn2_n(sets, [[str(i) for i in lst] for lst in (stt.get("items") or [[], []])], d["overlap"], uid, y + 26, k)
            out.append(body)
            y += 14
        return NW, y - 6, "".join(out), {}

    def block(s, px):
        items = [norm(i)["label"] for i in s.get("items", [])]
        return _lines_h(s["label"], px) + 6 + sum(_lines_h(i, px) + 2 for i in items), items

    if n == 3:
        out, y = [], 8
        for k, s in enumerate(sets):
            hb, items = block(s, IN - 50)
            h = hb + 2 * PAD
            body = box(32, y, 280, h) + text(44, y + PAD + _lines_h(s["label"], 250) / 2, s["label"], 250, "tx bd", "start")
            yy = y + PAD + _lines_h(s["label"], 250) + 6
            for i in items:
                body += text(44, yy + _lines_h(i, 250) / 2, i, 250, "tx", "start")
                yy += _lines_h(i, 250) + 2
            out.append(g(k, body))
            y += h + 10
        oh = _need(d["overlap"], 280)
        out.append(g(3, f'<rect class="bx bar" x="8" y="8" width="12" height="{y - 8 + oh / 2:.1f}"/>' + _cell(32, y, 280, oh, d["overlap"]), True))
        return NW, y + oh + 8, "".join(out), {}
    body, h = _venn2_n(sets, [[norm(i)["label"] for i in s.get("items", [])] for s in sets], d["overlap"], uid, 4, 0)
    return NW, h, body, {}


def chart_n(d, uid):
    series = [norm(s) for s in d["series"]]
    unit = str(d.get("unit", ""))
    lim = _limit(d)
    top = max([float(s["value"]) for s in series] + ([lim[0]] if lim else [])) or 1
    out, y = [], 18
    if unit:
        out.append(text(8, y + 8, unit, IN, "mk", "start", v="top"))
        y += _lines_h(unit, IN, 15, 17) + 8
    if lim:  # the label first, then a dashed line down through the bars at the threshold
        out.append(text(8, y + 4, "--- " + lim[1], IN, "nt", "start", v="top"))
        y += _lines_h("--- " + lim[1], IN, 11, 14) + 10
        lim_y0 = y
    for i, s in enumerate(series):
        lh = _lines_h(s["label"], 96)
        h = max(lh, 22) + 8
        bw = max(2, float(s["value"]) / top * 150)
        body = text(8, y + h / 2, s["label"], 96, "ot", "start") + box(112, y + 2, bw, h - 4, rx=2)
        body += text(112 + bw + 6, y + h / 2, f'{float(s["value"]):g}', 60, "ot bd", "start", max_lines=1)
        out.append(g(i, body, s["label"] == d.get("callout")))
        y += h + 4
    if lim:
        lx = 112 + lim[0] / top * 150
        out.append(line(lx, lim_y0 - 4, lx, y, "ln dash heavy"))
    if d.get("source"):
        out.append(text(8, y + 8, "Source: " + str(d["source"]), IN, "nt", "start", v="top"))
        y += _lines_h("Source: " + str(d["source"]), IN, 11, 14) + 12
    return NW, y, "".join(out), {}


def _bigc(x, y, value):
    """The smaller numeral of a phone drawing, shrunk when it would be wider than the picture."""
    size = min(48, int(276 / max(.1, _numeral_px(str(value), 1))))
    style = f' style="font-size:{size}px"' if size < 48 else ""
    return f'<text class="bigc num" x="{x}" y="{y}"{style}>{E(value)}</text>'


def big_number_n(d, uid):
    val, unit = str(d["value"]), str(d.get("unit", ""))
    size = min(96, int(276 / max(.1, _numeral_px(val, 1))))
    y = 8
    out = []
    frm = d.get("from")
    if frm:
        out.append(_bigc(16, y + 50, frm["value"]))
        y += 74
        out.append(text(16, y + 20, frm.get("label", ""), IN - 16, "ot", "start", v="top"))
        y += _lines_h(frm.get("label", ""), IN - 16) + 20
        out.append(arrow(40, y + 4, 40, y + 34, "ln", 12))
        y += 42
    base = y + size + 8  # the glyph's top reaches about one em above this baseline
    out.append(f'<text class="big num" x="16" y="{base:.0f}" style="font-size:{size}px">{E(val)}</text>')
    y = base + size * .3 + 20
    if unit:
        out.append(text(16, y + 8, unit, IN, "tx bd", "start", v="top"))
        y += 26
    out.append(text(16, y + 12, d["label"], IN - 16, "bl", "start", v="top"))
    y += _lines_h(d["label"], IN - 16, 18, 26) + 18
    cmp_ = d.get("compare")
    if cmp_:
        out.append(_bigc(16, y + 50, cmp_["value"]))
        y += 78
        out.append(text(16, y + 8, cmp_.get("label", ""), IN - 16, "ot", "start", v="top"))
        y += _lines_h(cmp_.get("label", ""), IN - 16) + 14
    for pt in d.get("points", []):
        out.append(text(16, y + 8, pt, IN - 16, "ot", "start", v="top"))
        y += _lines_h(pt, IN - 16) + 6
    if d.get("grid"):
        gr = d["grid"]
        tot, blank = int(gr["total"]), int(gr["blank"])
        per = min(tot, 6)
        cw = (IN - 16 - 6 * (per - 1)) / per
        cells = ""
        for k in range(tot):
            cells += box(16 + (k % per) * (cw + 6), y + 10 + (k // per) * 40, cw, 32, "bx gh" if k >= tot - blank else "bx cellf", 4)
        out.append(f'<g class="grid">{cells}</g>')
        y += 10 + ((tot + per - 1) // per) * 40 + 8
        if gr.get("blank_label"):
            out.append(text(16, y + 8, gr["blank_label"], IN - 16, "ot", "start", v="top"))
            y += _lines_h(gr["blank_label"], IN - 16) + 10
    if d.get("source"):
        out.append(text(16, y + 8, "Source: " + str(d["source"]), IN - 16, "nt", "start", v="top"))
        y += _lines_h("Source: " + str(d["source"]), IN - 16, 11, 14) + 12
    return NW, y, g(0, "".join(out), True), {}


def layered_n(d, uid):
    layers = [norm(l, "name") for l in d["layers"]]
    rel = d.get("releases") or []
    weights = [float(l["weight"]) for l in layers if l.get("weight")]
    out, y = [_hatch(uid)], 8
    if rel:
        hdr = "  |  ".join(str(r) for r in rel)
        out.append(text(8, y + 10, hdr, IN, "mk", "start", v="top"))
        y += _lines_h(hdr, IN, 15, 17) + 10
    for i, layer in enumerate(layers):
        states = layer.get("states") or []
        parts = [norm(x)["label"] for x in layer.get("parts", [])] if not (rel and states) else []
        openb = bool(layer.get("open"))
        name, note = _layer_side(layer, bool(parts))
        if openb:
            note = "; ".join(str(x) for x in (layer.get("text"), layer.get("note")) if x)
        h = 14 + _lines_h(name, IN - 20) + (_lines_h(note, IN - 20, 11, 14) + 4 if note else 0)
        pw = (IN - 24) / 2
        rows = [parts[j:j + 2] for j in range(0, len(parts), 2)]
        ph = [max(_need(p, pw) for p in r) for r in rows]
        h += sum(ph) + 8 * len(rows)
        if rel and states:
            h += 24
        elif not parts and layer.get("text") and not openb:
            h += _lines_h(layer["text"], IN - 20) + 4
        h += 14
        if layer.get("weight"):
            h = max(h, float(layer["weight"]) / max(weights) * 120)
        body = box(8, y, IN, h, "bx gh" if openb else "bx", rx=4) + text(20, y + 14 + _lines_h(name, IN - 20) / 2, name, IN - 20, "ot bd", "start")
        yy = y + 14 + _lines_h(name, IN - 20)
        if note:
            body += text(20, yy + 4 + _lines_h(note, IN - 20, 11, 14) / 2, note, IN - 20, "nt", "start")
            yy += _lines_h(note, IN - 20, 11, 14) + 4
        if rel and states:
            sw = (IN - 24) / len(rel)
            for j, state in enumerate(states[:len(rel)]):
                x = 20 + j * sw
                body += _seg([(x + 1, yy + 6), (x + sw - 1, yy + 6), (x + sw - 1, yy + 20), (x + 1, yy + 20)], state, uid)
        elif parts:
            yy += 8
            for r, rh in zip(rows, ph):
                for j, label in enumerate(r):
                    body += _cell(20 + j * (pw + 8), yy, pw, rh, label, tcls="tx")
                yy += rh + 8
        elif layer.get("text") and not openb:
            body += text(20, yy + 4 + _lines_h(layer["text"], IN - 20) / 2, layer["text"], IN - 20, "tx", "start")
        out.append(g(i, body, bool(layer.get("focal"))))
        y += h + 8
    if rel:
        out.append(_legend_n(y + 4, uid))
        y += 56
    return NW, y, "".join(out), {}


def _legend_n(y, uid):
    out = ""
    for k, state in enumerate(("old", "mixed", "new", "same")):
        x, yy = 8 + (k % 2) * 150, y + (k // 2) * 22
        out += _seg([(x, yy), (x + 22, yy), (x + 22, yy + 12), (x, yy + 12)], state, uid, " lg") + text(x + 28, yy + 10, state, 110, "nt", "start", v="top")
    return out


NARROW = {
    "nested": lambda d, uid: nested(d, uid, True), "quadrant": lambda d, uid: quadrant(d, uid, True),
    "pipeline": pipeline_n, "timeline": timeline_n, "fork": fork_n, "converge": converge_n, "cycle": cycle_n, "two-routes": two_routes_n,
    "shared-base": shared_base_n, "before-after": before_after_n, "matrix": matrix_n, "comparison-table": comparison_n,
    "decision-tree": decision_tree_n, "system-map": system_map_n, "venn": venn_n, "chart": chart_n, "big-number": big_number_n,
    "layered-architecture": layered_n,
}


# Every key a data block may use, at any depth, per type. A key not listed here is refused, never silently dropped.
FIELDS = {
    "annotated-screenshot": {"focal", "height", "image", "marks", "text", "width", "x", "y"},
    "before-after": {"accent", "after", "before", "changed", "points", "same", "title"},
    "big-number": {"blank", "blank_label", "compare", "from", "grid", "label", "points", "source", "total", "unit", "value"},
    "chart": {"callout", "label", "limit", "series", "source", "unit", "value"},
    "comparison-table": {"cells", "columns", "label", "reason", "recommended", "rows"},
    "converge": {"center", "forces", "label", "note", "focal", "layout"},
    "cycle": {"center", "entry", "exit", "focal", "from", "label", "note", "stages"},
    "debugging-trail": {"cause", "checks", "fix", "result", "symptom", "test", "verdict"},
    "decision-tree": {"answers", "label", "outcome", "question", "recommended"},
    "fork": {"accent", "branches", "input", "label", "live", "question", "result", "shared", "when"},
    "journey": {"does", "feeling", "label", "person", "stages", "touchpoint"},
    "layered-architecture": {"focal", "layers", "name", "note", "open", "parts", "releases", "states", "text", "weight"},
    "learning-path": {"after", "label", "needs", "time", "topics"},
    "loop": {"end", "gate", "stages", "start"},
    "matrix": {"cells", "columns", "gaps", "rows"},
    "nested": {"door", "focal", "label", "note", "rings"},
    "pipeline": {"focal", "gates", "guard", "input", "label", "output", "steps"},
    "quadrant": {"focal", "high", "label", "low", "names", "points", "x", "y"},
    "router-map": {"branches", "input", "label", "live", "note", "rule", "shared", "switch", "when"},
    "shared-base": {"base", "columns", "note", "parts", "span", "state", "title"},
    "staircase": {"adds", "current", "goal", "label", "steps", "undo"},
    "story-spine": {"beats", "label", "text"},
    "swimlane": {"from", "gate", "label", "lane", "lanes", "loops", "steps", "to"},
    "system-map": {"focal", "from", "label", "links", "name", "note", "parts", "to", "zone", "zones"},
    "timeline": {"bracket", "events", "focal", "from", "label", "now", "time", "to"},
    "two-routes": {"end", "label", "long", "short", "start", "stops"},
    "venn": {"items", "label", "overlap", "sets", "states", "title"},
}
COMMON = {"type", "title", "caption"}


def unknown_fields(type_name, data):
    """Keys in a data block (at any depth) that `type_name` does not draw."""
    found = set()

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                found.add(k)
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(data)
    return sorted(found - FIELDS.get(type_name, set()) - COMMON)


DRAW = {
    "timeline": timeline, "swimlane": swimlane, "before-after": before_after, "matrix": matrix,
    "layered-architecture": layered, "journey": journey, "comparison-table": comparison_table,
    "chart": chart, "staircase": staircase, "router-map": router_map, "decision-tree": decision_tree,
    "debugging-trail": debugging_trail, "learning-path": learning_path, "story-spine": story_spine,
    "system-map": system_map, "loop": loop, "annotated-screenshot": annotated_screenshot, "pipeline": pipeline,
    "fork": fork, "cycle": cycle, "shared-base": shared_base, "big-number": big_number,
    "two-routes": two_routes, "venn": venn, "quadrant": quadrant, "nested": nested, "converge": converge,
}
# Look 4, the bold redraw: type -> (name shown in the caption, function).
BOLD = {
    "layered-architecture": ("isometric stack", iso_stack),
    "router-map": ("Sankey fork with a switch", sankey),
    "staircase": ("isometric staircase climber", iso_stairs),
    "swimlane": ("played as a run", swim_run),
}


def _svg(fn, data, uid, desc, type_name, cls, suffix=""):
    NARROW_ON[0] = "vv-narrow" in cls
    try:
        w, h, body, extra = fn(data, uid)
    except (KeyError, TypeError, IndexError, ValueError, ZeroDivisionError) as err:
        raise ValueError(f"v2 data block for {type_name}: missing or wrong field ({type(err).__name__}: {err}). "
                         "See styles/v2/DATA-SHAPES.md.") from err
    finally:
        NARROW_ON[0] = False
    title = type_name.replace("-", " ").title()
    return (f'<svg viewBox="0 0 {w:.0f} {h:.0f}" role="img" aria-labelledby="t{uid}{suffix} d{uid}{suffix}" class="{cls}"{extra.get("svg", "")}>'
            f'<title id="t{uid}{suffix}">{E(title)}</title><desc id="d{uid}{suffix}">{E(desc)}</desc>{body}</svg>'), extra


def draw(type_name, data, uid, desc="", bold=False, narrow=False, pair=False):
    """Return (svg markup, extra). Raises ValueError when the data block does not fit the type.

    narrow draws the 320 wide phone layout; pair returns the wide drawing then the phone drawing (a type with
    no phone layout stays wide only). A bold drawing pairs with the flat phone drawing of its type."""
    bad = unknown_fields(type_name, data)
    if bad:
        raise ValueError(f"v2 data block for {type_name}: unsupported field(s) {bad}. See styles/v2/DATA-SHAPES.md.")
    if narrow and type_name in NARROW:
        return _svg(NARROW[type_name], data, uid, desc, type_name, "vv-svg vv-narrow")
    fn = BOLD[type_name][1] if bold and type_name in BOLD else DRAW[type_name]
    if pair and type_name in NARROW:
        wide, extra = _svg(fn, data, uid, desc, type_name, "vv-svg vv-wide")
        small, _ = _svg(NARROW[type_name], data, uid + 500000, desc, type_name, "vv-svg vv-narrow", "n")
        return wide + small, extra
    return _svg(fn, data, uid, desc, type_name, "vv-svg")


if __name__ == "__main__":
    import xml.dom.minidom
    from pathlib import Path
    examples = json.loads((Path(__file__).parent / "examples.json").read_text(encoding="ascii"))
    assert set(examples) == set(DRAW), set(DRAW) ^ set(examples)
    for number, (name, block) in enumerate(examples.items()):
        for is_bold in (False, True):
            xml.dom.minidom.parseString(draw(name, block, number, "check", is_bold)[0])
    try:
        draw("swimlane", {"lanes": ["A"]}, 0)
        raise AssertionError("a swimlane with no steps must be refused")
    except ValueError:
        pass
    print("shapes ok")
