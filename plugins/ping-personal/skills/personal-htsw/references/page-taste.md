# page-taste -- what a finished page looks like to the user

Read this before you write or revise a page that people will read: a walk page, an md-to-html page
or a plan page. The rules come from pages the author revised many times until they approved them. A first
draft that follows them needs fewer rounds.

The reader is a busy boss or expert. The page is often shown in a 30-minute talk. Every word that
is not inside a figure must earn its place.

## Rules for every page

| Rule | Do | Do not |
|---|---|---|
| Figures lead | Give each step one chart, diagram or key table, plus about 3 short lines. | Explain the step in paragraphs and add a figure as decoration. |
| Detail moves, never dies | Move deeper detail to a Reference section and link to it. | Delete detail to make a step shorter. |
| Say each fact once | Keep a fact in the one place it belongs. | Repeat a chart's content as a list or table under it. |
| Skip the obvious | List only the hard terms in the glossary. | Add a people table, or define words every reader knows. |
| Plain titles | Name what happens: "Set up before coding starts". Follow with one line. | Use a clever or coded label: "Before page one", "Build half", "Call every row". |
| No sales tone | State the next step in plain words. | Pitch: "The experts' input shapes the base before Claude builds on it." |
| Glance test | Give each chart box a short, large title a reader gets in one look. | Fill a box with small, long text. |
| Main sections stay open | Show every main section in full. | Fold a main section behind a toggle. |
| One width, one type scale | Use one content width and one set of font sizes for all sections. | Let each section pick its own width or font size. |
| No empty bands | Let a figure fill the content width. Put the detail panel beside the chart. | Leave a wide blank area beside or under a figure. |
| Real links | Link a pointer to another section with a real link. | Leave a placeholder chip where a link belongs. |
| The page asks nothing | Turn an open question into a stated default, or remove it. Keep comments. | End steps with self-checks or add a question section. |
| Few takeaways | Keep at most two "Remember" callouts on a page. | Add a takeaway to every step. |
| Order by importance | Put the big picture near the top. | Leave the most important step in the middle. |
| Keep the reader's form | Change the layout only when asked to reimagine it. | Redesign a page the reader has already learned to read. |
| No housekeeping sections | Leave out "Keeping this page current" and similar. | Add a section about the page itself. |
| ASCII, short sentences | Write sentences of 20 words or fewer, in ASCII. | Use long sentences, em dashes or curly quotes. |

After any move or delete, search for leftovers: a count that changed, a link to a removed section,
a heading with nothing under it, the same fact worded two ways.

## Chart defaults

Pass these to diagram-design, or follow them when you draw the SVG yourself.

- An arrow that goes back, or shows a failure, is red and dashed.
- An arrow that moves forward, or shows a pass, is green and solid.
- A lane keeps the same colour on every page of the project. Write the lane colours down once.
- A step done by two lanes is one box that spans both lanes.
- The core step is the largest box, so a reader sees it first.
- Chart labels render at 13 px or more at a 1366 px wide window.
- No label ends with a one-word last line.
- The same chart on two pages comes from one source, so the two copies cannot drift.

## Click panel

When a chart has more detail than fits in its boxes, a click on a box shows a detail card.

- The card sits to the right of the chart, side by side, never below it.
- The card uses the colour of the box that opened it.
- The card's text comes from the Reference section, so the reader need not scroll there.
- A journey figure, such as a phase staircase, also gets Previous and Next buttons.
- When the panel shows the detail, remove the list or table that showed it before.

## Hero picture

- Write the concept as one sentence first. The owner confirms it before anything is drawn.
- Draw the real mechanism. A review loop that keeps improving is a loop, not a one-way arrow.
- The still picture for reduced motion and print tells the same story as the animation.
- Use plain CSS and SVG. Load no library and no network file.

## Project rules

These depend on who reads the page. Turn them on per project in a rules file (see below).

| Rule | Meaning |
|---|---|
| Team voice | The page says "the team", never "I" or "you". |
| Standalone | A page for the boss links to no private page and needs no other file. |
| No effort estimates | Never state how long another person's work will take. |
| No named assignments | Never write that a named person is given work. Use team wording. |
| No timeline doubt | Never write doubt about a date the boss set. Raise it in private. |
| Light rules | Keep approval and policy detail light. Heavy rules on paper read as scary. |
| Concept numbers | When a number expresses an idea (a release series), do not pin features to exact numbers. |
| Banned labels | Keep a list of labels the owner rejected, so they never return. |

## Walk spec options

`walk-build.py` builds these in. Do not patch the built page.

| Spec key | Effect |
|---|---|
| `"questions": false` | The page asks nothing: no self-checks, no decision box, no answer questions. The last section becomes Comments. |
| `"voice": "team"` | The builder's own labels drop "you": "current step", "Quick check:". |
| `"flow_chart": false` | No flow chart section. The left step list stays. |

A talk page for a team usually sets all three and uses few `takeaway` fields. `walk-check.py` then
reports `idea-takeaway-per-step` as MISS. That MISS is expected.

## Check a page

```bash
python "${CLAUDE_PLUGIN_ROOT}/skills/personal-htsw/page_taste.py" lint <page.html> --rules <rules.json> --spec <page.walk.json>
python "${CLAUDE_PLUGIN_ROOT}/skills/personal-htsw/page_taste.py" cross <page1.html> <page2.html>
```

`--rules` and `--spec` are optional. `lint` reads one page. `cross` compares pages published together.
FAIL lines must be fixed. WARN lines are guesses, so read each one and decide.

Rules file, with every key optional:

```json
{
 "voice": "team",
 "no_questions": true,
 "standalone": true,
 "no_effort_estimates": true,
 "banned": ["Before page one", "Build half"],
 "private_links": ["dev-notes", "decisions"],
 "people": ["Sam", "Lee"],
 "allow": ["My preferences"]
}
```

| Key | What to put | Example |
|---|---|---|
| `banned` | Labels the owner rejected, any case. | `["Build half"]` |
| `private_links` | A part of each private page's file name or URL. | `["dev-notes"]` |
| `people` | First names of people who must not be given work in the text. | `["Sam"]` |
| `allow` | A product or feature name that would trip a rule. | `["My preferences"]` |

| Command | FAIL rules | WARN rules |
|---|---|---|
| `lint` | `ascii-only`, `sentence-length`, `dead-link`, `empty-heading`, `folded-content`, `voice-team`, `no-questions`, `standalone`, `private-link`, `banned-label` | `takeaway-budget`, `step-needs-figure`, `step-text-budget`, `fact-stated-twice`, `effort-estimate`, `named-assignment`, `spec-drift` |
| `cross` | `shared-chart-differs` | `count-differs`, `fact-worded-two-ways` |

`spec-drift` means the walk spec holds text the built page does not show. Someone edited the page
by hand, so the next rebuild would undo that edit. Fix the spec.
