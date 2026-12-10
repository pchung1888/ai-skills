"""Tests revision/contrast_check.mjs on two made-up pages: one with white text on a pale box, one readable.
Needs Node with Playwright: set NODE_PATH to a node_modules folder that holds playwright.
Example: NODE_PATH=D:/tools/node_modules python -m pytest tests/test_contrast_check.py -q -s"""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[1] / "revision" / "contrast_check.mjs"
# Global npm node_modules, then the playwright copy inside @playwright/cli.
_NPM_ROOT = subprocess.run("npm root -g", shell=True, capture_output=True, text=True).stdout.strip()
DEFAULT_NODE_PATH = os.pathsep.join([_NPM_ROOT, _NPM_ROOT + "/@playwright/cli/node_modules"])
PAGE = """<!doctype html><html data-theme="light"><head><style>
body{{background:#fff;color:#111}} html[data-theme=dark] body{{background:#111;color:#eee}}
.box{{background:{box};color:{text};padding:8px}}
</style></head><body><p>Plain paragraph text.</p><div class="box">Start here: pick what to read.</div></body></html>"""


class ContrastCheckTests(unittest.TestCase):
    def run_check(self, box, text):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "page.html"
            page.write_text(PAGE.format(box=box, text=text), encoding="ascii")
            env = dict(os.environ)
            env.setdefault("NODE_PATH", DEFAULT_NODE_PATH)
            done = subprocess.run(["node", str(CHECK), str(page)], capture_output=True, text=True, env=env,
                                  stdin=subprocess.DEVNULL)
        last = (done.stdout.strip().splitlines() or [""])[-1]
        if "Playwright not found" in last:
            self.skipTest(last)
        return done.returncode, done.stdout, last

    def test_white_text_on_pale_box_fails_in_both_modes(self):
        code, out, last = self.run_check("#e6f4ea", "#ffffff")
        self.assertEqual(code, 1, out)
        self.assertIn("unreadable (light)", out)
        self.assertIn("unreadable (dark)", out)
        self.assertTrue(last.startswith("CONTRAST FAIL: 2 texts under 3:1"), last)

    def test_readable_box_passes(self):
        code, out, last = self.run_check("#e6f4ea", "#1b4d2b")
        self.assertEqual(code, 0, out)
        self.assertTrue(last.startswith("CONTRAST PASS"), last)


if __name__ == "__main__":
    unittest.main()
