"""Tests for 0.51.8: the one-file revision kit page and its skill text.

Usage: python test_revision_kit.py
The last line is KIT PY TESTS PASS or KIT PY TESTS FAIL.
"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
REVISION_DIR = SKILL_DIR / "revision"
BUILD_KIT = REVISION_DIR / "build_kit.py"
KIT = REVISION_DIR / "revision-kit.html"
SKILL_MD = SKILL_DIR / "SKILL.md"
KIT_WORDS = ["revision-kit.html", "build_kit.py", "extract", "--carry-ids-from"]
KIT_SIZE_LIMIT = 20000

sys.path.insert(0, str(REVISION_DIR))
import revision  # noqa: E402


def unix(text):
    return text.replace("\r\n", "\n")


def kit_text():
    if not KIT.exists():
        raise AssertionError("%s does not exist" % KIT)
    return unix(KIT.read_bytes().decode("utf-8"))


def split_runtime(text):
    """Return (css block, js block, rest of the kit without those two blocks)."""
    css = re.search(r'<style data-rev="css">.*?</style>\n?', text, re.S)
    js = re.search(r'<script data-rev="js">.*?</script>\n?', text, re.S)
    if not css or not js:
        raise AssertionError("kit lacks the css block or the js block")
    rest = text.replace(css.group(0), "").replace(js.group(0), "")
    return css.group(0), js.group(0), rest


class KitTests(unittest.TestCase):
    def test_build_kit_check_says_kit_ok(self):
        if not BUILD_KIT.exists():
            self.fail("%s does not exist" % BUILD_KIT)
        run = subprocess.run([sys.executable, str(BUILD_KIT), "--check"], capture_output=True, text=True,
                             encoding="utf-8")
        out = run.stdout + run.stderr
        self.assertEqual(run.returncode, 0, out)
        self.assertIn("KIT OK", out)

    def test_runtime_blocks_equal_revision_runtime(self):
        css, js, _ = split_runtime(kit_text())
        want_css, _snap, want_js, _notes = revision.runtime_blocks(compact=True)
        self.assertEqual(css, unix(want_css))
        self.assertEqual(js, unix(want_js))

    def test_kit_is_ascii_and_has_no_outside_loads(self):
        raw = KIT.read_bytes() if KIT.exists() else self.fail("%s does not exist" % KIT)
        bad = [b for b in raw if b > 127]
        self.assertEqual(bad, [], "kit has %d bytes above 127" % len(bad))
        _, _, rest = split_runtime(kit_text())
        for token in ("http://", "https://", "src=", "<link"):
            self.assertNotIn(token, rest, "kit outside the runtime blocks holds %s" % token)

    def test_kit_without_runtime_is_small(self):
        _, _, rest = split_runtime(kit_text())
        size = len(rest.encode("utf-8"))
        self.assertLess(size, KIT_SIZE_LIMIT, "kit minus runtime is %d bytes" % size)


def kit_section(path):
    text = Path(path).read_text(encoding="utf-8")
    heads = list(re.finditer(r"^#{1,6} .*$", text, re.M))
    for i, head in enumerate(heads):
        if "kit" in head.group(0).lower():
            end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
            return text[head.start():end]
    return ""


class PackTests(unittest.TestCase):
    """Compact mode: the css block is empty and the js block is a loader carrying gzip + base64 of both files."""

    def setUp(self):
        self.css_text = (REVISION_DIR / "revision.css").read_text(encoding="utf-8")
        self.js_text = (REVISION_DIR / "revision.js").read_text(encoding="utf-8")

    def test_compact_blocks_unpack_to_the_runtime_files(self):
        css, snap, js, notes = revision.runtime_blocks(compact=True)
        self.assertEqual(notes, [])
        self.assertEqual(css, '<style data-rev="css"></style>\n')
        self.assertEqual(snap, revision.SNAP_SCRIPT + "\n")
        self.assertTrue(js.startswith('<script data-rev="js">') and js.endswith("</script>\n"))
        self.assertNotIn('setAttribute("role", "dialog")', js, "compact js block still holds readable code")
        self.assertEqual(revision.unpack(js), {"css": self.css_text.rstrip("\n"), "js": self.js_text.rstrip("\n")})

    def test_compact_block_is_ascii_stable_and_small(self):
        _, _, js_a, _ = revision.runtime_blocks(compact=True)
        _, _, js_b, _ = revision.runtime_blocks(compact=True)
        self.assertEqual(js_a, js_b, "two builds differ, so build_kit.py --check would flap")
        js_a.encode("ascii")
        self.assertNotIn("</", js_a[len('<script data-rev="js">'):-len("</script>\n")])
        readable = sum(len(b) for b in revision.runtime_blocks()[:3:2])
        self.assertLess(len(js_a), readable * 0.45, "compact %d bytes vs readable %d" % (len(js_a), readable))

    def test_readable_is_still_the_default(self):
        css, _, js, _ = revision.runtime_blocks()
        self.assertIn(self.css_text.rstrip("\n"), css)
        self.assertIn('setAttribute("role", "dialog")', js)

    def test_inject_compact_writes_a_packed_page_with_the_same_text(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "p.html"
            src.write_text("<!DOCTYPE html><html><head><title>t</title></head><body><h1>Hi</h1><p>One.</p></body></html>", encoding="utf-8")
            run = subprocess.run([sys.executable, str(REVISION_DIR / "revision.py"), "inject", str(src), "--out", str(Path(tmp) / "o.html"), "--compact"],
                                 capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            out = (Path(tmp) / "o.html").read_text(encoding="utf-8")
            self.assertIn('<style data-rev="css"></style>', out)
            self.assertEqual(revision.unpack(out)["js"], self.js_text.rstrip("\n"))
            again = subprocess.run([sys.executable, str(REVISION_DIR / "revision.py"), "inject", str(Path(tmp) / "o.html"), "--out", str(Path(tmp) / "o2.html")],
                                   capture_output=True, text=True, encoding="utf-8")
            self.assertIn("0 ids added", again.stdout)
            self.assertNotIn(revision.PACK_MARK, (Path(tmp) / "o2.html").read_text(encoding="utf-8"), "re-inject kept the old packed block")

    def test_kit_carries_the_packed_runtime(self):
        self.assertIn(revision.PACK_MARK, kit_text())
        self.assertEqual(revision.unpack(kit_text())["js"], self.js_text.rstrip("\n"))


class SkillTextKitTests(unittest.TestCase):
    def test_skill_text_kit(self):
        section = kit_section(SKILL_MD)
        self.assertTrue(section, "SKILL.md has no section whose heading contains kit")
        missing = [w for w in KIT_WORDS if w not in section]
        self.assertEqual(missing, [], "kit section lacks %s" % missing)


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=1).result
    ok = result.wasSuccessful()
    print("KIT PY TESTS PASS" if ok else "KIT PY TESTS FAIL")
    sys.exit(0 if ok else 1)
