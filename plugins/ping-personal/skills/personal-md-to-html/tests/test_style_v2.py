"""Tests for `md-to-html.py --style v2` and the `typepicker` module (task B1, written RED first).

Contract the build (task B2) must meet:
- `--style v2` is accepted; the default output stays byte-identical to docs/visual-variety/baseline.
- A v2 page carries the shared token layer (`--vv-bg`, `--vv-ink`, `--vv-accent` ... custom properties).
- `typepicker.pick(idea: str) -> list[str]` returns 2 or 3 different catalog type names.
- An option sheet (`--style v2` on a md file holding one idea) renders every candidate as an element
  with `data-type="<name>"`.

Run: python -m unittest discover -s plugins/ping-personal/skills/personal-md-to-html/tests
"""
import importlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
REPO = SKILL.parents[3]
BASELINE = REPO / "docs" / "visual-variety" / "baseline"
sys.path.insert(0, str(SKILL))

# Neutral sample ideas, one per content kind in catalog.md (process, comparison, story, system,
# decision, numbers over time, debugging trail, learning path).
IDEAS = {
    "process": "A writer, an editor and a legal reviewer pass a draft back and forth until it is approved.",
    "comparison": "Plan A versus plan B, set side by side on price and speed, instead of a single plan.",
    "story": "Maria ran the bakery alone. Then she hired a helper, and it turned out the mornings got calmer.",
    "system": "A request sends to a cache, which depends on a service, which depends on a database.",
    "decision": "Should we move the shop online or open a second store? Go or no go depends on cost.",
    "numbers": "Orders per month grew from 120 in January to 310 in December, a 158 percent rise.",
    "debugging": "The nightly job failed. We ruled out disk and network. The root cause was a file lock.",
    "learning": "A new cook must first learn knife skills, then sauces, then plating, in that order.",
}


def run_cli(args):
    return subprocess.run(
        [sys.executable, str(SKILL / "md-to-html.py"), *map(str, args)],
        capture_output=True, text=True, encoding="utf-8",
    )


def render_v2(md_text, tmp, name="idea"):
    src = Path(tmp) / f"{name}.md"
    src.write_text(md_text, encoding="utf-8")
    out = Path(tmp) / f"{name}.html"
    proc = run_cli([src, "--style", "v2", "--out", out])
    return proc, out


class StyleFlag(unittest.TestCase):
    def test_style_v2_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = render_v2("# Title\n\n" + IDEAS["process"] + "\n", tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out.is_file())

    def test_v2_page_carries_shared_token_layer(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc, out = render_v2("# Title\n\n" + IDEAS["system"] + "\n", tmp)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            page = out.read_text(encoding="utf-8")
            for token in ("--vv-bg:", "--vv-surface:", "--vv-ink:", "--vv-muted:", "--vv-line:", "--vv-accent:"):
                self.assertIn(token, page)


class DefaultUnchanged(unittest.TestCase):
    """No flag: output equals the baseline captured before any v2 change (no masking needed)."""

    def test_default_output_matches_baseline(self):
        if not BASELINE.is_dir():
            self.skipTest("baseline folder is local only (gitignored) and absent here")
        names = sorted(p.stem for p in (SKILL / "examples").glob("*.md") if (BASELINE / f"{p.stem}.html").is_file())
        self.assertGreaterEqual(len(names), 10, "baseline inputs missing")
        with tempfile.TemporaryDirectory() as tmp:
            for stem in names:
                out = Path(tmp) / f"{stem}.html"
                proc = run_cli([SKILL / "examples" / f"{stem}.md", "--out", out])
                self.assertEqual(proc.returncode, 0, f"{stem}: {proc.stderr}")
                self.assertEqual(out.read_bytes(), (BASELINE / f"{stem}.html").read_bytes(), stem)


class TypePicker(unittest.TestCase):
    def pick(self, idea):
        typepicker = importlib.import_module("typepicker")
        return typepicker.pick(idea)

    def test_each_content_kind_gets_2_or_3_different_candidates(self):
        for kind, idea in IDEAS.items():
            got = self.pick(idea)
            self.assertIn(len(got), (2, 3), f"{kind}: {got}")
            self.assertEqual(len(set(got)), len(got), f"{kind}: duplicate candidate {got}")
            self.assertTrue(all(isinstance(n, str) and n for n in got), kind)

    def test_content_kinds_do_not_all_get_the_same_first_type(self):
        firsts = {self.pick(idea)[0] for idea in IDEAS.values()}
        self.assertGreaterEqual(len(firsts), 5, firsts)

    def test_debugging_idea_ranks_debugging_trail_first(self):
        self.assertEqual(self.pick(IDEAS["debugging"])[0], "debugging-trail")


class OptionSheet(unittest.TestCase):
    def test_option_sheet_renders_every_candidate(self):
        typepicker = importlib.import_module("typepicker")
        for kind in ("process", "comparison", "debugging"):
            idea = IDEAS[kind]
            candidates = typepicker.pick(idea)
            with tempfile.TemporaryDirectory() as tmp:
                proc, out = render_v2("# Title\n\n" + idea + "\n", tmp, name=kind)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                page = out.read_text(encoding="utf-8")
                for name in candidates:
                    self.assertIn(f'data-type="{name}"', page, f"{kind}: candidate {name} not rendered")


if __name__ == "__main__":
    unittest.main()
