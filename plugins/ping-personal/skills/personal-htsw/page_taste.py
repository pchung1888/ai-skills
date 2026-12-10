#!/usr/bin/env python3
"""Check built HTML pages against the page taste rules (references/page-taste.md).

Usage:
  python page_taste.py lint <page.html> [--rules <rules.json>] [--spec <page.walk.json>]
  python page_taste.py cross <page.html> <page.html> [...]

lint reads one page. cross compares pages that are published together.
Each finding is one line: FAIL or WARN, the rule id, then what was found.
Exit code 1 when any FAIL line is printed, 0 otherwise. WARN lines never change the exit code.

rules.json holds the rules that differ per project. Every key is optional:
  "voice": "team"             no I, me, my, you or your in reader text
  "no_questions": true        the page asks the reader nothing
  "standalone": true          every link stays on the page or goes to http(s)
  "no_effort_estimates": true flag "15 to 30 days" style estimates
  "banned": ["Build half"]    labels the owner rejected (any case)
  "private_links": ["dev-notes"]  link targets this page must not point at
  "people": ["Alex"]          flag work given to these names ("Alex will build")
  "allow": ["My preferences"] names to ignore in the rules above
  "max_sentence_words": 20

Rules that can be decided from the text alone print FAIL. Rules that guess (effort estimates, named
assignments, text budgets, repeated facts, counts) print WARN, because a person must read the hit.
"""
import argparse
import html.parser
import json
import re
import sys
from pathlib import Path

SKIP = {"script", "style", "code", "pre", "template", "textarea"}  # never reader text
CHROME = {"nav", "button", "a", "summary", "label", "select"}       # controls: not checked for sentence length
BLOCK = {"p", "li", "td", "th", "figcaption", "h1", "h2", "h3", "h4", "dd", "dt", "blockquote"}
INLINE = {"b", "strong", "i", "em", "span", "a", "code", "small", "sup", "sub", "u", "mark", "abbr", "kbd"}
UI = {"button", "label", "select", "option"}  # control text: never checked for voice
VOID = {"br", "hr", "img", "input", "meta", "link", "source", "wbr", "col", "area", "base", "embed", "track"}
# A step may hold this many words outside its figure before the detail belongs in Reference (about 3 lines of 20).
STEP_WORDS_MAX = 70
TAKEAWAYS_MAX = 2
# Two sentences on different pages that share this much of their content words are the same fact worded twice.
SAME_FACT_MIN = 0.6
PAIRS_SHOWN = 20  # cross prints this many near-duplicate pairs, closest first
STOP = set("the a an and or but of to in on at for with by from as is are was were be been it its this that these those "
           "so if then than not no each every all any one will can may do does has have".split())
NUMBER_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen".split())}
EFFORT = re.compile(r"\b\d+(?:\s*(?:to|-)\s*\d+)?\s*(?:hours?|days?|weeks?|sprints?|man-days?)\b"
                    r"|\b(?:small|medium|large) to (?:build|do|make|write)\b", re.I)
ASSIGN = r"\s+(?:will|picks?|owns?|takes?|builds?|writes?|is assigned|works? on|handles?)\b"


class Page(html.parser.HTMLParser):
    """Collects reader text per block, links, ids, svg labels and the facts the rules need."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []        # (tag, attrs dict)
        self.blocks = []       # {"tag", "text", "sec", "chrome", "ref"}: one per p/li/td/heading
        self.cur = []          # open blocks, innermost last
        self.ids, self.hrefs = set(), []
        self.sections = []     # {"id", "cls", "words", "visual"}
        self.sec = None
        self.svgs = []         # {"label", "text"}
        self.svg = None
        self.all_text = []     # every reader-visible string, svg text included
        self.reader = []       # the same without control text (buttons, labels, the revision toolbar)
        self.folds = []        # words and headings inside each <details>
        self.takeaways = 0
        self.questions = 0

    def inside(self, names):
        return any(t in names for t, _ in self.stack)

    def off_page(self):
        """Inside a control or the revision toolbar."""
        return any(t in UI or "data-rev-ui" in a for t, a in self.stack)

    def gap(self, mark):
        for b in self.cur:
            b["parts"].append(mark)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        # A new element separates words. A block element also ends the sentence before it.
        self.gap(" " if tag in INLINE else "\n")
        if tag in ("b", "strong"):
            a["_lead"] = bool(self.cur) and not norm("".join(self.cur[-1]["parts"]))
        if tag not in VOID:
            self.stack.append((tag, a))
        cls = (a.get("class") or "").split()
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag == "section":
            self.sec = {"id": a.get("id") or "", "cls": cls, "words": 0, "visual": False}
            self.sections.append(self.sec)
        if self.sec is not None and (tag in ("svg", "table", "figure") or {"stats", "ba", "chips", "fig"} & set(cls)):
            self.sec["visual"] = True
        if tag == "svg" and self.svg is None:
            self.svg = {"label": a.get("aria-label") or "", "text": []}
        if tag == "details":
            self.folds.append({"cls": cls, "words": 0, "heads": 0, "open": True})
        if tag in ("h2", "h3") and self.folds and self.folds[-1]["open"]:
            self.folds[-1]["heads"] += 1
        if "remember" in cls:
            self.takeaways += 1
        if (tag == "fieldset" and "q" in cls) or (tag == "details" and "check" in cls):
            self.questions += 1
        if tag in BLOCK and not self.inside(SKIP):
            ref = self.sec is not None and "ref-sec" in self.sec["cls"]
            self.cur.append({"tag": tag, "parts": [], "sec": self.sec["id"] if self.sec else "", "ref": ref,
                             "chrome": self.inside(CHROME) or "data-rev-ui" in a})

    def handle_endtag(self, tag):
        if tag == "svg" and self.svg is not None and not any(t == "svg" for t, _ in self.stack[:-1]):
            self.svg["text"] = norm(" ".join(self.svg["text"]))
            self.svgs.append(self.svg)
            self.svg = None
        if tag == "details" and self.folds:
            for f in reversed(self.folds):
                if f["open"]:
                    f["open"] = False
                    break
        if tag == "section":
            self.sec = None
        # A bold label that opens a block ("If it fails: ...") is a heading for the text after it, not part of its sentence.
        lead = tag in ("b", "strong") and any(t == tag and a.get("_lead") for t, a in self.stack[-1:])
        self.gap("\n" if lead or tag in ("small", "legend", "summary") or tag not in INLINE else " ")
        if self.cur and self.cur[-1]["tag"] == tag:
            b = self.cur.pop()
            b["text"] = "\n".join(x for x in (norm(x) for x in "".join(b.pop("parts")).split("\n")) if x)
            if b["text"]:
                self.blocks.append(b)
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.inside(SKIP) or not data.strip():
            return
        self.all_text.append(data)
        if not self.off_page():
            self.reader.append(data)
        if self.svg is not None:
            self.svg["text"].append(data)
            return
        for b in self.cur:
            b["parts"].append(data)
        n = words(data)
        if self.sec is not None and not self.inside(CHROME | {"figure", "table", "h2"}) and not any("hidden" in a for _, a in self.stack):
            self.sec["words"] += n
        for f in self.folds:
            if f["open"]:
                f["words"] += n


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def words(s):
    return len(re.findall(r"[A-Za-z0-9][\w'./+-]*", s))


def sentences(s):
    return [x for line in s.split("\n") for x in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"(])", line) if x.strip()]


def content(s):
    return {w for w in re.findall(r"[a-z0-9.]+", s.lower()) if len(w) > 2 and w not in STOP}


def load(path):
    raw = Path(path).read_bytes()
    text = re.sub(r' data-rev-id="[^"]*"', "", raw.decode("utf-8", "replace"))
    p = Page()
    p.feed(text)
    p.raw, p.name = raw, Path(path).name
    return p


def lint(page, rules, spec=None):
    out = []

    def add(level, rid, detail):
        out.append((level, rid, detail))

    bad = [b for b in page.raw if b > 126]
    if bad:
        add("FAIL", "ascii-only", "%d non-ASCII bytes" % len(bad))
    cap = int(rules.get("max_sentence_words", 20))
    for b in page.blocks:
        if b["chrome"] or b["tag"] in ("h1", "h2", "h3", "h4", "th"):
            continue
        for s in sentences(b["text"]):
            if words(s) > cap:
                add("FAIL", "sentence-length", "%d words (limit %d): %s" % (words(s), cap, s[:70]))
    missing = sorted({h for h in page.hrefs if h.startswith("#") and len(h) > 1 and h[1:] not in page.ids})
    if missing:
        add("FAIL", "dead-link", "links to ids that are not on the page: %s" % ", ".join(missing[:8]))
    heads = [i for i, b in enumerate(page.blocks) if b["tag"] in ("h2", "h3", "h4")]
    for i in heads:
        nxt = page.blocks[i + 1] if i + 1 < len(page.blocks) else None
        if nxt and nxt["tag"] == page.blocks[i]["tag"] and nxt["sec"] == page.blocks[i]["sec"]:
            add("FAIL", "empty-heading", "heading with nothing under it: %s" % page.blocks[i]["text"][:60])
    for f in page.folds:
        if not {"check", "stepmap", "recap"} & set(f["cls"]) and (f["heads"] or f["words"] > 80):
            add("FAIL", "folded-content", "a <details> fold hides %d words and %d headings; main content stays open" % (f["words"], f["heads"]))
    if page.takeaways > TAKEAWAYS_MAX:
        add("WARN", "takeaway-budget", "%d Remember callouts (keep at most %d)" % (page.takeaways, TAKEAWAYS_MAX))
    for s in page.sections:
        if "sec" not in s["cls"] or "ref-sec" in s["cls"] or s["id"] in ("intro", "flow", "answers", ""):
            continue
        if not s["visual"]:
            add("WARN", "step-needs-figure", "section %s has no figure, chart or table" % s["id"])
        if s["words"] > STEP_WORDS_MAX:
            add("WARN", "step-text-budget", "section %s has %d words outside its figure (about %d fit); move detail to Reference" % (s["id"], s["words"], STEP_WORDS_MAX))
    seen = {}
    for b in page.blocks:
        if b["chrome"] or b["ref"]:
            continue
        for s in sentences(b["text"]):
            if words(s) >= 6:
                seen.setdefault(s.lower(), []).append(b["sec"])
    twice = [s for s, where in seen.items() if len(where) > 1]
    if twice:
        add("WARN", "fact-stated-twice", "%d sentences appear more than once outside Reference, for example: %s" % (len(twice), " | ".join(x[:50] for x in twice[:3])))

    reader = " ".join(page.reader)
    for phrase in rules.get("allow", []):  # a product or feature name that would trip a rule, such as "My preferences"
        reader = re.sub(re.escape(phrase), " ", reader, flags=re.I)
    if rules.get("voice") == "team":
        # "I" counts only as a capital, so a list marker "i" is not flagged. "/api/me" is skipped by the "/" lookbehind.
        hits = sorted(set(m.group(0).lower() if m.group(0) != "I" else "I"
                          for m in re.finditer(r"(?<![\w'/.-])(?:I|(?i:me|my|you|your|yours))(?![\w'/-])", reader)))
        if hits:
            add("FAIL", "voice-team", "reader text says: %s" % ", ".join(hits))
    if rules.get("no_questions"):
        asks = [s for b in page.blocks if not b["chrome"] for s in sentences(b["text"]) if s.rstrip().endswith("?")]
        if page.questions or asks:
            add("FAIL", "no-questions", "%d question boxes, %d question sentences%s" % (page.questions, len(asks), ": " + asks[0][:60] if asks else ""))
    if rules.get("standalone"):
        away = sorted({h for h in page.hrefs if not re.match(r"#|https?://|mailto:", h)})
        if away:
            add("FAIL", "standalone", "links that need another local file: %s" % ", ".join(away[:6]))
    for target in rules.get("private_links", []):
        hit = [h for h in page.hrefs if target.lower() in h.lower()]
        if hit:
            add("FAIL", "private-link", "link to a private page (%s): %s" % (target, hit[0][:80]))
    for label in rules.get("banned", []):
        n = reader.lower().count(label.lower())
        if n:
            add("FAIL", "banned-label", "%r appears %d time(s)" % (label, n))
    if rules.get("no_effort_estimates"):
        for m in EFFORT.finditer(reader):
            add("WARN", "effort-estimate", "%r in: %s" % (m.group(0), norm(reader[max(0, m.start() - 40):m.end() + 20])))
    for person in rules.get("people", []):
        m = re.search(r"\b%s%s" % (re.escape(person), ASSIGN), reader)
        if m:
            add("WARN", "named-assignment", "work is given to a named person: %s" % norm(reader[m.start():m.end() + 40]))
    if spec:
        shown = norm(reader)
        for step in spec.get("steps", []):
            fields = [("name", step.get("name")), ("lead", step.get("lead")), ("takeaway", step.get("takeaway"))]
            if "flow" in page.ids:
                fields.append(("sub", step.get("sub")))
            for key, val in fields:
                plain = norm(re.sub(r"\[([^\]]+)\]\(#[\w-]+\)|\*\*(.+?)\*\*|`([^`]+)`", lambda m: m.group(1) or m.group(2) or m.group(3), str(val or "")))
                if plain and plain not in shown:
                    add("WARN", "spec-drift", "step %s %s is in the spec but not on the page, so a rebuild changes the page: %s" % (step.get("id"), key, plain[:60]))
    return out


def add_counts(out, pages):
    """The same noun with two different counts ("nine phases" and "seven phases") is a stale number."""
    found = {}
    for p in pages:
        for m in re.finditer(r"\b(\d{1,3}|%s)\s+([a-z]{4,}s)\b" % "|".join(NUMBER_WORDS), " ".join(p.all_text), re.I):
            n = NUMBER_WORDS.get(m.group(1).lower())
            n = int(m.group(1)) if n is None else n
            found.setdefault(m.group(2).lower(), {}).setdefault(n, set()).add(p.name)
    for noun, by_n in sorted(found.items()):
        per_page = {}
        for n, names in by_n.items():
            for name in names:
                per_page.setdefault(name, set()).add(n)
        firm = {name: next(iter(ns)) for name, ns in per_page.items() if len(ns) == 1}  # pages that state one count only
        if len(set(firm.values())) > 1 and noun not in ("words", "times", "days", "weeks", "months", "years", "hours", "minutes"):
            out.append(("WARN", "count-differs", "%s: %s" % (noun, "; ".join("%d in %s" % (n, name) for name, n in sorted(firm.items())))))


def cross(pages):
    out = []
    add_counts(out, pages)
    # A chart with the same label on two pages must show the same text.
    charts = {}
    for p in pages:
        for s in p.svgs:
            if len(s["label"]) >= 8:
                charts.setdefault(s["label"], {}).setdefault(s["text"], set()).add(p.name)
    for label, by_text in charts.items():
        if len(by_text) > 1:
            out.append(("FAIL", "shared-chart-differs", "chart %r has %d different versions: %s" % (
                label[:50], len(by_text), " | ".join(", ".join(sorted(w)) for w in by_text.values()))))
    # The same fact worded two ways on two pages.
    sents = []
    for p in pages:
        for b in p.blocks:
            if b["chrome"] or b["tag"] in ("h1", "h2", "h3", "h4", "th"):
                continue
            for s in sentences(b["text"]):
                if words(s) >= 6:
                    sents.append((p.name, s, content(s)))
    seen, pairs = set(), []
    for i, (pa, sa, ca) in enumerate(sents):
        for pb, sb, cb in sents[i + 1:]:
            if pa == pb or sa.lower() == sb.lower() or not ca or not cb:
                continue
            share = len(ca & cb) / len(ca | cb)
            key = tuple(sorted((sa.lower(), sb.lower())))
            if share >= SAME_FACT_MIN and key not in seen:
                seen.add(key)
                pairs.append((share, "%s: %s  <>  %s: %s" % (pa, sa[:80], pb, sb[:80])))
    pairs.sort(reverse=True)  # the closest wordings first: those are most likely one fact
    out += [("WARN", "fact-worded-two-ways", text) for _, text in pairs[:PAIRS_SHOWN]]
    if len(pairs) > PAIRS_SHOWN:
        out.append(("WARN", "fact-worded-two-ways", "%d more pairs not shown" % (len(pairs) - PAIRS_SHOWN)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    li = sub.add_parser("lint")
    li.add_argument("page")
    li.add_argument("--rules")
    li.add_argument("--spec")
    cr = sub.add_parser("cross")
    cr.add_argument("pages", nargs="+")
    a = ap.parse_args()
    if a.cmd == "lint":
        rules = json.loads(Path(a.rules).read_text(encoding="utf-8")) if a.rules else {}
        spec = json.loads(Path(a.spec).read_text(encoding="utf-8")) if a.spec else None
        found = lint(load(a.page), rules, spec)
    else:
        if len(a.pages) < 2:
            sys.exit("page_taste: cross needs two or more pages")
        found = cross([load(p) for p in a.pages])
    for level, rid, detail in found:
        print(("%s  %-22s %s" % (level, rid, detail)).encode("ascii", "replace").decode("ascii"))
    fails = sum(1 for f in found if f[0] == "FAIL")
    print("TASTE %s (%d fail, %d warn)" % ("FAIL" if fails else "PASS", fails, len(found) - fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
