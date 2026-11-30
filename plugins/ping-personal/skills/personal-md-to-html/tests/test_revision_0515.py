"""Tests for the 0.51.5 inject changes: the page id follows --out, and every section with an id gets a section pin id.

Usage: python test_revision_0515.py
The last line is 0515 PY TESTS PASS or 0515 PY TESTS FAIL.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parents[2]
REVISION_PY = SKILLS_DIR / "personal-md-to-html" / "revision" / "revision.py"
OWNER_PAGE = SKILLS_DIR / "personal-md-to-html" / "evals" / "revision" / "fixtures" / "owner-page.html"


def inject(source, out):
    run = subprocess.run([sys.executable, str(REVISION_PY), "inject", str(source), "--out", str(out)],
                         capture_output=True, text=True, encoding="utf-8")
    return run.returncode, (run.stdout + run.stderr).strip()


class Inject0515Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def test_page_id_follows_out(self):
        source = self.dir / "page-v2.html"
        source.write_text(OWNER_PAGE.read_text(encoding="utf-8"), encoding="utf-8")
        out = self.dir / "page-v3.html"
        code, text = inject(source, out)
        self.assertEqual(code, 0, text)
        doc = re.search(r'data-rev-doc="([^"]+)"', out.read_text(encoding="utf-8")).group(1)
        self.assertTrue(doc.startswith("page-v3-"), "data-rev-doc is %s; Save revisions names the file after it, so it must follow --out" % doc)

    def test_sections_get_pin_ids(self):
        out = self.dir / "owner.html"
        code, text = inject(OWNER_PAGE, out)
        self.assertEqual(code, 0, text)
        page = out.read_text(encoding="utf-8")
        for sec in ("alpha", "beta"):
            self.assertTrue(re.search(r'<section id="%s"[^>]*data-rev-id="%s-sec-1"' % (sec, sec), page),
                            "section %s has no section pin id, so Pin whole section cannot survive a reload or rebuild" % sec)


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=1).result
    ok = result.wasSuccessful()
    print("0515 PY TESTS PASS" if ok else "0515 PY TESTS FAIL")
    sys.exit(0 if ok else 1)
