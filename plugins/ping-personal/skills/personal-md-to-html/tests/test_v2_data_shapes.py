"""Tests for v2 data blocks: a fenced `vv` block gives a diagram its structure (task K1).

Contract:
- Every type the picker can name has a drawing function and an example in styles/v2/examples.json.
- A `vv` block after a paragraph is drawn by `shapes.py`: the figure carries the type's own
  `data-template`, well-formed SVG, and the labels from the block (not words cut from the sentence).
- swimlane, comparison-table, layered-architecture and router-map draw their own structure.
- Style 4 (bold) exists for the four types in `shapes.BOLD`, only when a data block is present.
- A block with a missing field stops the build with a message that names the type.

Run: python -m pytest plugins/ping-personal/skills/personal-md-to-html/tests/test_v2_data_shapes.py -q
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL))
from styles.v2 import render, shapes  # noqa: E402
import typepicker  # noqa: E402

EXAMPLES = json.loads((SKILL / "styles" / "v2" / "examples.json").read_text(encoding="ascii"))
SENTENCE = "Zebra quartz paragraph."  # words that must not become diagram labels


def page_for(name, data=None, fence="vv"):
    block = json.dumps({"type": name, **(EXAMPLES[name] if data is None else data)})
    return render.render_page(f"# T\n\n{SENTENCE}\n\n```{fence}\n{block}\n```\n")


def strings(value):
    """Every text label in a data block (not numbers, flags or the image path)."""
    if isinstance(value, dict):
        return [s for k, v in value.items() if k not in ("image", "verdict", "needs", "from", "to") for s in strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in strings(v)]
    return [value] if isinstance(value, str) else []


def figure(page, fid):
    return re.search(rf'<figure[^>]*id="{fid}".*?</figure>', page, re.S).group(0)


class EveryType(unittest.TestCase):
    def test_every_picker_type_has_a_drawing_and_an_example(self):
        picker_types = {t for row in typepicker.RANKED.values() for t in row}
        self.assertLessEqual(picker_types, set(shapes.DRAW))
        # Every drawn shape is now named by the picker. A new shape that is not ranked anywhere fails here.
        self.assertEqual(set(shapes.DRAW) - picker_types, set())
        self.assertEqual(set(shapes.DRAW), set(EXAMPLES))

    def test_each_data_block_is_drawn_as_structure(self):
        for name, data in EXAMPLES.items():
            with self.subTest(type=name):
                page = page_for(name)
                self.assertIn(f'data-type="{name}" data-template="{name}"', page)
                fig = figure(page, f"i1-{name}-1")
                xml.dom.minidom.parseString(re.search(r"<svg.*?</svg>", fig, re.S).group(0))
                words = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fig))
                for label in strings(data):
                    first = label.split()[0]
                    self.assertIn(first, words, f"{name}: label {label!r} is not in the picture")
                self.assertNotIn("Zebra", re.sub(r"<desc.*?</desc>", "", fig), f"{name}: drew the sentence, not the data")

    def test_yaml_block_is_read_when_pyyaml_is_installed(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            self.skipTest("PyYAML is not installed; JSON blocks still work")
        page = render.render_page(f"# T\n\n{SENTENCE}\n\n```vv\ntype: pipeline\nsteps: [Mix, Proof, Bake]\ninput: Flour\n```\n")
        self.assertIn('data-template="pipeline"', page)
        self.assertIn(">Proof<", page)


class NewTemplates(unittest.TestCase):
    def test_swimlane_draws_lanes_steps_gate_and_loop_backs(self):
        fig = figure(page_for("swimlane"), "i1-swimlane-1")
        data = EXAMPLES["swimlane"]
        self.assertEqual(fig.count('class="lh"'), len(data["lanes"]))
        self.assertEqual(len(re.findall(r'<g class="it[^"]*lp"', fig)), len(data["loops"]))
        self.assertEqual(len(re.findall(r'<g class="it focal"', fig)), 1, "one gate step")
        self.assertIn("6. Collects", fig)

    def test_comparison_table_has_a_column_per_option_and_marks_the_recommended_one(self):
        fig = figure(page_for("comparison-table"), "i1-comparison-table-1")
        data = EXAMPLES["comparison-table"]
        self.assertGreaterEqual(len(data["columns"]), 2)
        self.assertEqual(len(re.findall(r'<rect class="bx"', fig)), len(data["columns"]))
        focal = re.search(r'<g class="it focal".*?</g>', fig, re.S).group(0)
        self.assertIn("Bake in-house", focal)
        self.assertIn("Recommended: Bake in-house", fig)

    def test_layered_architecture_has_a_segment_per_layer_and_release(self):
        fig = figure(page_for("layered-architecture"), "i1-layered-architecture-1")
        data = EXAMPLES["layered-architecture"]
        cells = len(data["layers"]) * len(data["releases"])
        self.assertEqual(len(re.findall(r'class="sg sg-(?:old|mixed|new|same)"', fig)), cells)
        self.assertIn("Year 4", fig)

    def test_router_map_has_source_switch_and_a_box_per_branch(self):
        fig = figure(page_for("router-map"), "i1-router-map-1")
        self.assertEqual(len(re.findall(r'<g class="it[^"]*br"', fig)), 2)
        for label in ("A customer", "Counter clerk", "Shelf", "Bakery", "a custom cake"):
            self.assertIn(label, fig)


class BoldStyles(unittest.TestCase):
    KINDS = {"layered-architecture": "iso-stack", "router-map": "sankey", "staircase": "climber", "swimlane": "run"}

    def test_the_four_bold_styles_are_offered_as_style_4(self):
        self.assertEqual(set(shapes.BOLD), set(self.KINDS))
        for name, kind in self.KINDS.items():
            with self.subTest(type=name):
                page = page_for(name)
                fig = figure(page, f"i1-{name}-4")
                self.assertIn(f'data-bold="{kind}"', fig)
                xml.dom.minidom.parseString(re.search(r"<svg.*?</svg>", fig, re.S).group(0))
                self.assertIn("<script>", page)

    def test_bold_controls_are_real_buttons(self):
        self.assertIn('<button type="button" data-k="1" aria-pressed="true">a custom cake</button>', page_for("router-map"))
        self.assertIn('data-go="1">Next</button>', page_for("staircase"))
        run = page_for("swimlane")
        self.assertIn('data-run="0" aria-pressed="false">wrong text: bake again</button>', run)
        self.assertIn('data-act="play">Play</button>', run)

    def test_no_data_block_means_no_style_4_and_no_script(self):
        page = render.render_page("# T\n\nA writer, an editor and a reviewer pass a draft back and forth until it is approved.\n")
        self.assertNotIn('class="vv-fig vv-s4"', page)
        self.assertNotIn("<script>", page)
        self.assertNotIn('id="i1-swimlane-4"', page)

    def test_types_without_a_bold_look_stop_at_style_3(self):
        self.assertNotIn('id="i1-timeline-4"', page_for("timeline"))

    def test_page_reacts_to_dark_mode_and_reduced_motion(self):
        page = page_for("swimlane")
        self.assertIn("prefers-color-scheme: dark", page)
        self.assertIn("prefers-reduced-motion: reduce", page)
        self.assertIn("prefers-reduced-motion", (SKILL / "styles" / "v2" / "bold.js").read_text(encoding="ascii"))


class PinsAndErrors(unittest.TestCase):
    def test_cli_pin_of_style_4_shows_only_the_bold_figure(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, pins, out = Path(tmp) / "p.md", Path(tmp) / "pins.json", Path(tmp) / "p.html"
            block = json.dumps({"type": "staircase", **EXAMPLES["staircase"]})
            src.write_text(f"# T\n\n{SENTENCE}\n\n```vv\n{block}\n```\n", encoding="utf-8")
            pins.write_text('{"pins": ["i1-staircase-4"]}', encoding="utf-8")
            proc = subprocess.run([sys.executable, str(SKILL / "md-to-html.py"), str(src), "--style", "v2", "--pins", str(pins), "--out", str(out)],
                                  capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            page = out.read_text(encoding="utf-8")
            self.assertIn('data-shape="pinned-1"', page)
            self.assertIn('id="i1-staircase-4" data-style="4" data-bold="climber"', page)

    def test_bold_pin_without_a_data_block_falls_back_to_style_3(self):
        page = render.render_page("# T\n\nFirst one oven, then two ovens, then a van.\n", pins=["i1-staircase-4"])
        self.assertIn('id="i1-staircase-3"', page)
        self.assertNotIn('class="vv-fig vv-s4"', page)

    def test_missing_field_stops_the_build_and_names_the_type(self):
        with self.assertRaises(SystemExit) as caught:
            page_for("swimlane", {"lanes": ["Counter"]})
        self.assertIn("swimlane", str(caught.exception))

    def test_vv_block_without_a_known_type_stops_the_build(self):
        with self.assertRaises(SystemExit):
            render.render_page("# T\n\nText.\n\n```vv\n{\"type\": \"pie\"}\n```\n")

    def test_ordinary_code_fences_are_still_ignored(self):
        page = render.render_page("# T\n\nA request sends to a cache.\n\n```json\n{\"a\": 1}\n```\n\n```python\nprint(1)\n```\n")
        self.assertEqual(page.count('class="vv-idea"'), 1)
        self.assertNotIn("print(1)", page)


if __name__ == "__main__":
    unittest.main()
