"""`md-to-html.py --style v2` page builder.

Tries 1 and 2: every idea (paragraph) becomes an option sheet. It shows 2 or 3 candidate diagram
types from `typepicker.pick`, each drawn in 3 styles, so a reader can pin the ones they like
(revision mode is switched on by the caller).
Tries 3 and 4: `--pins <file>` holds a JSON list of pinned option ids, or {"pins": [...]}.
An option id is `i<idea number>-<type>-<style number>`, for example `i2-timeline-3`. The page then
shows only the pinned figures. An idea with no pin shows its first candidate in style 1.

Data blocks: a fenced `vv` block right after a paragraph gives that idea's diagram its structure
(lanes, steps, columns ...) as JSON or YAML with a `type` field. `shapes.py` draws it; the fields
are in DATA-SHAPES.md. A type with no data block falls back to cutting the sentence into boxes.
Style 4 is the bold look. It exists only for the types in `shapes.BOLD`, and only with a data block.

Round 2: a fenced `think` block after an idea turns that idea into a learning article (key, predict,
figure, myth, probes, checks, ask form) instead of an option sheet. The markup is in
docs/visual-variety/round2/PAGE-CONTRACT.md. `--look <name>` adds class `look-<name>` and inlines
looks/<name>.css.
"""
import html
import json
import re
import sys
import textwrap
from pathlib import Path

V2 = Path(__file__).resolve().parent
sys.path.insert(0, str(V2.parent.parent))
sys.path.insert(0, str(V2))
import typepicker  # noqa: E402
import shapes  # noqa: E402
from themes.arc.components import plan_blocks as _plan_blocks  # noqa: E402
from themes.arc.components import code_block as _code_block  # noqa: E402

SKILL = V2.parent.parent
MODES = ("learn", "present", "draft", "runbook")
KIT_MODES = ("present", "draft", "runbook")  # modes that carry the html-plan interactive kit

STYLES = (1, 2, 3)
DATA_FENCES = ("vv", "json", "yaml", "yml")
MAX_ITEMS = 6
UID = [0]
PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style id="vv-shared">
{tokens}
</style>
<style id="vv-v2">
{common}
</style>
</head>
<body>
<main>
<h1>{title}</h1>
{sections}
</main>{script}
</body>
</html>
"""


class Idea(str):
    """One idea paragraph. `data` maps a diagram type to the author's data block for it."""

    def __new__(cls, text):
        self = super().__new__(cls, text)
        self.data = {}
        self.think = None
        self.blocks = []  # (kind, payload) in page order: "code" text, "ask" html, "step" dict
        self.lines = [text] if text else []
        return self


def parse_block(info, body):
    """Return the data block dict of a fenced block, or None when the fence is ordinary code."""
    if info not in DATA_FENCES:
        return None
    try:
        data = json.loads(body)
    except ValueError:
        try:
            import yaml
            data = yaml.safe_load(body)
        except Exception as err:  # PyYAML missing, or the text is not YAML either
            if info != "vv":
                return None
            raise SystemExit(f"v2 data block is not valid JSON or YAML ({err}). JSON always works; YAML needs PyYAML.")
    if isinstance(data, dict) and data.get("type") in shapes.DRAW:
        return data
    if info == "vv":
        raise SystemExit(f"v2 data block needs a `type` field, one of: {', '.join(sorted(shapes.DRAW))}")
    return None


def parse_think(body):
    """Return the dict of a `think` block; it must carry key and shape (predict is optional, the Pop quiz uses it)."""
    try:
        data = json.loads(body)
    except ValueError as err:
        raise SystemExit(f"v2 think block is not valid JSON ({err}).")
    missing = [k for k in ("key", "shape") if not isinstance(data, dict) or not data.get(k)]
    if missing:
        raise SystemExit(f"v2 think block needs {', '.join(missing)} (see styles/v2/AUTHORING.md).")
    return data


def parse_step(body):
    """Return the dict of a runbook `step` block (YAML or JSON); done and fails are required."""
    try:
        import yaml
        data = yaml.safe_load(body)
    except Exception as err:
        raise SystemExit(f"v2 step block is not valid YAML ({err}).")
    missing = [k for k in ("done", "fails") if not isinstance(data, dict) or not data.get(k)]
    if missing:
        raise SystemExit(f"v2 step block needs {', '.join(missing)} (done: how you know it worked; fails: what to do if not).")
    return data


LIST_MARK = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
INLINE = re.compile(r"(`+)(.+?)\1|\*\*(?!\s)(.+?)(?<!\s)\*\*|(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])|(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])")


def inline_html(escaped):
    """Inline markdown on already-escaped text outside tags: `code`, **bold**, *italic* and _italic_."""
    def one(m):
        if m.group(1):
            return f"<code>{m.group(2)}</code>"
        if m.group(3):
            return f"<strong>{inline_html(m.group(3))}</strong>"
        return f"<em>{inline_html(m.group(4) or m.group(5))}</em>"
    return "".join(part if part.startswith("<") else INLINE.sub(one, part) for part in re.split(r"(<[^>]*>)", escaped))


def inline(text):
    """Escape text, then render its inline markdown."""
    return inline_html(html.escape(str(text)))


def prose(idea, cls="vv-idea"):
    """A paragraph as HTML: plain lines become one <p>, "- " / "1. " lines become a list (inline markdown in both)."""
    out, items, text, ordered = [], [], [], False
    for line in getattr(idea, "lines", None) or ([str(idea)] if idea else []):
        m = LIST_MARK.match(line)
        if m:
            if text and not items:
                out.append(f'<p class="{cls}">{inline(" ".join(text))}</p>')
                text = []
            ordered = ordered or not items and m.group(0)[0].isdigit()
            items.append([line[m.end():]])
        elif items:
            items[-1].append(line)  # a wrapped line continues the item above
        else:
            text.append(line)
    if text:
        out.append(f'<p class="{cls}">{inline(" ".join(text))}</p>')
    if items:
        tag = "ol" if ordered else "ul"
        out.append(f'<{tag} class="vv-list">' + "".join(f"<li>{inline(' '.join(i))}</li>" for i in items) + f"</{tag}>")
    return "".join(out)


def parse_ideas(md_body):
    """Return (title, sections). A section is (heading, [idea paragraphs]); heading '' is the intro."""
    title, sections, cur, para, fence, info, raw, buf = "", [("", [])], None, [], False, "", "", []

    def flush():
        if para:
            idea = Idea(" ".join(para))
            idea.lines = list(para)  # the source lines, so prose can keep its list items
            sections[-1][1].append(idea)
            para.clear()

    for line in md_body.splitlines():
        if line.strip().startswith("```"):
            flush()
            if not fence:
                raw, buf = line.strip()[3:].strip(), []  # the info string keeps its case for path=...
                info = raw.split()[0].lower() if raw else ""
            elif info == "think":
                ideas = sections[-1][1]
                if ideas:  # a think block with no paragraph above it has nothing to attach to
                    ideas[-1].think = parse_think("\n".join(buf))
            else:
                text = "\n".join(buf)
                data = parse_block(info, text)
                ideas = sections[-1][1]
                if data:
                    if not ideas:  # a data block with no paragraph above it is its own idea
                        ideas.append(Idea(str(data.get("title", data["type"]))))
                    ideas[-1].data[data["type"]] = data
                else:
                    # ask, step and plain code follow the paragraph above; with none, an empty holder carries them.
                    if not ideas:
                        ideas.append(Idea(""))
                    if info == "ask":
                        block = ("ask", _plan_blocks.ask(text))
                    elif info == "step":
                        block = ("step", parse_step(text))
                    elif info in _plan_blocks.RENDERERS:  # code-pins, terminal, note, flow ...: the html-plan runtime draws them
                        rest = raw.split(maxsplit=1)[1] if len(raw.split()) > 1 else ""
                        block = ("plan", (info, _plan_blocks.RENDERERS[info](text + "\n", rest)))
                    else:
                        block = ("code", (text, _code_block._parse_info_string(raw)[1]))
                    ideas[-1].blocks.append(block)
            fence = not fence
            continue
        if fence:
            buf.append(line)
            continue
        if line.startswith("# ") and not title:
            flush()
            title = line[2:].strip()
        elif line.startswith("## "):
            flush()
            sections.append((line[3:].strip(), []))
        elif not line.strip():
            flush()
        elif not line.startswith("#"):
            para.append(line.strip())
    flush()
    return title, [s for s in sections if s[1]]


def labels_of(idea):
    """Split an idea into 3 to 6 short parts for the diagram boxes."""
    parts = [p.strip(" ,.;") for p in re.split(r"[.;]|,|\bthen\b|\buntil\b|\band\b|\bwhich\b", idea) if p.strip(" ,.;")]
    parts = [p for p in parts if len(p) > 1]
    if len(parts) < 3:
        words = idea.split()
        size = max(1, -(-len(words) // 3))
        parts = [" ".join(words[i:i + size]) for i in range(0, len(words), size)]
    return parts[:MAX_ITEMS]


def _lines(label, width):
    wrapped = textwrap.wrap(label, width) or [label]
    if len(wrapped) > 3:
        wrapped = wrapped[:3]
        wrapped[2] = wrapped[2][: width - 3].rstrip() + "..."
    return wrapped


def _tspans(lines, cx):
    return "".join(f'<tspan x="{cx:.0f}" dy="{0 if k == 0 else 18}">{html.escape(t)}</tspan>' for k, t in enumerate(lines))


def _items(template, labels):
    n = len(labels)
    out = []
    left = -(-n // 2)
    for i, label in enumerate(labels):
        wide = template in ("before-after", "comparison-table")
        lines = _lines(label, 36 if wide else 12)
        extra = len(lines) - 1
        d = {"i": i, "n": n, "num": i + 1, "focal": " focal" if i == n - 1 else ""}
        if template in ("pipeline", "generic"):
            step = 720 / n
            d.update(x=20 + i * step + 6, w=step - 12)
            d["cx"] = d["x"] + d["w"] / 2
            d["ty"] = 75 + 4 - extra * 9
        elif template == "timeline":
            step = 700 / n
            d["cx"] = 30 + step * (i + .5)
            d["stalk"] = 115 - 50 if i % 2 == 0 else 115 + 50
            d["ylab"] = d["stalk"] - 10 - extra * 18 if i % 2 == 0 else d["stalk"] + 18
        elif template == "staircase":
            step = 720 / n
            d.update(x=20 + i * step + 4, w=step - 8, bh=60 + i * (170 / n))
            d["by"] = 240 - d["bh"]
            d["cx"] = d["x"] + d["w"] / 2
            d["by2"] = d["by"] + 22
        elif template == "before-after":
            col, row = (0, i) if i < left else (1, i - left)
            rows = left
            h = min(70, 220 / rows - 8)
            d.update(x=20 if col == 0 else 420, y=15 + row * (h + 8), h=h)
            d["cx"] = d["x"] + 160
            d["ty"] = d["y"] + h / 2 + 4 - extra * 9
        elif template == "comparison-table":
            h = min(44, 250 / n - 6)
            d.update(y=40 + i * (h + 6), h=h)
            d["ty"] = d["y"] + h / 2 + 4 - extra * 9
            d["cx"] = 36
        elif template == "debugging-trail":
            step = 700 / n
            d["cx"] = 30 + step * (i + .5)
            d["mk"] = 60
            d["verdict"] = "confirmed" if i == n - 1 else "ruled out"
        elif template == "learning-path":
            t = i / max(1, n - 1)
            d["cx"] = 50 + 660 * t
            d["cy"] = 280 - 210 * t
            d["ylab"] = d["cy"] - 18 - extra * 18 if i % 2 == 0 else d["cy"] + 28
        elif template == "story-spine":
            step = 720 / n
            dip = [50, 100, 70, 20, 0, 0][i]
            d.update(x=20 + i * step + 4, w=step - 8, y=20 + dip)
            d["cx"] = d["x"] + d["w"] / 2
            d["ty"] = d["y"] + 45 + 4 - extra * 9
        d["lines"] = _tspans(lines, d["cx"])
        out.append(d)
    return out


def _fmt(text, d):
    return re.sub(r"\{(\w+)\}", lambda m: str(d.get(m.group(1), m.group(0))), text)


def styles_for(type_name, idea):
    """Styles 1 to 3, plus the bold style 4 when the idea has a data block for a type that has one."""
    bold = type_name in shapes.BOLD and type_name in getattr(idea, "data", {})
    return STYLES + ((4,) if bold else ())


def draw(type_name, idea, style=1, pair=False):
    """Return (template used, svg markup, extra) for one type and idea. `extra` is from shapes.draw."""
    data = getattr(idea, "data", {}).get(type_name)
    # A short description for screen readers; the idea paragraph is already on the page, so it is not repeated.
    desc = str((data or {}).get("caption") or (data or {}).get("title") or type_name.replace("-", " ") + " diagram")[:160]
    if data is not None:
        UID[0] += 1
        try:
            svg, extra = shapes.draw(type_name, data, UID[0], desc, bold=style == 4, pair=pair)
        except ValueError as err:
            raise SystemExit(str(err))
        return type_name, svg, extra
    template = type_name if (V2 / "templates" / f"{type_name}.svg").is_file() else "generic"
    src = (V2 / "templates" / f"{template}.svg").read_text(encoding="ascii")
    src = re.sub(r"^<!--H=\d+-->\n", "", src)
    head, rest = src.split("<!--ITEM-->\n")
    item, tail = rest.split("\n<!--/ITEM-->\n")
    UID[0] += 1
    labels = labels_of(idea)
    base = {"uid": UID[0], "title": html.escape(type_name.replace("-", " ").title()),
            "desc": html.escape(desc)}
    svg = _fmt(head, base) + "".join(_fmt(item, d) for d in _items(template, labels)) + tail
    return template, svg, {}


def _figure(idea_no, type_name, style, svg, extra, caption=None, alt=False):
    fid = f"i{idea_no}-{type_name}-{style}"
    kind = extra.get("kind", "")
    bold = f' data-bold="{kind}"{extra.get("fig", "")}' if kind else ""
    name = f" ({shapes.BOLD[type_name][0]})" if kind else ""
    if caption is None:  # option sheets show the debug caption; learning pages pass the author's caption or ""
        caption = f"{type_name} - style {style}{name} - id {fid}"
    cap = f"<figcaption>{html.escape(caption)}</figcaption>" if caption else ""
    narrow = " vv-has-narrow" if "vv-narrow" in svg else ""
    return f'<figure class="vv-fig{" vv-alt" if alt else ""}{narrow} vv-s{style}" id="{fid}" data-style="{style}"{bold}>{svg}{extra.get("controls", "")}{cap}</figure>'


def load_pins(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    pins = data.get("pins", []) if isinstance(data, dict) else data
    return [str(p) for p in pins]


def idea_block(idea_no, idea, used, pins=None):
    """Option sheet (pins None) or pinned figures for one idea; appends the picked type to `used`."""
    # A type the author wrote a data block for comes first; the picker's candidates follow.
    authored = list(getattr(idea, "data", {}))
    candidates = authored + [c for c in typepicker.pick(idea, used) if c not in authored]
    used.append(candidates[0])
    if pins is None:
        blocks = []
        for name in candidates:
            figs = ""
            for s in styles_for(name, idea):
                template, svg, extra = draw(name, idea, s)
                figs += _figure(idea_no, name, s, svg, extra)
            blocks.append(f'<div class="vv-cand" data-type="{name}" data-template="{template}">'
                          f'<p class="vv-type">{html.escape(name)}</p><div class="vv-options">{figs}</div></div>')
        return (f'<div class="vv-block" data-shape="sheet-{len(candidates)}">{"".join(blocks)}</div>')
    else:
        chosen = [p for p in pins if p.startswith(f"i{idea_no}-")] or [f"i{idea_no}-{candidates[0]}-1"]
        figs = []
        for pin in chosen:
            m = re.fullmatch(r"i\d+-([a-z-]+)-([1234])", pin)
            if not m:
                continue
            style = int(m.group(2))
            if style not in styles_for(m.group(1), idea):
                style = 3  # a bold pin with no data block for it falls back to the strongest flat style
            template, svg, extra = draw(m.group(1), idea, style)
            figs.append(f'<div data-type="{m.group(1)}" data-template="{template}">{_figure(idea_no, m.group(1), style, svg, extra)}</div>')
        return (f'<div class="vv-block" data-shape="pinned-{len(figs)}">{"".join(figs)}</div>')


LEARN_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title}</title>{kit_head}
<style id="vv-shared">
{tokens}
</style>
<style id="vv-v2">
{common}
</style>
<style id="vv-learn">
{learn}
</style>{look_css}{kit_tail}
</head>
<body class="{body_class}"{body_attrs}>{main_open}
<header class="vv-hero">{kicker}<h1>{title}</h1>{reader}{dek}</header>
{nav}
{sections}{footer}{main_close}{script}
</body>
</html>
"""


def _pair(item, key):
    """A think item {q, <key>} (or {q, a}) as (question, answer); both must be present."""
    if not isinstance(item, dict) or not item.get("q") or not (item.get(key) or item.get("a")):
        raise SystemExit(f"v2 think block: every question needs q and {key}.")
    return item["q"], item.get(key) or item["a"]


def _bold_fits(name, data):
    """The bold stack draws releases and states only, so a layered block with text or parts stays flat (style 3)."""
    return name != "layered-architecture" or bool(data.get("releases"))


def learn_figure(idea_no, idea, used, pins):
    """The one figure of a learning article: the pinned one, else style 4 when the type has it, else style 3."""
    authored = list(idea.data)
    name = (authored + [c for c in typepicker.pick(idea, used) if c not in authored])[0]
    used.append(name)
    style = 4 if 4 in styles_for(name, idea) and _bold_fits(name, idea.data[name]) else 3
    for pin in pins or []:
        m = re.fullmatch(rf"i{idea_no}-([a-z-]+)-([1234])", pin)
        if m:
            name, style = m.group(1), int(m.group(2))
            if style not in styles_for(name, idea):
                style = 3
    template, svg, extra = draw(name, idea, style, pair=True)
    html_out = _figure(idea_no, name, style, svg, extra, str(idea.data.get(name, {}).get("caption", "")))
    for other in authored:  # a later vv block is a second drawing of the same idea, shown smaller below the main one
        if other != name:
            alt_style = 4 if 4 in styles_for(other, idea) and _bold_fits(other, idea.data[other]) else 3
            _, svg2, extra2 = draw(other, idea, alt_style, pair=True)
            html_out += _figure(idea_no, other, alt_style, svg2, extra2, "Another way to draw it", alt=True)
    return name, html_out


def _step_box(step, done_id, title):
    """A runbook step's end: a light Done checkbox row, Worked if, If it fails, Roll back.

    The checkbox is an html-plan doc-ask, so Respond reports it; class vv-done (learn.css) strips the decision-box
    chrome, and data-toc="off" keeps it out of the Contents rail."""
    out = (f'<div class="vv-stepbox"><doc-ask class="vv-done" id="{done_id}" data-toc="off"><p>{html.escape(title)}: done?</p>'
           f'<label><input type="checkbox" name="{done_id}" value="done"> Done</label></doc-ask>')
    if step:
        out += (f'<p class="vv-worked"><strong>Worked if:</strong> {inline(step["done"])}</p>'
                f'<div class="vv-fails"><p class="vv-note-h">If it fails</p><p>{inline(step["fails"])}</p></div>')
        if step.get("rollback"):
            out += f'<div class="vv-rollback"><p class="vv-note-h">Roll back</p><p>{inline(step["rollback"])}</p></div>'
    return out + "</div>"


def _ask(payload):
    """An html-plan ask box with inline markdown in its text; the Contents rail lists headings only."""
    return inline_html(payload).replace("<doc-ask ", '<doc-ask data-toc="off" ', 1)


def _blocks(idea, step_id="", step_title="", kinds=("code", "plan", "ask", "step")):
    """The code, html-plan, ask and step blocks that follow an idea, in page order, limited to `kinds`."""
    out = []
    for kind, payload in idea.blocks:
        if kind not in kinds:
            continue
        if kind == "code":
            text, path = payload  # a path=... in the info string is the file label above the code, as on arc pages
            label = f'<p class="eyebrow code-eyebrow">{html.escape(path)}</p>' if path else ""
            out.append(f'{label}<pre class="vv-code"><code>{html.escape(text)}</code></pre>')
        elif kind == "plan":
            out.append(payload[1])
        elif kind == "ask":
            out.append(_ask(payload))
        else:
            out.append(_step_box(payload, step_id or "step-done", step_title or "This step"))
    return "".join(out)


def learn_article(idea_no, idea, used, pins, step_id="", step_title="", number=True):
    """One idea as an open article: headline (key), figure, paragraph and code, the notes, then asks and step boxes.

    predict and check are not shown here; only the Pop quiz uses them. Class names follow round2/PAGE-CONTRACT.md."""
    t = idea.think or {}
    name, fig = learn_figure(idea_no, idea, used, pins)
    # number: True shows idea_no; an int shows that count instead (a kit page skips its unnumbered overview).
    parts = [f'<p class="vv-num">{idea_no if number is True else number}</p>'] if number else []
    if t:
        parts.append(f'<h3 class="vv-key">{inline(t["key"])}</h3>')
    parts += [fig, prose(idea), _blocks(idea, kinds=("code", "plan"))]
    if t.get("myth"):
        parts.append(f'<aside class="vv-myth"><p class="vv-note-h">Common mistake</p><p class="vv-wrong">{inline(t["myth"]["wrong"])}</p>'
                     f'<p class="vv-right">{inline(t["myth"]["right"])}</p></aside>')
    # Open notes: a question heading and its answer, nothing to open or close (by mouse or keyboard).
    probes = [(k, *_pair(t[k], "a")) for k in ("breaks", "whynot") if t.get(k)]
    if probes:
        parts.append('<div class="vv-probe">' + "".join(
            f'<div class="vv-{k} vv-note"><h4 class="vv-note-q">{inline(q)}</h4><p>{inline(a)}</p></div>' for k, q, a in probes) + "</div>")
    parts.append(_blocks(idea, step_id, step_title, ("ask", "step")))
    # data-toc="off": html-plan's Contents rail lists the section headings, not each key sentence.
    return f'<article class="vv-learn" id="idea-{idea_no}" data-type="{name}" data-toc="off">{"".join(parts)}</article>'


def quiz_section(ideas):
    """The one Pop quiz, after the last idea: each idea's predict, then its checks. The only place an answer is hidden."""
    items = []
    for idea in ideas:
        t = idea.think or {}
        pairs = ([_pair(t["predict"], "reveal")] if t.get("predict") else []) + [_pair(c, "a") for c in t.get("check") or []]
        items += [f'<li><p class="vv-quiz-q">{inline(q)}</p><details><summary>Show answer</summary><p>{inline(a)}</p></details></li>'
                  for q, a in pairs]
    if not items:  # quiz: true on a page with no predict or check gives no section at all
        return ""
    return f'<section class="vv-quiz" id="pop-quiz"><h2>Pop quiz</h2><ol>{"".join(items)}</ol></section>'


def _look_name(look):
    if look and not re.fullmatch(r"[a-z0-9][a-z0-9-]*", look):
        raise SystemExit(f"--look name must be lowercase letters, digits and hyphens, not {look!r}.")
    return look


def _look_css(look):
    """The look's stylesheet as a style element, or '' when the look has no file (yet)."""
    path = V2 / "looks" / f"{look}.css"
    if not look or not path.is_file():
        return ""
    return f'\n<style id="vv-look">\n{path.read_text(encoding="ascii")}</style>'


def _hero(sections):
    """The first intro paragraph with no think, data or other block is the page dek; return it and the other sections."""
    first = sections[0][1][0] if sections and sections[0][0] == "" else None
    if first and not first.think and not first.data and not first.blocks:
        rest = sections[0][1][1:]
        return first, ([("", rest)] if rest else []) + sections[1:]
    return "", sections


def _plain(idea):
    return bool(idea) and not idea.think and not idea.data and not idea.blocks


def _footer(sections):
    """A closing "Not covered:" paragraph, and the plain paragraphs after it, leave the last section for a page footer."""
    if not sections:
        return [], sections
    heading, ideas = sections[-1]
    for i, idea in enumerate(ideas):
        if _plain(idea) and str(idea).lower().startswith("not covered") and all(_plain(x) for x in ideas[i:]):
            rest = sections[:-1] + ([(heading, ideas[:i])] if ideas[:i] or heading else [])
            return ideas[i:], rest
    return [], sections


# Respond on a v2 page differs from arc pages, whose output must stay byte-identical, so the v2 copy of
# interactive.js is patched here: (arc text, v2 text). A missing arc text stops the build, so a change to
# interactive.js cannot silently drop a patch.
RESPOND_PATCHES = [
    # The response names each pick by its label: no internal option code, no "(changed)".
    (r"""(labels[x.name + '=' + x.value] || x.value) + ' `' + x.value + '`'; }).join(', ') : '(no selection)') + (changed ? '  (changed)' : '  (default kept)'));""",
     r"""labels[x.name + '=' + x.value] || x.value; }).join(', ') : '(no selection)') + (changed ? '' : '  (default kept)'));"""),
    # The badge also counts each decision the reader changed.
    (r"""    Object.keys(p).forEach(function (k) { n += p[k].length; });
""",
     r"""    Object.keys(p).forEach(function (k) { n += p[k].length; });
    document.querySelectorAll('doc-ask').forEach(function (a) {
      if ([].some.call(a.querySelectorAll('input'), function (x) { return x.checked !== x.defaultChecked; })) n++;
    });
"""),
    # Each option's text comes from the label without its input and note, so inline code in a label is kept.
    (r"""    var t = ''; x.closest('label').childNodes.forEach(function (n) { if (n.nodeType === 3) t += n.textContent; });""",
     r"""    var c = x.closest('label').cloneNode(true), t; c.querySelectorAll('input, small').forEach(function (n) { n.remove(); }); t = c.textContent;"""),
    # Respond copies at once; when the browser refuses the clipboard, the sheet stays with its Copy button.
    (r"""    sheet.append(el('div', 'sc-head', 'Paste this back to Claude'), out, copy, close);
    document.body.append(sheet);""",
     r"""    var head = el('div', 'sc-head', 'Paste this back to Claude');
    sheet.append(head, out, copy, close);
    document.body.append(sheet);
    if (navigator.clipboard) navigator.clipboard.writeText(out.value).then(function () {
      head.textContent = 'Copied - paste it back to Claude'; copy.textContent = 'Copy again';
    }, function () {});"""),
]


def _v2_interactive_js():
    js = (SKILL / "themes" / "arc" / "interactive.js").read_text(encoding="utf-8")
    for old, new in RESPOND_PATCHES:
        if js.count(old) != 1:
            raise SystemExit(f"v2: themes/arc/interactive.js changed; a Respond patch in render.py no longer applies: {old[:60]!r}")
        js = js.replace(old, new)
    return js


def _kit():
    """The html-plan interactive kit: the same files make_interactive() in md-to-html.py inlines on arc pages.

    No interactive-head.js and no arc skin, so the v2 look keeps its colors and follows the device's light or dark
    setting; learn.css hides the Day/Night button. The "Arc refined" part of interactive.css is arc page styling.
    interactive.js gets the RESPOND_PATCHES above."""
    arc, vendor = SKILL / "themes" / "arc", SKILL / "vendor" / "html-plan"
    css = (arc / "interactive.css").read_text(encoding="utf-8").split("/* Arc refined")[0]
    head = f'\n<style data-vendor="html-plan">{(vendor / "htmlplan.css").read_text(encoding="utf-8")}</style>'
    tail = f'\n<style id="vv-kit">{css}</style>'
    scripts = (f'\n<script>{_v2_interactive_js()}</script>'
               f'\n<script data-vendor="html-plan">{(vendor / "htmlplan.js").read_text(encoding="utf-8")}</script>')
    return head, tail, scripts


def render_learning_page(title, sections, pins, kicker, look, mode="learn", quiz=False, reader=""):
    """A reader page in one of MODES. Every figure and answer shows; only the optional Pop quiz hides answers.

    A paragraph with no vv or think block is prose; option sheets belong to pages with no think block and no mode."""
    kit = mode in KIT_MODES
    if kit and not look and mode != "runbook":
        look = "plain"  # a page for a boss or a client is quiet unless the author picks a look
    plan = sorted({p[0] for _, ideas in sections for i in ideas for k, p in i.blocks if k == "plan"})
    if not kit and any(k == "ask" for _, ideas in sections for i in ideas for k, _ in i.blocks):
        plan = sorted(set(plan) | {"ask"})
    if plan and not kit:
        raise SystemExit(f"v2: the html-plan block(s) {', '.join(plan)} need --mode present, draft or runbook; "
                         "a learn page carries no html-plan runtime to draw them.")
    # A kit page's text under the title is an unnumbered overview, not a dek.
    dek, sections = _hero(sections) if not kit else ("", sections)
    foot, sections = _footer(sections)
    used, idea_no, step_no, shown, out, toc, thought = [], 0, 0, 0, [], [], []
    for heading, ideas in sections:
        step = mode == "runbook" and bool(heading)
        if step:
            step_no += 1
        sid, stitle = (f"step-{step_no}-done", f"Step {step_no}") if step else ("", "")
        part, has_box = [], False
        steps_here = sum(k == "step" for i in ideas for k, _ in i.blocks)
        if steps_here > 1:  # one Done box per section: a second step block would share its id and name
            raise SystemExit(f"v2: section {heading or '(intro)'!r} has {steps_here} step blocks; a runbook step takes one. "
                             "Split it into two ## steps.")
        for idea in ideas:
            has_box = has_box or any(k == "step" for k, _ in idea.blocks)
            idea_no += 1 if idea else 0  # every paragraph is numbered, so pins (i<N>-...) keep their meaning
            if idea and (idea.think or idea.data):
                # A runbook numbers its steps, and a kit page's overview (before the first ##) is not numbered.
                numbered = mode != "runbook" and not (kit and not heading)
                shown += numbered
                if idea.think:
                    thought.append(idea)
                    # The TOC shows the article's visible number; the link keeps the stable idea id.
                    toc.append(f'<a href="#idea-{idea_no}">{f"{shown}. " if numbered else ""}{inline(idea.think["key"])}</a>')
                part.append(learn_article(idea_no, idea, used, pins, sid, stitle, number=shown if numbered else False))
            else:  # a plain paragraph is prose; an empty holder only carries its blocks
                part.append(prose(idea) + _blocks(idea, sid, stitle))
        if step and not has_box:
            part.append(_step_box(None, sid, stitle))
        if not heading:
            h2 = ""
        elif step:
            h2 = f'<h2><span class="vv-step-n">{step_no}.</span> {inline(heading)}</h2>'
        else:
            h2 = f"<h2>{inline(heading)}</h2>"
        inner = "".join(part)
        # In a kit page each section opens and closes, and interactive.js adds its comment box at the end.
        inner = f'<details class="lvl" open><summary>{h2}</summary>{inner}</details>' if kit and heading else h2 + inner
        attrs = f' class="vv-sec vv-step" id="step-{step_no}"' if step else ' class="vv-sec"'
        out.append(f"<section{attrs}>{inner}</section>")
    if quiz:
        out.append(quiz_section(thought))
    body = "\n".join(out)
    script = f"\n<script>\n{(V2 / 'bold.js').read_text(encoding='ascii')}</script>" if "data-bold=" in body else ""
    kit_head, kit_tail, kit_scripts = _kit() if kit else ("", "", "")
    # The in-page list of key sentences is for learn pages; kit pages have html-plan's Contents (headings only).
    nav = f'\n<nav class="vv-toc">{"".join(toc)}</nav>' if toc and not kit else ""
    return LEARN_PAGE.format(
        title=inline(title), tokens=(V2 / "tokens.css").read_text(encoding="ascii"),
        common=(V2 / "common.css").read_text(encoding="ascii"), learn=(V2 / "learn.css").read_text(encoding="ascii"),
        look_css=_look_css(look), body_class="vv-page" + (f" look-{look}" if look else "") + (f" vv-mode-{mode}" if mode != "learn" else ""),
        kit_head=kit_head, kit_tail=kit_tail, page_title=html.escape(title),
        # data-numbers="off" drops html-plan's section signs; data-feedback="off" leaves the one Respond of interactive.js.
        body_attrs=' data-numbers="off" data-feedback="off"' if kit else "",
        main_open='\n<main class="vv-main">' if kit else "", main_close="\n</main>" if kit else "",
        kicker=f'<p class="vv-kicker">{html.escape(kicker)}</p>' if kicker else "",
        reader=f'<p class="vv-reader">For: {html.escape(reader)}</p>' if reader else "",
        dek=prose(dek, "vv-dek") if dek else "", nav=nav, sections=body,
        footer=f'\n<footer class="vv-foot">{"".join(prose(i, "vv-foot-p") for i in foot)}</footer>' if foot else "",
        script=script + kit_scripts)


def render_page(md_body, title="", pins=None, kicker="", look="", mode=None, quiz=False, reader=""):
    """An option sheet (no think block and no mode), else a reader page in `mode` (default learn)."""
    look = _look_name(look)
    if mode is not None and mode not in MODES:
        raise SystemExit(f"--mode must be one of {', '.join(MODES)}, not {mode!r}.")
    page_title, sections = parse_ideas(md_body)
    title = page_title or title
    if mode or quiz or reader or any(i.think for _, ideas in sections for i in ideas):
        return render_learning_page(title, sections, pins, kicker, look, mode or "learn", quiz, reader)
    used, idea_no, out = [], 0, []
    for heading, ideas in sections:
        part = [f"<h2>{html.escape(heading)}</h2>"] if heading else []
        for idea in ideas:
            if not idea:  # an empty holder carries only code or ask blocks, which option sheets do not show
                continue
            idea_no += 1
            part.append(f'<p class="vv-idea">{html.escape(idea)}</p>')
            part.append(idea_block(idea_no, idea, used, pins))
        out.append(f'<section class="vv-sec">{"".join(part)}</section>')
    tokens = (V2 / "tokens.css").read_text(encoding="ascii")
    common = (V2 / "common.css").read_text(encoding="ascii")
    body = "\n".join(out)
    # The script only drives the bold figures' buttons; every picture is complete without it.
    script = "\n<script>\n" + (V2 / "bold.js").read_text(encoding="ascii") + "</script>" if "data-bold=" in body else ""
    page = PAGE.format(title=html.escape(title), tokens=tokens, common=common, sections=body, script=script)
    if look:  # a look on an option sheet: the class on body, and its stylesheet after common.css
        page = page.replace("</style>\n</head>\n<body>", f'</style>{_look_css(look)}\n</head>\n<body class="look-{look}">', 1)
    return page
