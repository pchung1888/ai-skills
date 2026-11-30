# v2 data blocks

A v2 diagram shows structure only when the author supplies it. Put a fenced `vv` block right after
the paragraph it belongs to. The block is JSON (YAML also works when PyYAML is installed) with a
`type` field and the fields below. `shapes.py` draws it. A paragraph with no block still gets a
picture, but that picture only cuts the sentence into boxes.

    The order goes from the counter to the baker and back.

    ```vv
    {"type": "pipeline", "input": "Order", "steps": ["Mix", "Proof", "Bake"], "output": "Bread"}
    ```

Rules for the author:

- Write the block from the idea's own words. Keep each label under about 40 characters.
- One block per type. Two blocks after one paragraph give that idea two drawn candidates.
- A type you wrote a block for is listed first on the option sheet.
- A list item that needs only a label may be a plain string.
- `"focal": true` marks the one item the accent color goes to, where a type has no better rule.
- A missing required field stops the build and the message names the type; an unsupported key is refused the same way.

A complete, working block for every type is in `examples.json` (same folder), under the type's name.
Copy one and edit it; each entry already carries its `"type"`.

Counting: every number that points at an item (`now`, `focal` on a timeline, `bracket.from` and
`bracket.to`, `changed`, `current`, `gaps`, loop `from` and `to`) counts from 1.

Accent: each type has one way to mark its item (the table says which). Leave that field out and
nothing is accented, with one exception: `nested` accents the innermost ring unless `focal` names another.
An accent value that matches nothing (a `when` text in a fork's `accent`, a label in a timeline's `focal`)
is not an error: the figure is drawn with no accent. Check the built figure when you set one.

## Fields per type

A field marked *(optional)* may be left out; a block without it draws as before. Every other field is required: a block without it
stops the build with a message that names the type. A key a type does not list is refused too, never dropped.

| Type | Fields |
|---|---|
| `timeline` | `events`: 3 to 12 of `{time, label}`. `now` *(optional)*: number of the current event, from 1; it adds "(now)" to that event's time. `focal` *(optional)*: number of the accented event, from 1 (never a label); with no `focal` the `now` event is accented, and with neither none is. `bracket` *(optional)*: `{from, to, label}`, event numbers from 1, one labelled brace over that range. |
| `swimlane` | `lanes`: names. `steps` in order: `{lane, label, gate}`; `gate: true` *(optional)* is a step a person must approve. `loops` *(optional)*: `{from, to, label}` with step numbers from 1. |
| `before-after` | `before` and `after`: `{title, points}` with matching points. `changed` *(optional)*: number of the point that changed most. |
| `matrix` | `rows`, `columns`: names. `cells`: one list per row; `true` draws a dot, `false`, `null` and `""` draw a blank cell, other text is shown. `gaps` *(optional)*: `[[row, column], ...]`, **counted from 1**, shades a meaningful empty cell; a cell outside the grid is an error that names the type. `note` *(optional)*. |
| `layered-architecture` | `layers` top to bottom: `{name}` plus *(optional)* `note`, `text`, `parts`, `states`, `focal`, `weight`, `open`. `releases` *(optional)*: column names. `states`: one of `old`, `mixed`, `new`, `same` per release. With no `releases`, give `parts` or `text` per layer. |
| `journey` | `person`. `stages`: 4 to 8 of `{label, does, feeling, touchpoint}`; `feeling` is 1 (bad) to 5 (good); `does` and `touchpoint` are *(optional)*. |
| `comparison-table` | `columns`: 2 or more options. `rows`: `{label, cells}`, one cell per column. `recommended` *(optional)*: a column name. `reason` *(optional)*. |
| `chart` | `series`: `{label, value}`. `unit`, `callout` (the label to mark), `source` are all *(optional)*. `limit` *(optional)*: `{value, label}` draws a dashed threshold line, for example `{"value": 131, "label": "131 electoral votes to win"}`. |
| `staircase` | `steps` in order: `{label}` plus *(optional)* `adds`, `undo`. `goal` *(optional)*. `current` *(optional)*: number of the step reached. |
| `router-map` | `input`. `switch`: `{label, rule}`. `branches`: 2 to 4 of `{label}` plus *(optional)* `when`, `note`, `live`; `live: true` is the path in use. `shared` *(optional)*: the part every branch ends in. |
| `decision-tree` | `question`. `answers`: 2 or 3 of `{label, outcome}` or `{label, question, answers}`, 3 levels at most. `recommended: true` *(optional)* on an outcome is the only accent; a tree with no `recommended` is drawn neutral, which is right when the source recommends nothing. |
| `debugging-trail` | `symptom`. `checks`: 3 to 8 of `{test, result, verdict}`; verdict is `ruled out` or `confirmed`. `cause`. `fix` *(optional)*. |
| `learning-path` | `topics` in order: `{label}` plus *(optional)* `after`, `time`, `needs`; `needs` names an earlier topic when it is not the one before. |
| `story-spine` | `beats`: 4 to 6 of `{label, text}` plus *(optional)* `quote`; labels such as setup, trouble, turn, result, meaning. |
| `system-map` | `parts`: 4 to 12 names, or `{name}` plus *(optional)* `note`. `links` *(optional)*: `{from, to, label}`, by part name. `focal` *(optional)*: the name of the part the idea is about. `zones` *(optional)*: 2 to 4 column names, left to right; then every part is `{name, zone}` with a zone from that list. Example: `"zones": ["Browser", "Server"], "parts": [{"name": "Form", "zone": "Browser"}, {"name": "API", "zone": "Server"}, ...]`. |
| `loop` | `stages`: 3 to 6 names. `start`, `end`, `gate` (a stage name), `exit` (the stage it leaves from) are all *(optional)*. |
| `annotated-screenshot` | `image`: path or URL. `marks`: 3 to 7 of `{x, y, text}`; x and y are percent of the image. `width`, `height` of the image *(optional)*. |
| `pipeline` | `steps`: 3 to 7 of `{label}` plus *(optional)* `guard`, `focal`. `input`, `output` *(optional)*. |
| `fork` | `question`, `input`. `branches`: 2 or 3 of `{label}` plus *(optional)* `when`, `result`, `live`. `label` names the branch (the box); `when` is the condition written on the path into it ("yes, small") and may be left out when the label is the condition ("yes"). `result` is what happens on that path. Accent one branch with `live: true` on it, or with top-level `accent` set to that branch's `label` (never its `when`); `accent: "shared"` accents the shared box instead. `shared` *(optional)*: one wide box every branch ends in. |
| `cycle` | `stages`: 3 to 6 of `{label}` plus *(optional)* `note`, drawn round a circle with an arrow from the last back to the first. `center`: the point of the loop. `exit` *(optional)*: `{from, label}`, an arrow leaving the ring from the stage named in `from`. |
| `shared-base` | `columns`: 2 to 4 of `{title}` plus *(optional)* `parts`, `state`; `state` is `old`, `mixed` or `new` (old is hatched). `base`: the one slab under every column. `note` *(optional)*. |
| `big-number` | `value`, `label`. `unit`, `source` *(optional)*. All *(optional)*: `compare`: `{value, label}`, drawn smaller beside the value (a number to set it against). `from`: `{value, label}`, drawn before the value with an arrow (it was this, now it is that). `points`: a few short lines beside the figure. `grid`: `{total, blank, blank_label}`, a row of `total` cells with `blank` of them empty. Any combination draws; for a figure that reads at a glance use one of `compare` or `from`, and one of `points` or `grid`. |
| `two-routes` | `start`, `end`. `long`: `{label, stops}` is the grey winding chain. `short`: `{label, stops}` is one bold line with few stops. |
| `venn` | `sets`: 2 or 3 of `{label}` plus *(optional)* `items`. `overlap`: the text for the shared part. |
| `quadrant` | `x` and `y`: `{label}` plus *(optional)* `low`, `high`. `points`: `{label, x, y}` plus *(optional)* `focal`, with x and y from 0 to 100 (y up). `names` *(optional)*: four quadrant names (top left, top right, bottom left, bottom right), drawn faintly in the corners. A label that had to move gets a leader line to its dot. |
| `nested` | `rings`: 2 or more (3 or 4 read best), outer to inner, each `{label}` plus *(optional)* `note` and `door`. `focal` *(optional)*: the `label` text of the ring to accent (a string, not a number); with no `focal` the innermost ring is accented. Top-level `door: {label}` *(optional)*: the way in, one opening and an arrow through the outer ring. A ring's own `door: {label}` *(optional)*: an exception to that ring's wall, drawn as an opening in it with the label beside it. |
| `converge` | `center`: the thing under pressure, drawn in the accent. `forces`: 3 to 7 of `{label}` plus *(optional)* `note` (or a plain string), round it at equal angles, one straight arrow each into the center, nothing between them. `focal: true` *(optional)* on a force moves the accent to it. `layout: "row"` *(optional)* puts the forces in one row. `note` *(optional)*. |

Types **with** a phone (320 wide) drawing, 18 of them: `before-after`, `big-number`, `chart`, `comparison-table`, `converge`, `cycle`,
`decision-tree`, `fork`, `layered-architecture`, `matrix`, `nested`, `pipeline`, `quadrant`, `shared-base`, `system-map`, `timeline`,
`two-routes`, `venn`. Types **without** a phone drawing, which scroll sideways on a phone: `swimlane`, `staircase`, `router-map`, `journey`,
`learning-path`, `story-spine`, `debugging-trail`, `loop`, `annotated-screenshot`, and the style 4 bold figures. Prefer a type with one
when the reader opens the page on a phone.

## Styles

Every figure has styles 1 (hairline), 2 (filled) and 3 (accent fill on the focal item).
Four types also have style 4, a bold redraw. It appears only when the idea has a data block.

| Type | Style 4 | What the reader can do |
|---|---|---|
| `layered-architecture` | isometric stack: one plate per layer, one segment per release | read it; the plates pull apart once |
| `router-map` | Sankey fork with a switch: the wide band is the live path | press a branch button to move the band |
| `staircase` | isometric staircase climber: a marker stands on the current step | press Previous or Next |
| `swimlane` | played as a run: approvers above the line, the work below | pick a run, press Play, read how many steps ran again |

Pin a style with `--pins`: `i<idea number>-<type>-<style>`, for example `i2-swimlane-4`.
Choose style 4 when the idea is about change over time, a switch, progress or rework. Choose style 3
when the reader only needs the one focal item.

Not drawn yet: timeline spans and rules, a second chart series, parts inside a layer drawn as
boxes, a swimlane repeat frame, a two-ring loop.

Any block may carry `caption`: a reader page (learn, present, draft, runbook) prints it under the figure; with no `caption` the figure has none.

Field notes: a `layered-architecture` layer may carry `text`, `note` and `parts` together (parts become boxes in the bar; text joins the note). `matrix` cells may be text. A `fork` with no `live` branch accents none. A `cycle` with no `exit` draws no exit arrow. A second block after one paragraph is drawn smaller below the first.

## Fields added in the round 2 fix pass

A key a type does not list here (or above) is refused with an error that names it; `shapes.FIELDS` is the list.

| Type | Field | Drawing |
|---|---|---|
| `layered-architecture` | layer `weight`, `open: true` | Band height follows weight; an open band is thin and dashed. |
| `cycle` | `entry: {label, note}`, `focal`, `exit` optional | One arrow into the first stage; accent only on the `focal` stage. |
| `nested` | `door: {label}`, `focal` | One opening and arrow in the outer ring; accent on the `focal` ring. |
| `system-map` | `zones`, part `zone` | One dashed column per zone; link labels sit in pills that slide off collisions. |
| `fork` | `accent: "shared"` or a branch label | Accent the shared bar or that branch; a branch with no `when` has no edge label. |
| `shared-base` | `span` | One band across every column above the slab. |
| `timeline` | `focal`, `bracket: {from, to, label}` | Accent that event; one labelled brace over the range. |
| `converge` | 3 to 7 forces | Equal angles, one arrow each. |
| `big-number` | `points`, `from: {value, label}`, `grid: {total, blank, blank_label}` | Lines under the figure; from-value, arrow, value; a row of cells with some empty. |
| `pipeline` | step `focal`, `gates: "open"` | Gate bars drawn open, nothing accented. |
| `before-after` | `same`, `accent: "same"` | A row that stays is joined by a bar labelled "stays". |
| `decision-tree` | `outcome` list, several `recommended` | Stacked chips in one leaf; every recommended leaf accented. |
| `matrix` | cell `null`, `gaps: [[row, col]]` | Blank cell; gap cells shaded. |
| `venn` | `states: [{title, items: [[set 1 items], [set 2 items]]}]` | The same circles once per state. |

On a learning page the 18 types in `shapes.NARROW` are also drawn as a 320 wide phone layout (`svg.vv-narrow`);
learn.css shows it under 700 px. The other types keep one wide drawing and scroll sideways on a phone.

## Fields added in round 3

| Type | Field | Drawing |
|---|---|---|
| `converge` | force `focal: true`, `layout: "row"` | The focal force and its heavier arrow take the accent and the center goes neutral; `row` puts every force in one row above the center. |
| `nested` | ring `door: {label}` | An opening in that ring's left wall with its label beside it (an exception to that wall). The top-level `door` stays as is. |
| `big-number` | (layout) | With `points` or `grid` the figure sits in the left half and the points or cells in the right half, centered on each other. |

Phone layouts added in round 3: `matrix` is a grid of marks (turned on its side when it has more than 5 columns, with vertical
heads; text cells longer than 3 characters keep the stacked cards); `fork` shows 2 branches side by side or 3 indented, edge labels in
pills; `system-map` and `decision-tree` show every link label or answer in a pill; `cycle` of 3 to 5 stages is a ring with curved
arrows (6 stages, or an exit from a middle row, keeps a list). The picker (`typepicker.RANKED`) now names every shape.
