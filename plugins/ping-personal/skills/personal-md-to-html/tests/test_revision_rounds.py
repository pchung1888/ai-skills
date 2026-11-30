"""Tests for the revision loop over many rounds: round counter, page family, pin history, archive and id floor.

Usage: python test_revision_rounds.py
The last line is ROUNDS PY TESTS PASS or ROUNDS PY TESTS FAIL. Also runs under: python -m pytest -s <this file>.
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parents[2]
SK = SKILLS_DIR / "personal-md-to-html"
REVISION_PY = SK / "revision" / "revision.py"
OLD_SAVED = SK / "evals" / "revision" / "fixtures" / "roundtrip" / "v1.saved.html"
OLD_SOURCE = SK / "evals" / "revision" / "fixtures" / "roundtrip" / "v1.html"
SKILL_FILES = [SK / "SKILL.md", SKILLS_DIR / "personal-htsw" / "SKILL.md"]
CREATED = "2026-01-01T00:00:00Z"
CONTEXT = "http://www.w3.org/ns/anno.jsonld"
BLOCK_PATTERN = re.compile(r'(<script type="application/ld\+json" id="rev-annotations">\n)(.*?)(\n</script>)', re.S)
PAGE_FIELDS = ["rev:round", "rev:nextN", "rev:archive"]
ITEM_FIELDS = ["rev:born", "rev:history"]
SOURCE = """<!doctype html><html><head><title>Guide</title></head><body>
<section id="intro"><h2>Introduction</h2>
<p>Alpha paragraph about the setup.</p>
<p>Bravo paragraph about the goal.</p></section>
<section id="steps"><h2>Steps</h2>
<p>Charlie paragraph for step one.</p>
<p>Delta paragraph for step two.</p>
<p>Echo paragraph for step three.</p>
<p>Foxtrot paragraph for the last step.</p></section>
</body></html>
"""
PIN = {"A": "00000000-0000-4000-8000-00000000000a", "B": "00000000-0000-4000-8000-00000000000b",
       "C": "00000000-0000-4000-8000-00000000000c", "D": "00000000-0000-4000-8000-00000000000d",
       "E": "00000000-0000-4000-8000-00000000000e", "F": "00000000-0000-4000-8000-00000000000f"}


def run_py(*args):
    run = subprocess.run([sys.executable, str(REVISION_PY), *[str(a) for a in args]],
                         capture_output=True, text=True, encoding="utf-8")
    return run.returncode, (run.stdout + run.stderr).strip()


def edit(text, find, replace):
    """Plays the agent: changes the source text and fails loudly when the text to change is missing."""
    assert find in text, "edit: %r not in the source" % find
    return text.replace(find, replace)


def read_block(page_file):
    match = BLOCK_PATTERN.search(Path(page_file).read_text(encoding="utf-8"))
    return json.loads(match.group(2)) if match else {}


def html_tag(page_file):
    return re.search(r"<html[^>]*>", Path(page_file).read_text(encoding="utf-8")).group(0)


def attr(page_file, name):
    found = re.search(r'\s%s="([^"]*)"' % name, html_tag(page_file))
    return found.group(1) if found else None


def target_of(page_file, start_text):
    """Returns the data-rev-id of the paragraph whose text starts with start_text."""
    text = Path(page_file).read_text(encoding="utf-8")
    found = re.search(r'<p[^>]*data-rev-id="([^"]+)"[^>]*>%s' % re.escape(start_text), text)
    assert found, "no paragraph starting %r in %s" % (start_text, page_file)
    return found.group(1)


def save_page(page_file, pins, out_file, **page_override):
    """Plays the browser: writes a rev-annotations block shaped like annotationPage() in revision.js.
    Page fields and per-pin born/history are copied from the block the page already holds."""
    page_text = Path(page_file).read_text(encoding="utf-8")
    old = read_block(page_file)
    doc = re.search(r'\sdata-rev-doc="([^"]*)"', page_text).group(1)
    old_items = {item["id"]: item for item in old.get("items", [])}
    items = []
    for pin in pins:
        item = {
            "id": "urn:uuid:" + pin["id"], "type": "Annotation", "motivation": "editing",
            "created": CREATED, "modified": CREATED,
            "body": {"type": "TextualBody", "format": "text/plain", "purpose": "editing", "value": pin["comment"]},
            "target": {"source": "urn:rev:" + doc, "selector": [
                {"type": "CssSelector", "value": '[data-rev-id="%s"]' % pin["target"]},
                {"type": "TextQuoteSelector", "exact": pin["quote"], "prefix": "", "suffix": ""}]},
            "rev:kind": "p", "rev:section": pin.get("section", ""), "rev:intent": "wording",
            "rev:state": "open", "rev:status": pin["status"], "rev:n": pin["n"],
        }
        carried = old_items.get(item["id"], {})
        for field in ITEM_FIELDS:
            if field in carried:
                item[field] = carried[field]
        if "born" in pin:
            item["rev:born"] = pin["born"]
        items.append(item)
    block = {"@context": CONTEXT, "type": "AnnotationPage", "rev:doc": doc, "items": items}
    for field in PAGE_FIELDS:
        if field in old:
            block[field] = old[field]
    block.update(page_override)
    body = json.dumps(block, indent=2, ensure_ascii=False).replace("</", "<\\/")
    if BLOCK_PATTERN.search(page_text):
        page_text = BLOCK_PATTERN.sub(lambda m: m.group(1) + body + m.group(3), page_text)
    else:
        script = '<script type="application/ld+json" id="rev-annotations">\n%s\n</script>\n' % body
        page_text = page_text.replace("</body>", script + "</body>")
    Path(out_file).write_text(page_text, encoding="utf-8")


def pin(letter, target, quote, comment, status="new", n=1, **extra):
    return dict(id=PIN[letter], target=target, quote=quote, comment=comment, status=status, n=n,
                section=target.split("-")[0], **extra)


def with_verdicts(ledger_file, verdicts):
    """Plays the agent: adds a verdict and a reason to each ledger row (letter -> (verdict, reason))."""
    rows = json.loads(Path(ledger_file).read_text(encoding="utf-8"))
    by_id = {"urn:uuid:" + v: k for k, v in PIN.items()}
    for row in rows:
        verdict, reason = verdicts[by_id[row["id"]]]
        row["verdict"], row["reason"] = verdict, reason
    Path(ledger_file).write_text(json.dumps(rows, indent=2), encoding="utf-8")


def items_by_letter(block, key="items"):
    by_id = {"urn:uuid:" + v: k for k, v in PIN.items()}
    return {by_id[item["id"]]: item for item in block.get(key, [])}


def history_of(item):
    return [(h["round"], h["verdict"]) for h in item.get("rev:history", [])]


class RoundsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def path(self, name):
        return self.dir / name

    def step(self, number, code, text):
        self.assertEqual(code, 0, "step %d: exit %s: %s" % (number, code, text))

    def rows(self, saved, ledger, step_number):
        code, text = run_py("extract", saved, "--out", ledger)
        self.step(step_number, code, text)
        return text, json.loads(Path(ledger).read_text(encoding="utf-8"))

    def test_three_round_loop(self):
        src = self.path("src.html")
        src.write_text(SOURCE, encoding="utf-8")
        # step 1
        code, text = run_py("inject", src, "--out", self.path("guide.html"))
        self.step(1, code, text)
        self.assertIsNone(attr(self.path("guide.html"), "data-rev-round"), "step 1: a plain first inject stamps no round (missing means round 1)")
        t = {k: target_of(self.path("guide.html"), v) for k, v in
             {"A": "Alpha", "B": "Bravo", "C": "Charlie", "D": "Foxtrot"}.items()}
        # step 2
        save_page(self.path("guide.html"), [
            pin("A", t["A"], "Alpha paragraph about the setup.", "make it shorter", n=1),
            pin("B", t["B"], "Bravo paragraph about the goal.", "say the goal first", n=2),
            pin("C", t["C"], "Charlie paragraph for step one.", "what is this", n=3),
            pin("D", t["D"], "Foxtrot paragraph for the last step.", "drop this step", n=4)],
            self.path("guide.rev-1.html"))
        out, rows = self.rows(self.path("guide.rev-1.html"), self.path("guide.pins.json"), 2)
        self.assertIn("ANNOTATIONS VALID: 4", out, "step 2")
        for row in rows:
            self.assertEqual((row.get("round"), row.get("born"), row.get("history"), row.get("created")),
                             (1, 1, [], CREATED), "step 2: row %s" % row.get("id"))
        # step 3
        edited = edit(edit(SOURCE, "Alpha paragraph about the setup.", "Alpha paragraph, shorter."),
                      "Bravo paragraph about the goal.", "Bravo paragraph about the goal, first.")
        edited = edit(edited, "<p>Foxtrot paragraph for the last step.</p>", "")
        self.path("edited.html").write_text(edited, encoding="utf-8")
        with_verdicts(self.path("guide.pins.json"), {"A": ("done", "shortened"), "B": ("done", "goal first"),
                      "C": ("kept", "unclear"), "D": ("orphaned", "step removed")})
        code, text = run_py("inject", self.path("edited.html"), "--out", self.path("guide.v2.html"),
                            "--carry-ids-from", self.path("guide.html"), "--statuses", self.path("guide.pins.json"),
                            "--default", "off")
        self.step(3, code, text)
        v2 = self.path("guide.v2.html")
        self.assertEqual(attr(v2, "data-rev-round"), "2", "step 3: round")
        self.assertRegex(attr(v2, "data-rev-doc") or "", r"^guide-v2-", "step 3: doc id")
        self.assertEqual(attr(v2, "data-rev-family"), "guide", "step 3: family")
        code, text = run_py("report", self.path("guide.pins.json"), v2)
        self.step(3, code, text)
        self.assertIn("REVISE REPORT OK: 4 pins = 2 done, 1 kept, 1 orphaned", text, "step 3: report line")
        # step 4
        block = read_block(v2)
        live = items_by_letter(block)
        self.assertEqual(sorted(live), ["A", "B", "C", "D"], "step 4: 4 live items")
        self.assertEqual({k: i["rev:status"] for k, i in live.items()},
                         {"A": "done", "B": "done", "C": "new", "D": "new"}, "step 4: statuses")
        for letter, item in live.items():
            self.assertEqual(item["created"], CREATED, "step 4: created of %s must not change" % letter)
            self.assertEqual(len(item.get("rev:history", [])), 1, "step 4: one history entry for %s" % letter)
            self.assertEqual(item["rev:history"][0]["round"], 1, "step 4: round of %s" % letter)
        self.assertEqual(live["C"]["rev:history"][0]["verdict"], "kept", "step 4: C verdict")
        self.assertEqual(live["C"]["rev:history"][0]["reason"], "unclear", "step 4: C reason")
        self.assertEqual(block.get("rev:archive", []), [], "step 4: archive is empty")
        # step 5
        t["E"] = target_of(v2, "Delta")
        t["F"] = target_of(v2, "Echo")
        save_page(v2, [
            pin("A", t["A"], "Alpha paragraph, shorter.", "make it shorter", status="done", n=1),
            pin("B", t["B"], "Bravo paragraph about the goal, first.", "still wrong", status="new", n=2),
            pin("C", t["C"], "Charlie paragraph for step one.", "what is this", n=3),
            pin("D", t["D"], "Foxtrot paragraph for the last step.", "drop this step", n=4),
            pin("E", t["E"], "Delta paragraph for step two.", "more detail", n=5, born=2)],
            self.path("guide-v2.rev-2.html"), **{"rev:nextN": 7})
        out, rows = self.rows(self.path("guide-v2.rev-2.html"), self.path("guide-v2.pins.json"), 5)
        self.assertIn("ANNOTATIONS VALID: 5", out, "step 5")
        by_row = {"urn:uuid:" + v: k for k, v in PIN.items()}
        row_of = {by_row[r["id"]]: r for r in rows}
        self.assertEqual(row_of["B"]["status"], "new", "step 5: B status")
        self.assertIn("done", [h["verdict"] for h in row_of["B"]["history"]], "step 5: B has a done entry")
        self.assertEqual(row_of["E"]["born"], 2, "step 5: E born")
        # step 6
        v3_source = edit(edited, "</section>\n</body>", "<p>Golf paragraph added for the last round.</p></section>\n</body>")
        self.path("edited2.html").write_text(v3_source, encoding="utf-8")
        with_verdicts(self.path("guide-v2.pins.json"), {"A": ("done", "accepted by reader"), "B": ("done", "rewritten"),
                      "C": ("kept", "still unclear"), "D": ("orphaned", "step removed"), "E": ("done", "detail added")})
        code, text = run_py("inject", self.path("edited2.html"), "--out", self.path("guide.v3.html"),
                            "--carry-ids-from", v2, "--statuses", self.path("guide-v2.pins.json"), "--default", "off")
        self.step(6, code, text)
        v3 = self.path("guide.v3.html")
        self.assertEqual(attr(v3, "data-rev-round"), "3", "step 6: round")
        self.assertRegex(attr(v3, "data-rev-doc") or "", r"^guide-v3-", "step 6: doc id")
        self.assertEqual(len({attr(self.path("guide.html"), "data-rev-doc"), attr(v2, "data-rev-doc"), attr(v3, "data-rev-doc")}),
                         3, "step 6: three different doc ids")
        # step 7
        block = read_block(v3)
        live, archived = items_by_letter(block), items_by_letter(block, "rev:archive")
        self.assertEqual(sorted(live), ["B", "C", "D", "E"], "step 7: live pins")
        self.assertEqual(sorted(archived), ["A"], "step 7: archive holds only A")
        self.assertEqual(history_of(archived["A"]), [(1, "done"), (2, "done")], "step 7: A history")
        self.assertEqual(history_of(live["B"]), [(1, "done"), (2, "done")], "step 7: B history")
        self.assertEqual(live["B"]["rev:status"], "done", "step 7: B status")
        self.assertEqual(history_of(live["C"]), [(1, "kept"), (2, "kept")], "step 7: C history")
        self.assertEqual(live["E"]["rev:born"], 2, "step 7: E born")
        self.assertEqual(len(live["E"]["rev:history"]), 1, "step 7: E one entry")
        self.assertEqual(block.get("rev:nextN"), 7, "step 7: nextN")
        for item in list(live.values()) + list(archived.values()):
            self.assertEqual(item["created"], CREATED, "step 7: created unchanged")
        # step 8
        self.assertNotEqual(target_of(v3, "Golf"), t["D"], "step 8: the new paragraph reuses D's retired id")
        # step 9
        save_page(v3, [
            pin("B", t["B"], "Bravo paragraph about the goal, first.", "still wrong", status="done", n=2),
            pin("C", t["C"], "Charlie paragraph for step one.", "what is this", n=3),
            pin("D", t["D"], "Foxtrot paragraph for the last step.", "drop this step", n=4),
            pin("E", t["E"], "Delta paragraph for step two.", "more detail", status="done", n=5)],
            self.path("guide-v3.rev-3.html"))
        _, rows = self.rows(self.path("guide-v3.rev-3.html"), self.path("guide-v3.pins.json"), 9)
        with_verdicts(self.path("guide-v3.pins.json"), {"B": ("done", "same"), "C": ("kept", "same"),
                      "D": ("orphaned", "same"), "E": ("done", "same")})
        code, text = run_py("inject", self.path("edited2.html"), "--out", self.path("guide.v4.html"),
                            "--carry-ids-from", v3, "--statuses", self.path("guide-v3.pins.json"), "--default", "off")
        self.step(9, code, text)
        block = read_block(self.path("guide.v4.html"))
        live, archived = items_by_letter(block), items_by_letter(block, "rev:archive")
        self.assertEqual(sorted(archived), ["A", "B", "E"], "step 9: archive holds A once, B and E")
        self.assertEqual(len(block.get("rev:archive", [])), 3, "step 9: A is archived once")
        self.assertEqual(sorted(live), ["C", "D"], "step 9: live pins")

    def test_old_saved_page_still_injects(self):
        """Step 10: a saved page from before rounds (no new fields, no sidecar) injects as round 2 with one history entry."""
        saved = self.path("old.rev-1.html")
        saved.write_text(OLD_SAVED.read_text(encoding="utf-8"), encoding="utf-8")
        ledger = self.path("old.pins.json")
        code, text = run_py("extract", saved, "--out", ledger)
        self.step(10, code, text)
        rows = json.loads(ledger.read_text(encoding="utf-8"))
        for row in rows:
            row["verdict"], row["reason"] = "kept", "old data"
        ledger.write_text(json.dumps(rows), encoding="utf-8")
        code, text = run_py("inject", OLD_SOURCE, "--out", self.path("old.v2.html"),
                            "--carry-ids-from", saved, "--statuses", ledger, "--default", "off")
        self.step(10, code, text)
        self.assertEqual(attr(self.path("old.v2.html"), "data-rev-round"), "2", "step 10: round")
        for item in read_block(self.path("old.v2.html"))["items"]:
            self.assertEqual(len(item.get("rev:history", [])), 1, "step 10: one history entry")


def revise_section(skill_file):
    text = Path(skill_file).read_text(encoding="utf-8")
    start = re.search(r"^## Revise mode\s*$", text, re.M)
    assert start, "no '## Revise mode' heading in %s" % skill_file
    rest = text[start.end():]
    following = re.search(r"^## ", rest, re.M)
    return rest[:following.start()] if following else rest


class SkillTextTests(unittest.TestCase):
    def test_skill_text_many_rounds(self):
        for skill_file in SKILL_FILES:
            section = revise_section(skill_file)
            for phrase in ["round", "reason", "reopened", "archive", "unchanged since round"]:
                self.assertIn(phrase, section, "%s: Revise mode section lacks %r" % (skill_file.parent.name, phrase))


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=2).result
    if result.wasSuccessful():
        print("ROUNDS PY TESTS PASS")
    else:
        print("ROUNDS PY TESTS FAIL")
        sys.exit(1)
