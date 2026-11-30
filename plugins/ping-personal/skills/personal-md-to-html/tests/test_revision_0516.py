"""Tests for 0.51.6: the page id and source follow a rebuild, and the skill text states the new rules.

Usage: python test_revision_0516.py
The last line is 0516 PY TESTS PASS or 0516 PY TESTS FAIL.
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parents[2]
REVISION_PY = SKILLS_DIR / "personal-md-to-html" / "revision" / "revision.py"
SKILL_FILES = [SKILLS_DIR / "personal-md-to-html" / "SKILL.md", SKILLS_DIR / "personal-htsw" / "SKILL.md"]
V4_PAGE = ('<!doctype html><html data-rev-doc="page-v4-aaaaaaaa" data-rev-source="page-v4.md"><head><title>t</title></head>'
           '<body><h1>Title</h1><p>Body text one.</p></body></html>')
NO_ATTR_PAGE = '<!doctype html><html><head><title>t</title></head><body><h1>Title</h1><p>Body text one.</p></body></html>'
PHRASES = ["--carry-ids-from", "NODE_PATH", "press R", ".rev-", "240 px", "--source"]


def inject(source, out, *extra):
    run = subprocess.run([sys.executable, str(REVISION_PY), "inject", str(source), "--out", str(out), *extra],
                         capture_output=True, text=True, encoding="utf-8")
    return run.returncode, (run.stdout + run.stderr).strip()


def html_tag(page_file):
    return re.search(r"<html[^>]*>", Path(page_file).read_text(encoding="utf-8")).group(0)


class Inject0516Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.source = self.dir / "page-v4.html"
        self.source.write_text(V4_PAGE, encoding="utf-8")
        self.out = self.dir / "page-v5.html"

    def test_rebuild_takes_the_new_page_id(self):
        code, text = inject(self.source, self.out)
        self.assertEqual(code, 0, text)
        tag = html_tag(self.out)
        self.assertEqual(tag.count("data-rev-doc="), 1, tag)
        doc = re.search(r'data-rev-doc="([^"]*)"', tag).group(1)
        self.assertRegex(doc, r"^page-v5-[0-9a-f]{8}$", "data-rev-doc is %s; it must follow --out" % doc)

    def test_rebuild_source_follows_the_input(self):
        code, text = inject(self.source, self.out)
        self.assertEqual(code, 0, text)
        tag = html_tag(self.out)
        self.assertEqual(tag.count("data-rev-source="), 1, tag)
        self.assertEqual(re.search(r'data-rev-source="([^"]*)"', tag).group(1), "page-v4.html")

    def test_source_flag_wins(self):
        code, text = inject(self.source, self.out, "--source", "page-v5.md")
        self.assertEqual(code, 0, text)
        self.assertEqual(re.search(r'data-rev-source="([^"]*)"', html_tag(self.out)).group(1), "page-v5.md")

    def test_first_inject_unchanged(self):
        self.source.write_text(NO_ATTR_PAGE, encoding="utf-8")
        code, text = inject(self.source, self.out)
        self.assertEqual(code, 0, text)
        tag = html_tag(self.out)
        self.assertTrue(re.search(r'data-rev-doc="page-v5-', tag), tag)
        self.assertEqual(re.search(r'data-rev-source="([^"]*)"', tag).group(1), "page-v4.html")

    def test_statuses_use_the_new_id(self):
        ledger = self.dir / "pins.json"
        row = {"id": "urn:uuid:00000000-0000-4000-8000-000000000001", "target": "h-1", "kind": "h", "section": "",
               "quote": "Title", "comment": "Shorten", "intent": "wording", "n": None, "title": "", "color": "",
               "status": "new"}
        ledger.write_text(json.dumps([row]), encoding="utf-8")
        code, text = inject(self.source, self.out, "--statuses", ledger)
        self.assertEqual(code, 0, text)
        page = self.out.read_text(encoding="utf-8")
        self.assertIn("urn:rev:page-v5-", page)
        self.assertNotIn("page-v4-aaaaaaaa", page)


def revise_section(path):
    text = Path(path).read_text(encoding="utf-8")
    start = re.search(r"^## Revise mode\s*$", text, re.M)
    if not start:
        return ""
    nxt = re.search(r"^## ", text[start.end():], re.M)
    return text[start.start():start.end() + nxt.start()] if nxt else text[start.start():]


class SkillText0516Tests(unittest.TestCase):
    def test_revise_section_holds_the_new_phrases(self):
        for path in SKILL_FILES:
            section = revise_section(path)
            self.assertTrue(section, "%s has no Revise mode section" % path)
            missing = [p for p in PHRASES if p not in section]
            self.assertEqual(missing, [], "%s Revise mode section lacks %s" % (path, missing))


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=1).result
    ok = result.wasSuccessful()
    print("0516 PY TESTS PASS" if ok else "0516 PY TESTS FAIL")
    sys.exit(0 if ok else 1)
