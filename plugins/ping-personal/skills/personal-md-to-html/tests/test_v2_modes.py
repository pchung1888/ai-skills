"""Tests for the round 4 reader modes of `--style v2`: learn, present, draft, runbook, --quiz, reader:.

The contract is docs/visual-variety/autopilot2/ROUND4-MODES-CONTRACT.md (local notes).
Run: python -m pytest plugins/ping-personal/skills/personal-md-to-html/tests/test_v2_modes.py -q
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL))
from styles.v2 import render  # noqa: E402

EXAMPLES = json.loads((SKILL / "styles" / "v2" / "examples.json").read_text(encoding="ascii"))
THINK = {"key": "Key one.", "shape": "S.", "predict": {"q": "Predict question one?", "reveal": "Reveal answer one."},
         "breaks": {"q": "What breaks if one?", "a": "Breaks answer one."}, "whynot": {"q": "Why not one?", "a": "Whynot answer one."},
         "myth": {"wrong": "Myth wrong one.", "right": "Myth right one."}, "check": [{"q": "Check question one?", "a": "Check answer one."}]}
THINK2 = {"key": "Key two.", "shape": "S.", "check": [{"q": "Check question two?", "a": "Check answer two."}]}  # no predict
ASK = "```ask\nid: pick-one\nquestion: Which way?\noptions:\n  - {value: a, label: Option A, checked: true}\n  - {value: b, label: Option B}\n```\n"


def vv(name):
    return "```vv\n" + json.dumps({"type": name, **EXAMPLES[name]}) + "\n```\n"


def think(t):
    return "```think\n" + json.dumps(t) + "\n```\n"


PAGE = ("# Title\n\nThe dek.\n\n## Part one\n\nIdea one paragraph.\n\n" + vv("fork") + "\n" + think(THINK) + "\n" + ASK
        + "\n## Part two\n\nIdea two paragraph.\n\n" + vv("cycle") + "\n" + think(THINK2)
        + "\nA plain paragraph with no block.\n")
LEARN_PAGE = PAGE.replace(ASK, "")  # a learn page has no html-plan runtime, so it refuses ask blocks
RUNBOOK = ("# Deploy\n\nOverview paragraph.\n\n" + vv("pipeline") + "\n## Stop the app pool\n\nRun this.\n\n"
           "```powershell\nStop-WebAppPool -Name AppHost\n```\n\n```step\ndone: The pool shows Stopped.\n"
           "fails: Run iisreset and try again.\nrollback: Start-WebAppPool -Name AppHost\n```\n"
           "\n## Copy the DLL\n\n```bat\ncopy a.dll b.dll\n```\n\n```step\ndone: The file date is today.\nfails: Check the share path.\n```\n")


def cli(*args):
    return subprocess.run([sys.executable, str(SKILL / "md-to-html.py"), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8", stdin=subprocess.DEVNULL)


def body(page):
    return page.split("<body", 1)[1]


def visible_text(page):
    """Body text outside scripts and styles, with tags removed."""
    b = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body(page), flags=re.S)
    return re.sub(r"<[^>]+>", " ", b)


class ClosedDetails(HTMLParser):
    """Collects the text that sits inside a <details> with no open attribute."""

    def __init__(self):
        super().__init__()
        self.stack, self.hidden = [], []

    def handle_starttag(self, tag, attrs):
        if tag == "details":
            self.stack.append("open" not in dict(attrs))

    def handle_endtag(self, tag):
        if tag == "details" and self.stack:
            self.stack.pop()

    def handle_data(self, data):
        if any(self.stack) and data.strip():
            self.hidden.append(data.strip())


def closed_text(page):
    p = ClosedDetails()
    p.feed(re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body(page), flags=re.S))
    return " ".join(p.hidden)


class LearnMode(unittest.TestCase):
    def test_a_learn_page_hides_nothing_and_shows_no_predict(self):
        page = render.render_page(LEARN_PAGE)
        text = visible_text(page)
        for gate in ("vv-gated", "vv-ungate", "blur(", ">Reveal<", "Predict:", "vv-predict"):
            self.assertNotIn(gate, page, gate)
        for gone in ("Predict question one?", "Reveal answer one.", "Check question one?", "Check answer one."):
            self.assertNotIn(gone, page, gone)
        hidden = closed_text(page)
        for shown in ("Key one.", "Idea one paragraph.", "Myth wrong one.", "Myth right one.", "What breaks if one?",
                      "Breaks answer one.", "Why not one?", "Whynot answer one.", "Common mistake"):
            self.assertIn(shown, text, shown)
            self.assertNotIn(shown, hidden, f"{shown} sits in a closed details")
        self.assertNotIn('<form class="vv-ask"', page)  # the old per-idea ask box is gone
        self.assertNotIn("vvSaveAsk", page)

    def test_a_think_block_without_predict_renders(self):
        page = render.render_page("# T\n\nIdea.\n\n" + vv("fork") + "\n" + think(THINK2), quiz=True)
        self.assertIn("Key two.", page)
        self.assertIn("Check question two?", page)


class Quiz(unittest.TestCase):
    def test_quiz_is_one_last_section_and_the_only_home_of_predict_and_check(self):
        page = render.render_page(LEARN_PAGE, quiz=True)
        self.assertEqual(page.count('class="vv-quiz"'), 1)
        sections = re.findall(r"<section\b[^>]*>", page)
        self.assertEqual(sections[-1], '<section class="vv-quiz" id="pop-quiz">')
        quiz = re.search(r'<section class="vv-quiz".*?</section>', page, re.S).group(0)
        self.assertIn("<h2>Pop quiz</h2>", quiz)
        rest = page.replace(quiz, "")
        for text in ("Predict question one?", "Reveal answer one.", "Check question one?", "Check answer one.", "Check question two?"):
            self.assertIn(text, quiz, text)
            self.assertNotIn(text, rest, f"{text} outside the quiz")
        self.assertLess(quiz.index("Predict question one?"), quiz.index("Check question one?"))
        self.assertLess(quiz.index("Check question one?"), quiz.index("Check question two?"))
        self.assertEqual(quiz.count("<details>"), 3)  # closed: the only hidden answers
        self.assertIn("<summary>Show answer</summary>", quiz)
        self.assertNotIn("Predict:", quiz)

    def test_frontmatter_quiz_and_cli_quiz_both_add_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.md"
            src.write_text("---\nquiz: true\n---\n" + LEARN_PAGE, encoding="utf-8")
            self.assertEqual(cli(src, "--style", "v2", "--out", Path(tmp) / "a.html").returncode, 0)
            self.assertIn('id="pop-quiz"', (Path(tmp) / "a.html").read_text(encoding="utf-8"))
            src.write_text(LEARN_PAGE, encoding="utf-8")
            self.assertEqual(cli(src, "--style", "v2", "--quiz", "--out", Path(tmp) / "b.html").returncode, 0)
            self.assertIn('id="pop-quiz"', (Path(tmp) / "b.html").read_text(encoding="utf-8"))


class Present(unittest.TestCase):
    def test_present_has_ask_boxes_a_comment_box_per_section_and_respond(self):
        page = render.render_page(PAGE, mode="present")
        self.assertEqual(page.count("<doc-ask "), 1)
        self.assertIn('<input type="radio" name="pick-one" value="a" checked> Option A', page)
        b = body(page)
        self.assertEqual(b.count('<details class="lvl" open><summary><h2>'), 2)  # one per ## section
        self.assertIn("'sc-box'", page)  # interactive.js appends the comment box to every details.lvl
        self.assertIn("'sc-respond'", page)  # one Respond button
        self.assertIn('data-feedback="off"', page)  # html-plan's own Respond stays off
        self.assertIn('<script data-vendor="html-plan">', page)
        self.assertIn('<main class="vv-main">', page)  # interactive.js adds Copy buttons to "main pre"
        self.assertIn('class="vv-page look-plain vv-mode-present"', page)  # quiet by default
        self.assertNotIn("Arc refined", page)  # the arc page styling stays out of a v2 page
        self.assertNotIn('<form class="vv-ask"', page)

    def test_present_renders_a_plain_paragraph_as_prose_and_keeps_several_asks(self):
        md = "# T\n\n## S\n\nJust words here.\n\n" + ASK + "\n" + ASK.replace("pick-one", "pick-two")
        page = render.render_page(md, mode="present")
        self.assertIn('<p class="vv-idea">Just words here.</p>', page)
        self.assertNotIn('class="vv-cand"', page)
        self.assertEqual(page.count("<doc-ask "), 2)
        self.assertEqual(render.render_page("# T\n\n## S\n\nWords.\n", mode="present").count("'sc-respond'"), 1)  # zero asks is valid

    def test_reader_label_and_frontmatter_mode_and_look_with_cli_winning(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.md"
            src.write_text("---\nmode: present\nreader: boss\nlook: postit\n---\n" + PAGE, encoding="utf-8")
            self.assertEqual(cli(src, "--style", "v2", "--out", Path(tmp) / "a.html").returncode, 0)
            page = (Path(tmp) / "a.html").read_text(encoding="utf-8")
            self.assertIn('<p class="vv-reader">For: boss</p>', page)
            self.assertIn("look-postit vv-mode-present", page)
            self.assertEqual(cli(src, "--style", "v2", "--mode", "runbook", "--look", "plain", "--out", Path(tmp) / "b.html").returncode, 0)
            self.assertIn("look-plain vv-mode-runbook", (Path(tmp) / "b.html").read_text(encoding="utf-8"))


class Draft(unittest.TestCase):
    def test_draft_is_present_plus_the_revision_toolbar(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.md"
            src.write_text(PAGE, encoding="utf-8")
            res = cli(src, "--style", "v2", "--mode", "draft", "--out", Path(tmp) / "a.html")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            page = (Path(tmp) / "a.html").read_text(encoding="utf-8")
            self.assertIn("<doc-ask ", page)
            self.assertIn("'sc-respond'", page)
            self.assertEqual(body(page).count('<details class="lvl" open>'), 2)
            self.assertIn('<script data-rev="js">', page)  # the revision kit (pins, Save revisions, key R)
            self.assertIn('<style data-rev="css">', page)
            self.assertIn("data-rev-id=", page)
            self.assertRegex(page, r'<html[^>]*data-rev-default="off"')  # opens with revision off: a first click drops no pin
            present = cli(src, "--style", "v2", "--mode", "present", "--out", Path(tmp) / "b.html")
            self.assertEqual(present.returncode, 0)
            self.assertNotIn('data-rev="js"', (Path(tmp) / "b.html").read_text(encoding="utf-8"))


class Runbook(unittest.TestCase):
    def test_each_step_has_a_number_a_checkbox_code_and_an_if_it_fails_box(self):
        page = render.render_page(RUNBOOK, mode="runbook")
        steps = re.findall(r'<section class="vv-sec vv-step" id="step-(\d+)">(.*?)</section>', page, re.S)
        self.assertEqual([n for n, _ in steps], ["1", "2"])
        for n, html_ in steps:
            self.assertIn(f'<span class="vv-step-n">{n}.</span>', html_)
            self.assertEqual(html_.count('type="checkbox"'), 1, f"step {n}")
            self.assertEqual(html_.count('<pre class="vv-code">'), 1, f"step {n}")
            self.assertIn('<p class="vv-note-h">If it fails</p>', html_)
            self.assertIn("Worked if:", html_)
        self.assertIn("Roll back", steps[0][1])
        self.assertNotIn("Roll back", steps[1][1])
        self.assertIn("main pre", page)  # interactive.js gives every code block in main a Copy button
        self.assertIn("'sc-respond'", page)
        self.assertIn('class="vv-fig', page.split('<section class="vv-sec vv-step"')[0])  # the overview figure

    def test_a_step_with_no_step_block_still_gets_its_checkbox_and_a_bad_block_stops(self):
        page = render.render_page("# R\n\n## Only\n\nDo it.\n", mode="runbook")
        self.assertEqual(page.count('type="checkbox"'), 1)
        with self.assertRaises(SystemExit) as caught:
            render.render_page("# R\n\n## S\n\n```step\ndone: ok\n```\n", mode="runbook")
        self.assertIn("fails", str(caught.exception))


class JudgeRows(unittest.TestCase):
    def test_a_bold_figure_also_carries_the_phone_drawing(self):
        block = {"type": "layered-architecture", **EXAMPLES["layered-architecture"]}
        block.setdefault("releases", [{"name": "R1", "states": ["new"] * len(block["layers"])}])
        page = render.render_page("# T\n\nIdea.\n\n```vv\n" + json.dumps(block) + "\n```\n\n" + think(THINK2))
        fig = re.search(r'<figure[^>]*id="i1-layered-architecture-4".*?</figure>', page, re.S)
        self.assertIsNotNone(fig, "the figure is not bold")
        self.assertIn("vv-has-narrow", fig.group(0))
        self.assertIn('class="vv-svg vv-narrow"', fig.group(0))

    def test_the_svg_description_is_short_not_the_paragraph(self):
        para = "A long idea paragraph that the page already prints in full under the figure."
        page = render.render_page(f"# T\n\n{para}\n\n" + vv("fork") + "\n" + think(THINK2))
        descs = re.findall(r"<desc[^>]*>(.*?)</desc>", page)
        self.assertTrue(descs)
        self.assertTrue(all(para not in d for d in descs), descs)

    def test_build_artifact_prefixes_every_id_in_an_aria_reference(self):
        build = SKILL.parents[3] / "docs" / "visual-variety" / "round2" / "build_artifact.py"
        if not build.is_file():
            self.skipTest("docs/visual-variety is local only and absent here")
        sys.path.insert(0, str(build.parent))
        import build_artifact
        self.assertEqual(build_artifact.prefix_ids('<svg aria-labelledby="t1 d1">', "p"), '<svg aria-labelledby="p-t1 p-d1">')


class FixRoundOne(unittest.TestCase):
    """Coordinator review of round 4: prose, inline markdown, numbering, rail, footer, order, html-plan blocks."""

    def test_on_a_learn_page_with_a_think_block_a_plain_paragraph_is_prose_not_an_option_sheet(self):
        page = render.render_page(LEARN_PAGE)
        self.assertNotIn('class="vv-cand"', page)
        self.assertIn('<p class="vv-idea">A plain paragraph with no block.</p>', page)
        self.assertIn('class="vv-cand"', render.render_page("# T\n\nIdea one paragraph.\n\n" + vv("fork")))  # no think: option sheet

    def test_inline_markdown_renders_in_prose_lists_steps_and_asks(self):
        md = ("# T\n\n## S\n\nRun `git status` and **stop** if *dirty*; keep run_state.py as is.\n- first `a`\n- second\n\n"
              "```step\ndone: The `ok` line shows.\nfails: Send **all** output.\n```\n\n"
              "```ask\nid: q\nquestion: Use `x`?\noptions:\n  - {value: a, label: Keep `a`}\n  - {value: b, label: B}\n```\n")
        page = render.render_page(md, mode="runbook")
        b = body(page).split("<script", 1)[0]
        for want in ("<code>git status</code>", "<strong>stop</strong>", "<em>dirty</em>", "run_state.py as is",
                     '<ul class="vv-list"><li>first <code>a</code></li><li>second</li></ul>', "The <code>ok</code> line",
                     "Send <strong>all</strong> output", "Use <code>x</code>?", "Keep <code>a</code>"):
            self.assertIn(want, b, want)
        self.assertNotIn("`", re.sub(r"<[^>]+>", "", b))
        self.assertNotIn("- first", b)

    def test_a_runbook_numbers_no_idea_so_the_overview_never_shows_1(self):
        page = render.render_page(RUNBOOK, mode="runbook")
        self.assertIn('class="vv-fig', page)
        self.assertNotIn('class="vv-num"', page)

    def test_done_is_a_light_row_and_the_rail_lists_headings_only(self):
        page = render.render_page(RUNBOOK, mode="runbook")
        self.assertEqual(page.count('<doc-ask class="vv-done" id="step-1-done" data-toc="off">'), 1)
        self.assertIn(".vv-stepbox doc-ask.vv-done::before", (SKILL / "styles" / "v2" / "learn.css").read_text(encoding="ascii"))
        present = render.render_page(PAGE, mode="present")
        self.assertTrue(re.search(r'<article class="vv-learn"[^>]*data-toc="off"', present))  # the key h3 stays out of the rail
        self.assertEqual(present.count("<doc-ask "), present.count('<doc-ask data-toc="off" '))

    def test_a_closing_not_covered_paragraph_is_a_footer_outside_every_section(self):
        for mode in ("learn", "present", "runbook"):
            page = render.render_page(RUNBOOK + "\nNot covered: rollback of the DLL.\n\nSources: the runbook owner.\n", mode=mode)
            foot = re.search(r'<footer class="vv-foot">(.*?)</footer>', page, re.S)
            self.assertIsNotNone(foot, mode)
            self.assertIn("Not covered: rollback", foot.group(1))
            self.assertIn("Sources: the runbook owner.", foot.group(1))
            self.assertNotIn("Not covered", "".join(re.findall(r"<section.*?</section>", page, re.S)), mode)

    def test_inside_an_idea_asks_come_after_the_notes(self):
        art = re.search(r'<article class="vv-learn" id="idea-2".*?</article>', render.render_page(PAGE, mode="present"), re.S).group(0)
        self.assertLess(art.index('class="vv-key"'), art.index('class="vv-fig'))
        self.assertLess(art.index('class="vv-idea"'), art.index('class="vv-myth"'))
        self.assertLess(art.index('class="vv-probe"'), art.index("<doc-ask"))

    def test_a_kit_page_has_no_in_page_list_of_key_sentences(self):
        self.assertNotIn('class="vv-toc"', render.render_page(PAGE, mode="present"))
        self.assertIn('class="vv-toc"', render.render_page(LEARN_PAGE))  # learn pages keep it

    def test_code_pins_render_through_html_plan_in_kit_modes_and_stop_learn_pages(self):
        md = ("# T\n\n## S\n\nThe two lines.\n\n```code-pins\npath: conftest.py\nlines: 1-2\npins:\n  1: The pinned note text.\n```\n"
              "\n```code-pins\npath: ../../../../../.env\nlines: 1-2\npins:\n  1: secret\n```\n")
        here = os.getcwd()
        os.chdir(Path(__file__).resolve().parent)
        try:
            page = render.render_page(md, mode="present")
            with self.assertRaises(SystemExit) as caught:
                render.render_page(md, mode="learn")
        finally:
            os.chdir(here)
        self.assertIn('title="The pinned note text."', page)
        self.assertIn("<doc-code ", page)
        self.assertNotIn("pins:", body(page).split("<script data-vendor", 1)[0].replace("<script type=\"text/plain\">", ""))
        self.assertIn('<doc-note tone="risk"><strong>code-pins block skipped</strong>', page)  # the .env path is refused
        self.assertIn("code-pins", str(caught.exception))

    def test_a_path_in_the_code_info_string_is_shown_as_the_file_label(self):
        page = render.render_page("# T\n\n## S\n\nText.\n\n```python path=Tools/Run.py\nx = 1\n```\n", mode="present")
        self.assertIn('<p class="eyebrow code-eyebrow">Tools/Run.py</p><pre class="vv-code">', page)

    def test_a_present_overview_under_the_title_is_prose_and_unnumbered(self):
        md = "# T\n\nOverview words.\n\n" + "Overview figure.\n\n" + vv("fork") + "\n## S\n\nIdea.\n\n" + vv("cycle") + "\n" + think(THINK2)
        page = render.render_page(md, mode="present")
        self.assertIn('<p class="vv-idea">Overview words.</p>', page)
        self.assertNotIn('class="vv-dek"', page)
        self.assertEqual(re.findall(r'<p class="vv-num">(\d+)</p>', page), ["1"])  # only the idea under ## is numbered, and it reads 1 (its id stays idea-3 for pins)


class LabelFloor(unittest.TestCase):
    def test_a_figure_box_under_760_px_swaps_to_the_phone_drawing_and_kit_figures_never_break_out(self):
        # A wide drawing is 760 units, so its 11 px notes stay >= 11 px only at 760 px or wider (labelpx.cjs checks the pixels).
        css = (SKILL / "styles" / "v2" / "learn.css").read_text(encoding="ascii")
        self.assertIn(".vv-learn .vv-fig { container-type: inline-size; }", css)
        self.assertRegex(css, r"@container \(max-width: 759px\) \{\s*\.vv-learn \.vv-has-narrow > \.vv-wide \{ display: none; \}")
        self.assertRegex(css, r"@container \(max-width: 759px\) \{ \.vv-learn \.vv-fig:not\(\.vv-has-narrow\) > \.vv-svg \{ min-width: 760px; \} \}")
        self.assertRegex(css, r"body\.has-toc \.vv-learn \.vv-fig, body\.has-toc \.vv-learn \.vv-fig\.vv-alt \{ width: auto; max-width: 100%; margin-left: 0; transform: none; \}")
        # Phones: the drawing fits its figure (no fixed minimum wider than the box); the figure gains width from the padding.
        self.assertNotRegex(css, r"\.vv-narrow \{ min-width: \d+px; \}")
        self.assertIn("html body .vv-learn .vv-has-narrow > .vv-narrow { width: 100%; max-width: 440px; }", css)
        self.assertIn("html body .vv-learn .vv-fig.vv-has-narrow { margin-left: -12px; margin-right: -12px;", css)


class RespondV2(unittest.TestCase):
    """Respond on a v2 kit page: render.py patches its copy of interactive.js; arc pages keep the original file."""
    ARC = (SKILL / "themes" / "arc" / "interactive.js").read_text(encoding="utf-8")
    CSS = (SKILL / "styles" / "v2" / "learn.css").read_text(encoding="ascii")

    def page(self):
        return render.render_page(PAGE, mode="present")

    def test_the_respond_sheet_sits_above_the_revision_toolbar(self):
        z = int(re.search(r"\.vv-page \.sc-sheet \{ z-index: (\d+); \}", self.CSS).group(1))
        self.assertGreater(z, 2147482000 + 3)  # revision.css: --rev-z 2147482000, toolbar at --rev-z + 3

    def test_respond_copies_at_once_on_a_v2_page(self):
        page = self.page()
        self.assertIn("if (navigator.clipboard) navigator.clipboard.writeText(out.value).then(", page)
        self.assertIn("'Copied - paste it back to Claude'", page)
        self.assertNotIn("Copied - paste it back", self.ARC)  # arc pages unchanged

    def test_the_badge_counts_changed_decisions_on_a_v2_page(self):
        self.assertIn("if ([].some.call(a.querySelectorAll('input'), function (x) { return x.checked !== x.defaultChecked; })) n++;", self.page())

    def test_a_v2_response_names_picks_by_label_with_no_code_or_changed_suffix(self):
        page = self.page()
        self.assertNotIn("' `' + x.value + '`'", page)
        self.assertNotIn("'  (changed)'", page)
        self.assertIn("' `' + x.value + '`'", self.ARC)  # arc pages keep the code and the suffix
        self.assertIn("'  (changed)'", self.ARC)

    def test_section_headings_hide_the_anchor_and_plus_button(self):
        self.assertIn(".vv-page details.lvl > summary h2 > .anchor, .vv-page details.lvl > summary h2 > .nw-cbtn { display: none; }", self.CSS)

    def test_a_stale_patch_stops_the_build(self):
        old = render.RESPOND_PATCHES[0]
        render.RESPOND_PATCHES[0] = ("text that is not in interactive.js", "x")
        try:
            with self.assertRaises(SystemExit):
                render.render_page(PAGE, mode="present")
        finally:
            render.RESPOND_PATCHES[0] = old


class TocNumbers(unittest.TestCase):
    def test_each_toc_number_is_its_articles_visible_number(self):
        # A plain paragraph between two think ideas takes an idea id but no visible number.
        md = ("# T\n\n## S\n\nIdea one.\n\n" + vv("fork") + "\n" + think(THINK) + "\nJust a plain paragraph.\n\n"
              + "Idea two.\n\n" + vv("cycle") + "\n" + think(THINK2))
        for mode in ("learn", None):
            page = render.render_page(md, mode=mode)
            arts = re.findall(r'<article class="vv-learn" id="(idea-\d+)"[^>]*><p class="vv-num">(\d+)</p>', page)
            self.assertEqual(len(arts), 2, "one article per think idea")
            toc = re.findall(r'<a href="#(idea-\d+)">(\d+)\. ', re.search(r'<nav class="vv-toc">(.*?)</nav>', page, re.S).group(1))
            self.assertEqual(toc, arts)  # same target, same number
            self.assertEqual([n for _, n in arts], ["1", "2"])


class RoundFourB(unittest.TestCase):
    """Judge round 4 "later" rows: 11, 17, 18, 19, 22, 23, 24, 25, 32."""

    def test_17_respond_reads_option_text_without_dropping_inline_code(self):
        page = render.render_page("# T\n\n## S\n\nWords.\n\n" + ASK.replace("label: Option A", "label: Keep `a`"), mode="present")
        self.assertIn("Keep <code>a</code>", page)
        self.assertIn("c.querySelectorAll('input, small').forEach(function (n) { n.remove(); }); t = c.textContent;", page)
        arc = (SKILL / "themes" / "arc" / "interactive.js").read_text(encoding="utf-8")
        self.assertIn("if (n.nodeType === 3) t += n.textContent;", arc)  # arc pages keep their reader

    def test_18_an_ask_on_a_learn_page_stops_the_build(self):
        with self.assertRaises(SystemExit) as caught:
            render.render_page(PAGE)
        self.assertIn("ask", str(caught.exception))
        self.assertIn("--mode present", str(caught.exception))

    def test_22_a_quiz_with_no_items_renders_no_section(self):
        page = render.render_page("# T\n\nIdea.\n\n" + vv("fork") + "\n" + think({"key": "K.", "shape": "S."}), quiz=True)
        self.assertNotIn('class="vv-quiz"', page)

    def test_23_quoted_frontmatter_values_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "a.md"
            src.write_text("---\nquiz: \"true\"\nlook: 'postit'\nreader: \"boss\"\n---\n" + LEARN_PAGE, encoding="utf-8")
            self.assertEqual(cli(src, "--style", "v2", "--out", Path(tmp) / "a.html").returncode, 0)
            page = (Path(tmp) / "a.html").read_text(encoding="utf-8")
            self.assertIn('id="pop-quiz"', page)
            self.assertIn('class="vv-page look-postit"', page)
            self.assertIn('<p class="vv-reader">For: boss</p>', page)
            src.write_text("---\nmode: \"present\"\n---\n" + PAGE, encoding="utf-8")
            self.assertEqual(cli(src, "--style", "v2", "--out", Path(tmp) / "b.html").returncode, 0)
            self.assertIn("vv-mode-present", (Path(tmp) / "b.html").read_text(encoding="utf-8"))

    def test_24_open_notes_have_nothing_to_close(self):
        page = render.render_page(LEARN_PAGE)
        b = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body(page), flags=re.S)
        self.assertNotIn("<details", b)  # no quiz: no details element anywhere
        self.assertIn('<div class="vv-breaks vv-note"><h4 class="vv-note-q">What breaks if one?</h4><p>Breaks answer one.</p></div>', b)

    def test_25_a_second_step_block_in_one_section_stops_the_build(self):
        two = "# R\n\n## Only\n\nDo it.\n\n```step\ndone: a\nfails: b\n```\n\nThen this.\n\n```step\ndone: c\nfails: d\n```\n"
        with self.assertRaises(SystemExit) as caught:
            render.render_page(two, mode="runbook")
        self.assertIn("2 step blocks", str(caught.exception))

    def test_11_the_storage_toast_waits_for_the_first_pin(self):
        js = (SKILL / "revision" / "revision.js").read_text(encoding="utf-8")
        start = js.split("function start(")[1] if "function start(" in js else js[js.index('root.setAttribute("data-rev-mounted", "")') - 400:]
        self.assertNotIn("Pins are not saved", start.split('rev.emit("ready"')[0])
        self.assertEqual(js.count("Pins are not saved in this browser"), 1)
        self.assertIn('if (started && !warned) { warned = true; rev.toast("Pins are not saved in this browser - use Save revisions"); }', js)
        self.assertIn("setTimeout(function () { started = true; }, WRITE_DELAY_MS + 50);", js)  # writes queued while loading stay quiet

    def test_32_a_chart_limit_draws_a_dashed_threshold_wide_and_phone(self):
        from styles.v2 import shapes
        data = {"series": [{"label": "A", "value": 99}, {"label": "B", "value": 140}], "limit": {"value": 131, "label": "131 to win"}}
        for narrow in (False, True):
            svg, _ = shapes.draw("chart", data, 1, narrow=narrow)
            self.assertEqual(svg.count('class="ln dash heavy"'), 1, narrow)
            self.assertIn("--- 131 to win", svg)
        wide, _ = shapes.draw("chart", data, 1)
        y = float(re.search(r'class="ln dash heavy" x1="[\d.]+" y1="([\d.]+)"', wide).group(1))
        self.assertAlmostEqual(y, 220 - 131 / 140 * 160, places=0)
        with self.assertRaises(ValueError):
            shapes.draw("chart", {**data, "limit": {"label": "no value"}}, 1)

    def test_19_every_round4_page_renders_in_its_own_mode_with_the_shipped_kit(self):
        root = SKILL.parents[3] / "docs" / "visual-variety" / "round4"
        mds = sorted((root / "new").glob("*.md")) + sorted((root / "specs").glob("*.md")) if root.is_dir() else []
        if not mds:
            self.skipTest("docs/visual-variety/round4 is local only and absent here")
        for md in mds:
            with self.subTest(page=md.name), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "p.html"
                res = cli(md, "--style", "v2", "--out", out)
                self.assertEqual(res.returncode, 0, res.stderr)
                page = out.read_text(encoding="utf-8")
                fm = dict(re.findall(r"(?m)^(\w+):\s*['\"]?([^'\"\n]*)", md.read_text(encoding="utf-8").split("---")[1]))
                mode = fm.get("mode", "learn")
                b = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", body(page), flags=re.S)
                for gate in ("vv-gated", "vv-ungate", "vv-predict", ">Reveal<"):
                    self.assertNotIn(gate, b)
                self.assertEqual(page.count("var respond = el('button', 'sc-respond')"), 1 if mode != "learn" else 0)
                self.assertEqual(b.count('id="pop-quiz"'), 1 if fm.get("quiz") == "true" and "vv-quiz-q" in b else 0)
                if fm.get("quiz") != "true":
                    self.assertNotIn('id="pop-quiz"', b)
                if mode == "runbook":
                    steps = re.findall(r'<section class="vv-sec vv-step" id="step-\d+">(.*?)</section>', b, re.S)
                    self.assertTrue(steps)
                    self.assertTrue(all(st.count('class="vv-done"') == 1 for st in steps))


if __name__ == "__main__":
    unittest.main()
