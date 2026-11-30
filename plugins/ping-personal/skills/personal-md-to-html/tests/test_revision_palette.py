"""Tests that `revision.py extract` keeps a pin's rev:color value in the ledger.

Usage: python test_revision_palette.py
A palette key such as pink and an old free hex such as #00aa55 must both come out of extract unchanged;
mapping an old hex to a palette color happens in the browser (revision.js), not here.
The last line is PALETTE PY TESTS PASS or PALETTE PY TESTS FAIL.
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
PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Tea Notes</title></head><body>
<section id="brew"><h2>Brewing</h2><p>Use water just off the boil.</p><p>Steep for three minutes.</p></section>
</body></html>
"""


def run_revision(*args):
    run = subprocess.run([sys.executable, str(REVISION_PY), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return run.returncode, (run.stdout + run.stderr).strip()


class PaletteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def extract_colors(self, colors):
        source = self.dir / "page.html"
        source.write_text(PAGE, encoding="utf-8")
        built = self.dir / "built.html"
        code, out = run_revision("inject", source, "--out", built)
        self.assertEqual(code, 0, out)
        html = built.read_text(encoding="utf-8")
        doc = re.search(r'data-rev-doc="([^"]+)"', html).group(1)
        target = re.findall(r'data-rev-id="([^"]*-p-1)"', html)[0]
        items = []
        for number, color in enumerate(colors, 1):
            note = {
                "id": "urn:rev:pin-%d" % number, "type": "Annotation", "motivation": "editing",
                "created": "2026-01-01T00:00:00.000Z", "modified": "2026-01-01T00:00:00.000Z",
                "body": {"type": "TextualBody", "format": "text/plain", "purpose": "editing", "value": "Note %d" % number},
                "target": {"source": "urn:rev:" + doc, "selector": [
                    {"type": "CssSelector", "value": '[data-rev-id="%s"]' % target},
                    {"type": "TextQuoteSelector", "exact": "water", "prefix": "", "suffix": ""}]},
                "rev:kind": "p", "rev:section": "brew", "rev:intent": "edit", "rev:state": "hidden", "rev:status": "new",
                "rev:keep": False, "rev:n": number,
            }
            if color is not None:
                note["rev:color"] = color
            items.append(note)
        page = {"@context": "http://www.w3.org/ns/anno.jsonld", "type": "AnnotationPage", "rev:doc": doc, "items": items}
        block = '<script type="application/ld+json" id="rev-annotations">' + json.dumps(page).replace("<", "\\u003c") + "</script>\n"
        at = html.rindex("</body>")
        saved = self.dir / "saved.html"
        saved.write_text(html[:at] + block + html[at:], encoding="utf-8")
        ledger = self.dir / "pins.json"
        code, out = run_revision("extract", saved, "--out", ledger)
        self.assertEqual(code, 0, out)
        return [row["color"] for row in json.loads(ledger.read_text(encoding="utf-8"))]

    def test_palette_key_and_old_hex_survive_extract(self):
        self.assertEqual(self.extract_colors(["pink", "#00aa55", None]), ["pink", "#00aa55", ""])


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=0).result
    print("PALETTE PY TESTS PASS" if result.wasSuccessful() else "PALETTE PY TESTS FAIL")
    sys.exit(0 if result.wasSuccessful() else 1)
