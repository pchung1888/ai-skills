"""Layout checks for the round 2 shapes: no cut text, no text over text, phone layouts, engine-asks fields, predict gating.

Every examples.json entry and every `vv` block in docs/visual-variety/round2/specs/*.md (when that local
folder exists) is drawn wide and narrow, and the estimated text boxes must not overlap or leave the picture.

Run: python -m pytest plugins/ping-personal/skills/personal-md-to-html/tests/test_round2_layout.py -q
"""
import json
import re
import sys
import unittest
import xml.dom.minidom
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from styles.v2 import render, shapes  # noqa: E402
import svgcheck  # noqa: E402

EXAMPLES = json.loads((SKILL / "styles" / "v2" / "examples.json").read_text(encoding="ascii"))
SPECS = SKILL.parents[3] / "docs" / "visual-variety" / "round2" / "specs"
THINK = {"key": "K.", "shape": "S.", "predict": {"q": "Q?", "reveal": "R."}}


def spec_blocks():
    out = []
    for f in sorted(SPECS.glob("*.md")) if SPECS.is_dir() else []:
        md = f.read_text(encoding="utf-8")
        _, sections = render.parse_ideas(md)
        n = 0
        for _, ideas in sections:
            for idea in ideas:
                n += 1
                out += [(f"{f.name}#{n}:{t}", t, d) for t, d in idea.data.items()]
    return out


CASES = [(f"example:{t}", t, d) for t, d in EXAMPLES.items()] + spec_blocks()


def draw(t, d, narrow=False, uid=1):
    return shapes.draw(t, d, uid, "x", narrow=narrow)[0]


class Layout(unittest.TestCase):
    def test_no_text_collisions_cut_labels_or_clashing_boxes_in_any_example_or_spec_block(self):
        bad = []
        for name, t, d in CASES:
            for narrow in (False, True):
                if narrow and t not in shapes.NARROW:
                    continue
                svg = draw(t, d, narrow)
                xml.dom.minidom.parseString(svg)
                bad += [f"{name} {'narrow' if narrow else 'wide'}: {p}" for p in svgcheck.problems(svg)]
        self.assertEqual(bad, [])

    def test_the_checker_itself_finds_overlap_and_ellipsis(self):
        svg = ('<svg viewBox="0 0 100 50"><text class="tx" x="10" y="20" text-anchor="start"><tspan x="10" dy="0">Overlapping words</tspan></text>'
               '<text class="tx" x="12" y="22" text-anchor="start"><tspan x="12" dy="0">Cut off...</tspan></text></svg>')
        kinds = " ".join(svgcheck.problems(svg))
        self.assertIn("overlap", kinds)
        self.assertIn("ellipsis", kinds)
        self.assertIn("outside", kinds)

    def test_the_checker_finds_a_shape_cut_by_the_viewbox(self):
        svg = '<svg viewBox="0 0 100 50"><circle class="vn" cx="90" cy="25" r="20"/><path class="ln" d="M10 10 H110"/><rect class="bx" x="1" y="10" width="20" height="10"/></svg>'
        found = svgcheck.clipped(svg)
        self.assertEqual(len(found), 3, found)
        self.assertEqual(svgcheck.clipped('<svg viewBox="0 0 100 50"><circle cx="50" cy="25" r="20"/></svg>'), [])

    def test_venn_states_keep_both_panels_inside_the_picture(self):
        data = {"sets": [{"label": "Old"}, {"label": "New"}], "overlap": "Same", "states": [{"title": "Fail", "items": [["a"], ["b"]]}, {"title": "Pass", "items": [[], []]}]}
        svg = draw("venn", data)
        right = max(x1 for kind, x0, y0, x1, y1 in svgcheck.shape_bounds(svg) if kind == "circle")
        self.assertLessEqual(right, 760 - svgcheck.MARGIN)
        self.assertEqual(svgcheck.clipped(svg), [])

    def test_wrap_never_cuts_a_label_or_a_word(self):
        self.assertEqual(shapes.wrap("undisturbed " * 4, 60), ["undisturbed"] * 4)
        text = "one two three four five six seven eight nine ten " * 3
        lines = shapes.wrap(text, 80, 13, 1)
        self.assertGreater(len(lines), 3)
        self.assertNotIn("...", "".join(lines))
        self.assertEqual(" ".join(lines).split(), text.split())

    def test_most_types_have_a_phone_layout(self):
        want = {"pipeline", "timeline", "fork", "cycle", "converge", "two-routes", "shared-base", "before-after", "layered-architecture", "nested",
                "matrix", "comparison-table", "decision-tree", "system-map", "venn", "quadrant", "big-number", "chart"}
        self.assertLessEqual(want, set(shapes.NARROW))

    def test_a_phone_drawing_is_320_wide(self):
        for name, t, d in CASES[:30]:
            if t in shapes.NARROW:
                self.assertIn('viewBox="0 0 320 ', draw(t, d, True), name)


class Fields(unittest.TestCase):
    def test_every_spec_block_draws_with_no_unsupported_field(self):
        for name, t, d in CASES:
            self.assertEqual(shapes.unknown_fields(t, d), [], name)

    def test_an_unsupported_field_is_refused_not_dropped(self):
        with self.assertRaises(ValueError) as caught:
            shapes.draw("fork", {**EXAMPLES["fork"], "sparkle": 1}, 1)
        self.assertIn("sparkle", str(caught.exception))

    def test_layered_weight_sets_band_height_and_open_is_dashed_and_thinner(self):
        data = {"layers": [{"name": "Pages", "text": "380", "weight": 380}, {"name": "Procs", "text": "1220", "weight": 1220},
                           {"name": "Later", "text": "unknown", "open": True}]}
        svg = draw("layered-architecture", data)
        heights = [float(h) for h in re.findall(r'<rect class="bx[^"]*" x="200.0" y="[\d.]+" width="540.0" height="([\d.]+)"', svg)]
        self.assertEqual(len(heights), 3)
        self.assertGreater(heights[1] / heights[0], 2.5)
        self.assertLess(heights[2], heights[0])
        self.assertIn('class="bx gh" x="200.0"', svg)

    def test_cycle_entry_arrow_and_no_focal_unless_named(self):
        data = {"stages": [{"label": "a"}, {"label": "b", "note": ""}, {"label": "c"}], "center": "mid", "entry": {"label": "Start here", "note": "once"}}
        svg = draw("cycle", data)
        self.assertIn("Start here", svg)
        self.assertEqual(len(re.findall(r'<g class="it lk"', svg)), 1)  # the entry arrow, drawn once
        self.assertNotIn("it focal", svg)
        self.assertIn("it focal", draw("cycle", {**data, "focal": "b"}))

    def test_nested_door_cuts_the_outer_ring_and_focal_ring_is_accented(self):
        data = {"rings": [{"label": "Outer"}, {"label": "Middle"}, {"label": "Inner"}], "door": {"label": "Every request"}, "focal": "Middle"}
        svg = draw("nested", data)
        self.assertIn('class="cut"', svg)
        self.assertIn("Every request", svg)
        focal = re.search(r'<g class="it focal" style="--i:1">.*?</g>', svg, re.S).group(0)
        self.assertIn("Middle", focal)

    def test_system_map_zones_draw_one_dashed_column_each_and_a_single_part_is_one_block(self):
        data = {"zones": ["Now", "Added"], "parts": [{"name": "Old", "zone": "Now"}, {"name": "A", "zone": "Added"}, {"name": "B", "zone": "Added"}],
                "links": [{"from": "A", "to": "Old", "label": "reads"}], "focal": "Old"}
        svg = draw("system-map", data)
        self.assertEqual(svg.count('class="bx gh"'), 2)
        old = float(re.search(r'<rect class="bx" x="32.0" y="[\d.]+" width="[\d.]+" height="([\d.]+)"', svg).group(1))
        self.assertGreater(old, 100)
        with self.assertRaises(ValueError):
            shapes.draw("system-map", {**data, "parts": [{"name": "Old", "zone": "Nowhere"}]}, 1)

    def test_fork_accent_shared_and_a_branch_without_when(self):
        data = {"question": "q?", "input": "i", "accent": "shared", "shared": "One bar",
                "branches": [{"label": "a", "result": "r"}, {"label": "b", "result": "r"}]}
        svg = draw("fork", data)
        self.assertRegex(svg, r'<g class="it focal" style="--i:4"><rect class="bx sh"')
        self.assertNotIn('class="pill"', svg)  # no `when`, so no edge condition

    def test_shared_base_span_band_sits_above_the_slab(self):
        data = {**EXAMPLES["shared-base"], "span": "One cookie for every stage"}
        svg = draw("shared-base", data)
        span_y = float(re.search(r'<rect class="bx gh" x="20.0" y="([\d.]+)"', svg).group(1))
        slab_y = float(re.search(r'<g class="it focal bs".*?<rect class="bx" x="20.0" y="([\d.]+)"', svg, re.S).group(1))
        self.assertLess(span_y, slab_y)

    def test_timeline_bracket_and_focal(self):
        data = {"events": [{"time": "a", "label": "one"}, {"time": "b", "label": "two"}, {"time": "c", "label": "three"}],
                "focal": 3, "bracket": {"from": 1, "to": 2, "label": "Screens first"}}
        svg = draw("timeline", data)
        self.assertIn("Screens first", svg)
        self.assertEqual(len(re.findall(r'<g class="it focal"', svg)), 1)
        self.assertEqual(len(re.findall(r'<g class="it focal lk"', svg)), 1)  # the brace

    def test_converge_takes_seven_forces(self):
        data = {"center": "c", "forces": [f"F{k}" for k in range(7)]}
        svg = draw("converge", data)
        self.assertEqual(svg.count('class="hd"'), 7)
        with self.assertRaises(ValueError):
            shapes.draw("converge", {**data, "forces": [f"F{k}" for k in range(8)]}, 1)

    def test_big_number_from_points_and_grid(self):
        data = {"value": "1", "unit": "owner score", "label": "after 3 minutes", "from": {"value": "95.81", "label": "look score"},
                "points": ["point one", "point two"], "grid": {"total": 8, "blank": 7, "blank_label": "7 of 8 still to fill"}}
        svg = draw("big-number", data)
        self.assertEqual(svg.count('class="bx cellf"') + svg.count('class="bx gh"'), 8)
        self.assertEqual(svg.count('class="bx gh"'), 7)
        for word in ("95.81", "point two", "7 of 8"):
            self.assertIn(word, svg)
        self.assertIn('class="big num"', svg)

    def test_pipeline_gates_and_open_gates(self):
        data = {"steps": [{"label": "A", "guard": "check one"}, {"label": "B", "focal": True}, "C"]}
        svg = draw("pipeline", data)
        self.assertEqual(svg.count('class="gate"'), 1)
        self.assertEqual(len(re.findall(r'<g class="it focal"', svg)), 1)
        opened = draw("pipeline", {**data, "gates": "open"})
        self.assertEqual(opened.count('class="gate open"'), 1)
        self.assertNotIn("it focal", opened)

    def test_before_after_same_rows_get_a_stays_bar(self):
        data = {"before": {"title": "B", "points": ["x", "y", "z"]}, "after": {"title": "A", "points": ["x2", "y2", "z2"]}, "same": [3], "accent": "same"}
        svg = draw("before-after", data)
        self.assertEqual(svg.count(">stays<"), 1)
        self.assertEqual(len(re.findall(r'<g class="focal">', svg)), 1)

    def test_decision_tree_list_outcome_and_two_recommended(self):
        data = {"question": "Q?", "answers": [{"label": "yes", "outcome": ["chip one", "chip two"], "recommended": True},
                                              {"label": "no", "outcome": "plain", "recommended": True}]}
        svg = draw("decision-tree", data)
        for word in ("chip one", "chip two", "plain"):
            self.assertIn(word, svg)
        self.assertEqual(len(re.findall(r'<g class="it focal"', svg)), 2)

    def test_matrix_null_is_blank_and_gaps_are_shaded(self):
        data = {"rows": ["r1", "r2"], "columns": ["c1", "c2"], "cells": [["yes", None], ["", True]], "gaps": [[1, 2]]}
        svg = draw("matrix", data)
        self.assertNotIn(">-<", svg)
        self.assertEqual(svg.count('class="shade"'), 1)
        self.assertNotIn(">-<", draw("matrix", data, narrow=True))

    def test_venn_states_draw_the_circles_once_per_state(self):
        data = {"sets": [{"label": "Old"}, {"label": "New"}], "overlap": "No differences",
                "states": [{"title": "Failing", "items": [["a"], ["b"]]}, {"title": "Passing", "items": [[], []]}]}
        svg = draw("venn", data)
        self.assertEqual(svg.count('class="vn vn1"'), 2)
        self.assertEqual(svg.count("differences"), 2)
        self.assertEqual(draw("venn", data, narrow=True).count('class="vn vn1"'), 2)


GATE_HIDDEN = {"vv-key", "vv-idea", "vv-myth", "vv-probe", "vv-check"}


def article_children(art_html):
    """Class attribute of every direct child element of one article."""
    from html.parser import HTMLParser

    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.depth, self.out = 0, []
            self.void = {"br", "img", "input", "hr", "meta", "link", "path", "circle", "rect", "line", "polygon", "use"}

        def handle_starttag(self, tag, attrs):
            if self.depth == 1:
                self.out.append(dict(attrs).get("class", ""))
            if tag not in self.void:
                self.depth += 1

        def handle_endtag(self, tag):
            if tag not in self.void:
                self.depth -= 1

    p = P()
    p.feed(art_html)
    return p.out


def learning(md_block, name="fork"):
    return render.render_page(f"# P\n\nDek.\n\n## S\n\nIdea.\n\n```vv\n{md_block}\n```\n\n```think\n{json.dumps(THINK)}\n```\n")


class PhonePageAndGate(unittest.TestCase):
    def test_a_learning_figure_carries_both_drawings_and_a_class_for_css(self):
        page = learning(json.dumps({"type": "fork", **EXAMPLES["fork"]}))
        self.assertIn('class="vv-svg vv-wide"', page)
        self.assertIn('class="vv-svg vv-narrow"', page)
        self.assertRegex(page, r'<figure class="vv-fig vv-has-narrow')
        ids = re.findall(r'id="(vvh?c?[\w-]*)"', page)
        self.assertEqual(len(ids), len(set(ids)), "duplicate ids between the two drawings")

    def test_a_type_with_no_phone_layout_keeps_one_drawing(self):
        page = learning(json.dumps({"type": "journey", **EXAMPLES["journey"]}))
        self.assertNotIn("vv-narrow", page.split("</style>")[-1])
        self.assertNotIn("vv-has-narrow", page.split("</style>")[-1])

    def test_an_option_sheet_has_no_narrow_drawing(self):
        page = render.render_page(f"# P\n\nIdea.\n\n```vv\n{json.dumps({'type': 'fork', **EXAMPLES['fork']})}\n```\n")
        self.assertNotIn("vv-narrow", page.split("</style>")[-1])

    def test_css_swaps_drawings_on_phones_and_never_blurs(self):
        css = (SKILL / "styles" / "v2" / "learn.css").read_text(encoding="ascii")
        self.assertRegex(css, r"max-width: 699px\) \{[^@]*\.vv-has-narrow \.vv-wide")
        self.assertIn(":not(.vv-has-narrow)", css)
        # Round 4 removed the predict gate: no blur, no gate overlay, no "Show anyway".
        for gone in ("vv-gated", "blur(", "Make your prediction", ".vv-ungate"):
            self.assertNotIn(gone, css)

    def test_no_script_gates_an_article(self):
        page = learning(json.dumps({"type": "fork", **EXAMPLES["fork"]}))
        self.assertNotIn("vv-gated", page)
        js = (SKILL / "styles" / "v2" / "ask.js").read_text(encoding="ascii")
        self.assertNotIn("vv-gated", js)
        self.assertNotIn("vv-ungate", js)


class RoundThree(unittest.TestCase):
    def test_the_picker_names_each_round_two_shape_first_for_its_message(self):
        import typepicker
        paragraphs = {
            "fork": "If the order is large the router sends it to the server, otherwise the browser resizes it.",
            "cycle": "The job fails, retries, and fails again until a person steps in.",
            "shared-base": "Every stage shares one database, so all three screens read the same data.",
            "converge": "Four pressures hit the shop at the same time: rent, old ovens, a new chain and a retiring owner.",
            "two-routes": "The shortcut skips four hand-offs that the long way goes through.",
            "big-number": "The headline figure is one number: 87 percent of orders need no phone call.",
            "venn": "The two teams overlap because both need the same bid handling.",
            "quadrant": "Rank each idea by effort and value to find the quick wins.",
            "nested": "The router sits inside the trust boundary, and the old system sits inside the new one.",
        }
        for want, text in paragraphs.items():
            self.assertEqual(typepicker.pick(text)[0], want, text)

    def test_swimlane_staircase_and_the_table_lead_only_on_their_own_wording(self):
        import typepicker
        self.assertEqual(typepicker.pick("A writer, an editor and a legal reviewer pass a draft back and forth until it is approved.")[0], "swimlane")
        self.assertEqual(typepicker.pick("The draft goes through three steps and then it is approved.")[0], "pipeline")
        self.assertEqual(typepicker.pick("We compared the two vendors side by side on speed.")[0], "before-after")
        self.assertEqual(typepicker.pick("The three options, weighed side by side on price and speed.")[0], "comparison-table")

    def test_phone_matrix_is_a_grid_of_marks_with_upright_vertical_heads(self):
        data = {"rows": ["A", "B", "C"], "columns": ["One", "Two", "Three", "Four", "Five", "Six", "Seven"],
                "cells": [[True, False, True, False, False, True, False]] * 3, "gaps": [[2, 2]]}
        svg = draw("matrix", data, narrow=True)
        self.assertEqual(svg.count('class="dot"'), 9)  # 3 rows x 3 marks, turned on its side: 7 rows of 3 heads
        self.assertEqual(svg.count("rotate(-90"), 3)
        self.assertEqual(svg.count('class="shade"'), 1)
        self.assertNotIn(">yes<", svg)  # not stacked yes-cards
        wide_heads = draw("matrix", {**data, "columns": ["One", "Two"], "cells": [[True, False]] * 3, "gaps": []}, narrow=True)
        self.assertEqual(wide_heads.count("rotate(-90"), 2)

    def test_matrix_gaps_count_from_one_and_a_gap_outside_the_grid_is_an_error(self):
        data = {"rows": ["r1", "r2"], "columns": ["c1", "c2"], "cells": [[True, None], [None, True]]}
        self.assertEqual(draw("matrix", {**data, "gaps": [[1, 2]]}).count('class="shade"'), 1)
        for bad in ([[0, 1]], [[3, 1]], [[1, 3]], [[1, 2], [0, 1]]):
            for narrow in (False, True):
                with self.assertRaises(ValueError) as caught:
                    shapes.draw("matrix", {**data, "gaps": bad}, 1, narrow=narrow)
                self.assertIn("matrix", str(caught.exception), bad)
                self.assertIn("outside the grid", str(caught.exception), bad)

    def test_the_data_shapes_doc_marks_optional_fields_and_lists_types_with_no_phone_drawing(self):
        doc = (SKILL / "styles" / "v2" / "DATA-SHAPES.md").read_text(encoding="ascii")
        self.assertIn("(optional)", doc)
        self.assertIn("counted from 1", doc)
        self.assertNotIn("`false` a dash", doc)
        no_phone = set(re.findall(r"`([a-z-]+)`", doc.split("Types **without** a phone")[1].split("Prefer a type")[0]))
        self.assertEqual(no_phone - {"style"}, set(shapes.DRAW) - set(shapes.NARROW))

    def test_phone_fork_keeps_a_visible_split_with_pills(self):
        two = draw("fork", EXAMPLES["fork"] | {"branches": EXAMPLES["fork"]["branches"][:2]}, narrow=True)
        xs = sorted({float(x) for x in re.findall(r'<rect class="bx" x="([\d.]+)" y="[\d.]+" width="148.0"', two)})
        self.assertEqual(len(xs), 2)  # two columns side by side under the diamond
        self.assertEqual(two.count('class="pill"'), 2)
        three = draw("fork", EXAMPLES["fork"], narrow=True)
        self.assertEqual(three.count('class="pill"'), 3)  # the edge labels are pills, not lines of text

    def test_phone_links_and_answers_are_pills_not_run_on_text(self):
        data = {"parts": ["A", "B", "C"], "links": [{"from": "A", "to": "B", "label": "reads"}, {"from": "A", "to": "C", "label": "writes"}]}
        svg = draw("system-map", data, narrow=True)
        self.assertEqual(svg.count('class="pill"'), 2)
        self.assertNotIn("(reads)", svg)
        tree = draw("decision-tree", EXAMPLES["decision-tree"], narrow=True)
        self.assertGreaterEqual(tree.count('class="pill"'), 3)

    def test_phone_cycle_is_a_ring_with_curved_arrows(self):
        for n in (3, 4, 5):
            data = {"stages": [f"S{k}" for k in range(n)], "center": "mid"}
            svg = draw("cycle", data, narrow=True)
            arrows = re.findall(r'<path class="ln" d="M[\d. ]+Q', svg)
            self.assertEqual(len(arrows), n, n)  # one curved arrow per stage, the last back to the first
            xs = {float(x) for x in re.findall(r'<rect class="bx" x="([\d.]+)"', svg)}
            self.assertGreaterEqual(len(xs), 2, n)  # stages sit left and right of the middle, not in one column
        listed = draw("cycle", {"stages": [f"S{k}" for k in range(6)], "center": "mid"}, narrow=True)
        self.assertNotIn(" Q", listed)  # six stages keep the list layout

    def test_converge_focal_force_and_row_layout(self):
        data = {"center": "C", "forces": [{"label": "a"}, {"label": "b", "focal": True}, {"label": "c"}]}
        svg = draw("converge", data)
        self.assertEqual(len(re.findall(r'<g class="it focal fc lk"', svg)), 1)
        self.assertIn('class="ln heavy"', svg)
        self.assertNotRegex(svg, r'<g class="it focal" style="--i:0"')  # the center drops to neutral
        row = draw("converge", {**data, "layout": "row"})
        ys = {float(y) for y in re.findall(r'<rect class="bx" x="[\d.]+" y="([\d.]+)" width="(?:2\d\d|1\d\d)', row)}
        self.assertIn(24.0, ys)
        tops = re.findall(r'<rect class="bx" x="[\d.]+" y="24.0"', row)
        self.assertEqual(len(tops), 3)  # all three forces in one row at the same height

    def test_a_ring_door_cuts_that_walls_opening_with_its_label(self):
        data = {"rings": [{"label": "Outer"}, {"label": "Middle", "door": {"label": "Staff entrance"}}, {"label": "Inner"}]}
        svg = draw("nested", data)
        self.assertEqual(svg.count('class="cut"'), 1)
        self.assertIn("Staff", svg)

    def test_big_number_with_points_or_grid_is_two_columns_with_no_empty_band(self):
        data = {"value": "0", "unit": "clients", "label": "see no change", "points": ["one", "two", "three"]}
        svg = draw("big-number", data)
        numeral_y = float(re.search(r'<text class="big num" x="\d+" y="([\d.-]+)"', svg).group(1))
        self.assertLess(numeral_y, 130)
        xs = [float(x) for x in re.findall(r'<text class="ot" x="([\d.]+)"', svg)]
        self.assertTrue(all(x >= 420 for x in xs), xs)  # points on the right half
        h = float(re.search(r'viewBox="0 0 760 ([\d.]+)"', svg).group(1))
        self.assertLess(h, 260)


if __name__ == "__main__":
    unittest.main()


class JudgeFixes(unittest.TestCase):
    def test_ask_script_passes_the_form_so_the_host_can_name_the_page(self):
        js = (SKILL / "styles" / "v2" / "ask.js").read_text(encoding="ascii")
        self.assertIn("window.vvSaveAsk(idea, text, form)", js)

    def test_phone_before_after_tags_every_box_with_its_side_and_uses_one_arrow(self):
        data = {"before": {"title": "Run 1", "points": ["a", "b", "c"]}, "after": {"title": "Run 2", "points": ["a2", "b2", "c2"]}, "same": [3]}
        svg = draw("before-after", data, narrow=True)
        self.assertEqual(svg.count(">Before<"), 3)
        self.assertEqual(svg.count(">After<"), 3)
        self.assertEqual(svg.count('class="bx bf"'), 3)
        self.assertEqual(svg.count('class="bx af"'), 3)
        self.assertEqual(svg.count('class="hd"'), 3)  # the same arrow for every pair, including the row that stays
        self.assertEqual(svg.count("<line"), 3)
        self.assertNotIn('class="ln heavy"', svg)

    def test_the_padding_checker_finds_text_that_touches_its_box(self):
        tight = '<svg viewBox="0 0 200 100"><rect class="bx" x="10" y="10" width="100" height="40"/><text class="tx" x="60" y="42" text-anchor="middle"><tspan x="60" dy="0">Hello there</tspan></text></svg>'
        self.assertIn("too close to its box edge", " ".join(svgcheck.padding_problems(tight)))
        roomy = '<svg viewBox="0 0 200 100"><rect class="bx" x="10" y="10" width="100" height="60"/><text class="tx" x="60" y="42" text-anchor="middle"><tspan x="60" dy="0">Hello there</tspan></text></svg>'
        self.assertEqual(svgcheck.padding_problems(roomy), [])

    def test_text_on_an_accent_fill_is_the_accent_ink_whatever_note_color_a_look_sets(self):
        css = (SKILL / "styles" / "v2" / "learn.css").read_text(encoding="ascii")
        self.assertIn(".vv-s3 .focal .nt, html body .vv-learn .vv-s3 .focal .tx, html body .vv-learn .vv-s3 .focal .in { fill: var(--vv-accent-ink)", css)

    def test_the_pill_checker_finds_a_pill_on_a_box_border_and_one_crossed_by_a_connector(self):
        on_border = ('<svg viewBox="0 0 200 100"><g class="it"><rect class="bx" x="20" y="20" width="60" height="30"/>'
                     '<rect class="pill" x="60" y="25" width="40" height="20"/></g></svg>')
        self.assertIn("pill on a box border", " ".join(svgcheck.pill_problems(on_border)))
        crossed = ('<svg viewBox="0 0 200 100"><g class="it"><line class="ln" x1="10" y1="50" x2="190" y2="50"/></g>'
                   '<g class="it"><rect class="pill" x="80" y="40" width="40" height="20"/></g></svg>')
        self.assertIn("crossed by another connector", " ".join(svgcheck.pill_problems(crossed)))
        clear = '<svg viewBox="0 0 200 100"><g class="it"><rect class="pill" x="80" y="40" width="40" height="20"/></g></svg>'
        self.assertEqual(svgcheck.pill_problems(clear), [])

    def test_every_system_map_in_the_specs_has_no_pill_on_a_border_or_connector(self):
        maps = [(n, d) for n, t, d in CASES if t == "system-map"]
        self.assertGreaterEqual(len(maps), 2)
        for name, d in maps:
            self.assertEqual(svgcheck.pill_problems(draw("system-map", d)), [], name)

    def test_two_links_between_the_same_parts_each_keep_their_own_label(self):
        ring = {"parts": ["Judge", "Driver", "Owner"], "links": [
            {"from": "Judge", "to": "Driver", "label": "fix-now rows"}, {"from": "Driver", "to": "Judge", "label": "fixed, verify"},
            {"from": "Driver", "to": "Owner", "label": "verdict"}, {"from": "Owner", "to": "Judge", "label": "first"},
            {"from": "Owner", "to": "Judge", "label": "second"}]}
        zoned = {"links": ring["links"][:3], "zones": ["A", "B", "C"], "parts": [{"name": "Judge", "zone": "A"}, {"name": "Driver", "zone": "B"}, {"name": "Owner", "zone": "C"}]}
        for name, d in (("ring", ring), ("zones", zoned)):
            for narrow in (False, True):
                self.assertEqual(svgcheck.problems(draw("system-map", d, narrow)), [], f"{name} narrow={narrow}")

    def test_a_run_loop_label_stays_off_the_lane_names(self):
        for loop in ({"from": 2, "to": 1, "label": "send it back to the author"}, {"from": 3, "to": 1, "label": "again until the review is clean"}):
            d = {"lanes": ["Author team", "Reviewer"], "steps": [{"label": "Write", "lane": 1}, {"label": "Review", "lane": 2, "gate": True},
                                                                 {"label": "Fix", "lane": 1}], "loops": [loop]}
            items = svgcheck.boxes(shapes.draw("swimlane", d, 1, "x", bold=True)[0])
            lab = next(b for b in items if b[4].replace(" / ", " ") == loop["label"])
            for nb in [b for b in items if b[4] in ("Author team", "Reviewer") and b[0] < 25]:  # the lane names at the left edge
                self.assertFalse(min(lab[2], nb[2]) - max(lab[0], nb[0]) > 0 and min(lab[3], nb[3]) - max(lab[1], nb[1]) > 0, (lab, nb))

    def test_every_spec_learning_page_shows_every_part_and_no_predict(self):
        # Round 4: a learn page hides nothing; predict and check wait for the optional Pop quiz.
        if not SPECS.is_dir():
            self.skipTest("docs/visual-variety/round2/specs is local only and absent here")
        import html as _h
        for f in sorted(SPECS.glob("*.md")):
            md = f.read_text(encoding="utf-8")
            page = _h.unescape(render.render_page(md))
            _, sections = render.parse_ideas(md)
            ideas = [i for _, ideas in sections for i in ideas if i.think]
            if not ideas:
                continue  # a spec file with no think block is not a learning page
            self.assertNotIn("vv-gated", page, f.name)
            toc = re.findall(r'<a href="#idea-\d+">\d+\. (.*?)</a>', re.search(r'<nav class="vv-toc">(.*?)</nav>', page, re.S).group(1), re.S)
            self.assertEqual(toc, [i.think["key"] for i in ideas], f"{f.name}: the TOC lists each key")
            for idea in ideas:
                t = idea.think
                for text in [t["key"], str(idea)] + ([t["myth"]["wrong"], t["myth"]["right"]] if t.get("myth") else []):
                    self.assertIn(text, page, f"{f.name}: missing {text[:40]!r}")
                if t.get("predict"):
                    self.assertNotIn(t["predict"]["q"], page, f"{f.name}: predict shown without a quiz")
