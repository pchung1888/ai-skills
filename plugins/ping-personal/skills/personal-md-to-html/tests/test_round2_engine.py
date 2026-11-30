"""Tests for the round 2 engine: eight new shapes, the `think` learning article, `--look`, ask.js.

Run: python -m pytest plugins/ping-personal/skills/personal-md-to-html/tests/test_round2_engine.py -q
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

EXAMPLES = json.loads((SKILL / "styles" / "v2" / "examples.json").read_text(encoding="ascii"))
NEW = ("fork", "cycle", "shared-base", "big-number", "two-routes", "venn", "quadrant", "nested", "converge")
THINK = {"key": "A key sentence.", "shape": "The drawing says it.", "predict": {"q": "What first?", "reveal": "This first."},
         "breaks": {"q": "Breaks?", "a": "Nothing."}, "whynot": {"q": "Why not?", "a": "Costs more."},
         "myth": {"wrong": "Wrong belief.", "right": "Right belief."}, "check": [{"q": "Check q?", "a": "Check a."}]}
# Round 4: predict and check render only in the Pop quiz, and the ask box only in the review artifact.
CONTRACT = ("vv-page", "vv-hero", "vv-kicker", "vv-dek", "vv-toc", "vv-sec", "vv-learn", "vv-num", "vv-key",
            "vv-fig", "vv-idea", "vv-myth", "vv-wrong", "vv-right", "vv-probe", "vv-breaks", "vv-whynot")


def md_for(name, think=True):
    block = json.dumps({"type": name, **EXAMPLES[name]})
    out = f"# Page\n\nThe dek sentence.\n\n## Part\n\nAn idea paragraph.\n\n```vv\n{block}\n```\n"
    return out + (f"\n```think\n{json.dumps(THINK)}\n```\n" if think else "")


def svg_of(page, name):
    return re.search(rf'<figure[^>]*id="i\d+-{name}-\d".*?(<svg.*?</svg>)', page, re.S).group(1)


def cli(*args):
    return subprocess.run([sys.executable, str(SKILL / "md-to-html.py"), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", stdin=subprocess.DEVNULL)


class NewShapes(unittest.TestCase):
    def test_every_new_type_has_an_example_and_renders_well_formed_svg(self):
        for name in NEW:
            with self.subTest(type=name):
                self.assertIn(name, EXAMPLES)
                self.assertIn(name, shapes.DRAW)
                xml.dom.minidom.parseString(svg_of(render.render_page(md_for(name, False)), name))

    def test_fork_has_a_diamond_a_path_per_branch_and_a_wide_shared_box(self):
        svg = svg_of(render.render_page(md_for("fork", False)), "fork")
        self.assertEqual(svg.count("<polygon"), 1)
        self.assertEqual(svg.count('class="ln" d="M'), len(EXAMPLES["fork"]["branches"]))
        for when in ("yes, small", "no, large"):
            self.assertIn(when, svg)
        self.assertIn('width="720.0"', svg)

    def test_cycle_closes_the_ring_and_has_an_exit(self):
        stages = EXAMPLES["cycle"]["stages"]
        svg = svg_of(render.render_page(md_for("cycle", False)), "cycle")
        self.assertEqual(len(re.findall(r'<g class="it[^"]*lp"', svg)), len(stages))  # n arrows, last back to first
        self.assertEqual(len(re.findall(r" A\d+ \d+ 0 0 1 ", svg)), len(stages))
        self.assertIn(EXAMPLES["cycle"]["center"], svg)
        self.assertEqual(len(re.findall(r'<g class="it focal lk"', svg)), 1)

    def test_shared_base_slab_spans_every_column(self):
        svg = svg_of(render.render_page(md_for("shared-base", False)), "shared-base")
        slab = re.search(r'<g class="it focal bs".*?<rect class="bx" x="([\d.]+)" y="[\d.]+" width="([\d.]+)"', svg, re.S)
        self.assertEqual((float(slab.group(1)), float(slab.group(2))), (20.0, 720.0))
        self.assertIn("url(#vvh", svg)  # hatch for the old column

    def test_big_number_uses_a_large_numeral(self):
        svg = svg_of(render.render_page(md_for("big-number", False)), "big-number")
        self.assertIn('<text class="big num"', svg)
        self.assertIn("class=\"bigc num\"", svg)
        self.assertIn("Source: ", svg)
        self.assertRegex((SKILL / "styles/v2/common.css").read_text(encoding="ascii"), r"\.big \{[^}]*96px")

    def test_two_routes_has_a_long_chain_and_a_short_line(self):
        data = EXAMPLES["two-routes"]
        svg = svg_of(render.render_page(md_for("two-routes", False)), "two-routes")
        self.assertEqual(svg.count('r="6"'), len(data["long"]["stops"]))
        self.assertEqual(svg.count('r="7"'), len(data["short"]["stops"]))

    def test_venn_quadrant_and_nested_draw_their_structure(self):
        venn = svg_of(render.render_page(md_for("venn", False)), "venn")
        self.assertEqual(venn.count('class="vn vn'), 2)
        self.assertIn("clip-path", venn)
        quad = svg_of(render.render_page(md_for("quadrant", False)), "quadrant")
        self.assertEqual(quad.count('r="7"'), len(EXAMPLES["quadrant"]["points"]))
        nest = svg_of(render.render_page(md_for("nested", False)), "nested")
        self.assertEqual(nest.count('class="bx"'), len(EXAMPLES["nested"]["rings"]))

    def test_quadrant_labels_do_not_overlap(self):
        close = {"x": {"label": "X"}, "y": {"label": "Y"}, "points": [{"label": f"P{k}", "x": 50 + k, "y": 50} for k in range(4)]}
        svg, _ = shapes.draw("quadrant", close, 1)
        xml.dom.minidom.parseString(svg)
        ys = [float(m) for m in re.findall(r'<text class="ot hl" x="[\d.]+" y="([\d.]+)"', svg)]
        self.assertEqual(len(set(round(y) for y in ys)), 4, ys)

    def test_text_keeps_room_inside_every_box(self):
        for w in (130, 220, 700):
            self.assertGreaterEqual(shapes._need("one", w), 16 + 2 * shapes.PAD)
        self.assertGreater(shapes._need("word " * 30, 120), shapes._need("word", 120))

    def test_a_bad_branch_count_is_refused(self):
        with self.assertRaises(ValueError):
            shapes.draw("fork", {"question": "q", "input": "i", "branches": [{"label": "a", "result": "b"}]}, 1)


class Round2Fixes(unittest.TestCase):
    def test_converge_has_one_inward_arrow_per_force_and_nothing_between_forces(self):
        data = EXAMPLES["converge"]
        svg = svg_of(render.render_page(md_for("converge", False)), "converge")
        self.assertEqual(svg.count('class="hd"'), len(data["forces"]))  # one arrowhead each, all at the center
        self.assertEqual(svg.count("<line"), len(data["forces"]))
        self.assertEqual(len(re.findall(r'<g class="it focal"', svg)), 1)  # only the center is accented
        self.assertIn(data["center"], svg)

    def test_converge_needs_three_to_five_forces(self):
        with self.assertRaises(ValueError):
            shapes.draw("converge", {"center": "c", "forces": ["a", "b"]}, 1)

    def test_fork_with_no_live_branch_accents_none(self):
        data = {"question": "Go?", "input": "i", "branches": [{"label": "a", "when": "x", "result": "r"}, {"label": "b", "when": "y", "result": "r"}]}
        svg, _ = shapes.draw("fork", data, 1)
        self.assertNotIn("it focal", svg)

    def test_fork_diamond_is_sized_to_the_question(self):
        base = {"input": "i", "branches": [{"label": "a", "when": "x", "result": "r"}, {"label": "b", "when": "y", "result": "r"}]}

        def height(question):
            svg, _ = shapes.draw("fork", {**base, "question": question}, 1)
            pts = re.search(r'<polygon class="bx" points="([^"]+)"', svg).group(1).split()
            ys = [float(p.split(",")[1]) for p in pts]
            return max(ys) - min(ys)

        self.assertLess(height("Go?"), height("A much longer question that needs several lines of text to say?"))
        self.assertLess(height("Go?"), 120)

    def test_live_arrowhead_is_bigger_than_the_others(self):
        svg = svg_of(render.render_page(md_for("fork", False)), "fork")
        live = re.search(r'<g class="it focal lk br".*?</g>', svg, re.S).group(0)
        other = re.search(r'<g class="it lk br".*?</g>', svg, re.S).group(0)

        def reach(group):  # distance from the arrowhead tip to its far corner
            nums = [float(n) for n in re.findall(r"-?[\d.]+", re.search(r'class="hd" d="([^"]+)"', group).group(1))]
            return abs(nums[1] - nums[3])

        self.assertGreater(reach(live), reach(other))

    def test_cycle_without_exit_draws_no_exit_and_no_focal_stage(self):
        svg, _ = shapes.draw("cycle", {"stages": ["a", "b", "c"], "center": "mid"}, 1)
        self.assertNotIn("it focal", svg)
        xml.dom.minidom.parseString(svg)

    def test_layered_layer_can_carry_text_note_and_parts_together(self):
        data = {"layers": [{"name": "Top", "text": "always first"},
                           {"name": "Work", "note": "not sized", "text": "in downtime", "parts": ["Dev", "QA lead"], "focal": True}]}
        svg, _ = shapes.draw("layered-architecture", data, 1)
        for word in ("always", "not", "downtime", "Dev", "QA"):
            self.assertIn(word, svg)
        self.assertEqual(svg.count('class="bx" x="210.0"') + svg.count('class="bx" x="4'), 2)  # the two part boxes sit inside the bar

    def test_quadrant_names_and_leader_lines(self):
        data = {**EXAMPLES["quadrant"], "points": [{"label": f"P{k}", "x": 50, "y": 50} for k in range(3)]}
        svg, _ = shapes.draw("quadrant", data, 1)
        for name in EXAMPLES["quadrant"]["names"]:
            self.assertIn(name, svg)
        self.assertGreaterEqual(svg.count('<line class="ln"'), 1)  # a moved label gets a leader to its dot

    def test_learning_page_has_no_debug_caption_unless_the_block_has_a_caption(self):
        page = render.render_page(md_for("fork"))
        self.assertNotIn("figcaption", page.split("</style>")[-1])
        self.assertIn('id="i1-fork-3"', page)
        block = json.dumps({"type": "fork", **EXAMPLES["fork"], "caption": "A caption."})
        page = render.render_page(f"# P\n\nIdea.\n\n```vv\n{block}\n```\n\n```think\n{json.dumps(THINK)}\n```\n")
        self.assertIn("<figcaption>A caption.</figcaption>", page)
        self.assertIn("figcaption", render.render_page(md_for("fork", False)))  # option sheets keep theirs

    def test_a_second_vv_block_is_drawn_smaller_below_the_main_figure(self):
        one, two = (json.dumps({"type": n, **EXAMPLES[n]}) for n in ("cycle", "converge"))
        page = render.render_page(f"# P\n\nIdea.\n\n```vv\n{one}\n```\n\n```vv\n{two}\n```\n\n```think\n{json.dumps(THINK)}\n```\n")
        body = page.split("</style>")[-1]
        self.assertLess(body.index('id="i1-cycle-3"'), body.index("vv-alt"))
        self.assertRegex(body, r'class="vv-fig vv-alt[^"]*" id="i1-converge-3"')
        self.assertIn("Another way to draw it", body)

    def test_a_layered_block_with_text_stays_flat_on_a_learning_page(self):
        block = json.dumps({"type": "layered-architecture", "layers": [{"name": "A", "text": "t"}]})
        page = render.render_page(f"# P\n\nIdea.\n\n```vv\n{block}\n```\n\n```think\n{json.dumps(THINK)}\n```\n")
        self.assertIn('id="i1-layered-architecture-3"', page)

    def test_learn_css_breaks_out_on_wide_screens_scrolls_on_phones_and_strengthens_lines(self):
        css = (SKILL / "styles" / "v2" / "learn.css").read_text(encoding="ascii")
        self.assertRegex(css, r"min-width: 1000px\) \{[^}]*width: 960px")
        self.assertRegex(css, r"max-width: 699px\) \{[^}]*overflow-x: auto")
        self.assertIn("min-width: 760px", css)
        self.assertIn("Swipe to see the whole diagram", css)
        self.assertIn("--vv-stroke-soft", css)


class ThinkPage(unittest.TestCase):
    def test_a_think_block_renders_every_contract_class(self):
        page = render.render_page(md_for("fork"), kicker="Kicker", look="paper")
        for cls in CONTRACT:
            self.assertIn(cls, page, cls)
        self.assertIn('class="vv-page look-paper"', page)
        self.assertIn('id="idea-1"', page)
        self.assertIn('data-type="fork"', page)
        self.assertNotIn('<form class="vv-ask"', page)  # round 4: the review artifact adds the ask box, not the page
        self.assertIn('href="#idea-1">1. A key sentence.', page)  # round 4: nothing is hidden, so the TOC lists the key
        self.assertNotIn('class="vv-cand"', page)  # no option sheet

    def test_figure_is_style_3_when_the_type_has_no_bold_look_and_style_4_when_it_does(self):
        self.assertIn('id="i1-fork-3"', render.render_page(md_for("fork")))
        block = json.dumps({"type": "staircase", **EXAMPLES["staircase"]})
        page = render.render_page(f"# P\n\nIdea.\n\n```vv\n{block}\n```\n\n```think\n{json.dumps(THINK)}\n```\n")
        self.assertIn('id="i1-staircase-4"', page)

    def test_a_pin_picks_the_figure(self):
        block = json.dumps({"type": "staircase", **EXAMPLES["staircase"]})
        page = render.render_page(f"# P\n\nIdea.\n\n```vv\n{block}\n```\n\n```think\n{json.dumps(THINK)}\n```\n", pins=["i1-staircase-2"])
        self.assertIn('id="i1-staircase-2"', page)

    def test_no_rendered_page_carries_the_ask_script(self):
        # Round 4: the review artifact (round2/build_artifact.py) inlines ask.js with its own ask boxes.
        self.assertNotIn("vvSaveAsk", render.render_page(md_for("fork")))
        self.assertNotIn("vvSaveAsk", render.render_page(md_for("fork", False)))

    def test_an_incomplete_think_block_stops_the_build(self):
        bad = md_for("fork", False) + '\n```think\n{"key": "only a key"}\n```\n'
        with self.assertRaises(SystemExit) as caught:
            render.render_page(bad)
        self.assertIn("shape", str(caught.exception))

    def test_a_page_with_no_think_block_is_the_option_sheet(self):
        page = render.render_page(md_for("fork", False))
        self.assertIn('class="vv-cand"', page)
        self.assertNotIn("vv-learn", page.split("</style>")[-1])
        self.assertIn("<body>", page)


class LookFlag(unittest.TestCase):
    def test_look_adds_the_body_class_and_a_missing_file_is_not_an_error(self):
        page = render.render_page(md_for("fork", False), look="no-such-look")
        self.assertIn('<body class="look-no-such-look">', page)
        self.assertNotIn('id="vv-look"', page)

    def test_look_css_is_inlined_after_common_css(self):
        looks = SKILL / "styles" / "v2" / "looks"
        made = not looks.exists()
        looks.mkdir(exist_ok=True)
        path = looks / "zz-test.css"
        path.write_text(".zz-marker { color: red; }\n", encoding="ascii")
        try:
            for think in (True, False):
                page = render.render_page(md_for("fork", think), look="zz-test")
                self.assertIn(".zz-marker", page)
                self.assertLess(page.index('id="vv-v2"'), page.index(".zz-marker"))
        finally:
            path.unlink()
            if made:
                looks.rmdir()

    def test_cli_look_needs_style_v2_and_a_safe_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.md"
            src.write_text(md_for("fork"), encoding="utf-8")
            self.assertEqual(cli(src, "--look", "paper", "--out", Path(tmp) / "a.html").returncode, 2)
            ok = cli(src, "--style", "v2", "--look", "paper", "--out", Path(tmp) / "b.html")
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertIn('class="vv-page look-paper"', (Path(tmp) / "b.html").read_text(encoding="utf-8"))
            self.assertNotEqual(cli(src, "--style", "v2", "--look", "../x", "--out", Path(tmp) / "c.html").returncode, 0)

    def test_default_output_has_no_v2_markup_and_matches_the_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.md"
            src.write_text("# T\n\nPlain paragraph.\n", encoding="utf-8")
            out = Path(tmp) / "a.html"
            self.assertEqual(cli(src, "--out", out).returncode, 0)
            self.assertNotIn("vv-", out.read_text(encoding="utf-8"))
            base = SKILL.parents[3] / "docs" / "visual-variety" / "baseline" / "code.html"
            example = SKILL / "examples" / "code.md"
            if not (base.is_file() and example.is_file()):
                self.skipTest(f"baseline or example missing ({base}); the byte compare did not run")
            self.assertEqual(cli(example, "--out", out).returncode, 0)
            self.assertEqual(out.read_bytes(), base.read_bytes())


if __name__ == "__main__":
    unittest.main()
