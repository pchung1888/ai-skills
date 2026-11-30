# Authoring a v2 page

How to turn any markdown (a concept, code structure, a story, a decision, numbers, a procedure) into
a v2 page. You pick who reads the page, then write one `vv` block (the drawing data) and one `think`
block (the key and the notes) per idea. `render.py` draws them. Field shapes for every type are in
`DATA-SHAPES.md`; working blocks are in `examples.json`. This file says how to choose and what to
write.

Two rules hold on every page:

- Nothing is hidden. Every figure, key and note is on the page when it opens. The only closed
  answers are in the one optional Pop quiz at the very end (section 10).
- Each point is stated once (section 9).

Two tests decide every choice below: does the drawing's shape state the message with the labels
covered, and can this reader do what they came to do (understand, decide, run the steps, review)?

## 1. Reader modes: pick the reader first

Ask two questions before you write anything: who opens this page, and what must they do on it?
The answer sets the mode. The mode switches on the page's interactive kit.

| Reader and purpose | `mode` | Kit the page gets | What you write in the markdown |
|---|---|---|---|
| The owner, learning a topic for themself | `learn` plus `quiz: true` | all visible; one Pop quiz, last | ideas with `vv` and `think`; `predict` and `check` fill the quiz |
| Boss, a decision is needed | `present` | decision boxes, a comment box per section, a Respond button | the answer first; one `ask` block per decision they own |
| Boss or client, a first draft (pitch, proposal, ad) | `draft` | the `present` kit, plus pins on any line or figure and Save revisions | the same as `present`; the reader adds the pins, you add nothing |
| Client or installer, a procedure run by hand | `runbook` | numbered steps, Copy on commands, a Done checkbox, "If it fails", Respond | one `##` per step, each with a `step` block |
| Team, a code walk | `present` | comment box per section, Respond | the structure diagram first, then real code in fences |
| Team, a report or retro | `present` | comment box per section, Respond | the answer as each idea's key; an `ask` only for a decision the team owns |

Rules for picking:

- The reader decides, not the topic. The same plan is `learn` for the owner and `draft` for their boss.
- `quiz: true` is only for a page the owner reads to learn. Never quiz a boss, a client or the team.
- Use `draft` when you expect the text itself to change after the reader sees it. Use `present` when
  the content is settled and you need answers or comments.
- A page with no reader named is `learn` with no quiz: everything visible, no kit.

### Frontmatter

The page opens with a frontmatter block, before the `# Title` line:

    ---
    mode: present
    reader: boss
    look: plain
    ---

- `mode`: `learn` (the default), `present`, `draft` or `runbook`.
- `reader`: a word or a short phrase, printed as "For: ..." under the title ("boss", "team",
  "boss and client", "whoever installs the plugin"). Never a person's or a company's name.
- `quiz: true`: adds the Pop quiz. Leave the line out on every other page.
- `look`: one name from the table below. With no `look`, a `present` or `draft` page is `plain`.

| `look` | What the page looks like | Use it for |
|---|---|---|
| `plain` | White page, black text, one accent colour, no decoration | Boss, client, every `runbook`; the safe choice when unsure |
| `spread` | Magazine spread: the figure stays pinned on the left while the text and notes scroll on the right | Team report with numbers; a long learning page read on a desktop |
| `poster` | Each idea is a poster: a huge number, the key as the one big line, the figure edge to edge | Team report or retro with few ideas, where each key is a finding |
| `redline` | Red, black and white engineering drawing sheet: framed figure, notes column, title block | Team code walk, a state machine, a technical spec |
| `trail` | Ideas sit along a trail with numbered flags; the common mistake is a "wrong turn" sign | A story told in time order: a retro, a history, a learning page |
| `deck` | Each idea is a stack of cards; every note is its own card | Learning page or team walk with several notes per idea |
| `postit` | Pinboard: the figure pinned in the middle, notes as tilted paper slips, hand lettering | the owner's own learning; an informal team page. Never boss or client |

Pick by reader first, then by content. Use one look per page.

### Two readers on one page

- Write for the reader who knows less. On a "boss and client" page that is the client, so the
  client rules below hold for the whole page.
- Set `reader:` to both ("boss and client").
- An `ask` belongs to one reader. Start its question with who answers: "Client: which desk goes
  first?"

### The `ask` block: a decision the reader owns

An `ask` block is a decision box. The reader picks an option, and the Respond button copies every
pick and comment as text they paste back to you. Put it after the idea it belongs to: paragraph,
`vv` block, `think` block, then `ask`. It is YAML, not JSON.

    ```ask
    id: pilot-start
    question: When should the pilot start?
    multi: false
    options:
      - value: january
        label: January, with two traders
        note: Recommended. The December close runs on the old screens.
        checked: true
      - value: march
        label: March, every desk at once
        note: One cutover, but no pilot feedback before it.
    ```

- `id`: lowercase words joined by hyphens, unique on the page. Keep it the same in the next draft,
  so an answer can be matched to its question.
- `question`: one decision, in the reader's words. Two decisions are two blocks.
- `options`: two to four for a single pick. Each has a `value` (short, no spaces) and a `label`.
  The optional `note` says what that choice costs or causes, in one sentence, and only when the
  source says it. `multi: true` lets the reader tick several, and such a list may be longer.
- Put your recommendation first and mark it `checked: true`. Say "Recommended" in its note with
  the reason. Leave `checked` off when you have no recommendation.
- Options come from the source. Do not invent a choice the source does not offer. Two options
  are always allowed without a source: a plain decline ("No, not now") and "Something else"
  with the note "Write it in the comment box below". When the source names the decision but no
  options, offer those two beside the one thing the source proposes. An option cannot be typed
  into; free text goes in the section's comment box.
- Write an `ask` only for a decision this reader really owns: a date, a budget, a scope, a choice
  between named options. A question to the author ("is this intended?") is not the reader's
  decision; keep it as a note. A page may have no `ask` at all. A team report often has none, and
  the comment boxes are enough.
- At most two asks under one idea, and about five on a page. More than that is a form, and the
  reader stops answering.
- When the idea's figure draws the same options (a `decision-tree`, a `comparison-table`), mark
  the same one in both: `recommended` in the figure, `checked: true` in the ask.
- An `ask` is never a quiz question. It has no right answer.
- YAML quoting, for `ask` and `step`: wrap a value in double quotes when it holds a colon followed
  by a space, or starts with a backtick, a quote, `[`, `{`, `*`, `&`, `!`, `%`, `@`, `>` or `|`.
  Example: `note: "Cost: about 4 hours."` Keep each value on one line.

### The `step` block: one step of a runbook

In a `runbook` each `##` heading is one numbered step. Do not number the headings yourself. A step
is: what to do in one or two sentences, the commands in fenced code blocks (each gets a Copy
button), then a `step` block in YAML.

    ## Back up the config file

    Copy the live config next to itself before you change anything.

    ```powershell
    Copy-Item C:\app\app.config C:\app\app.config.bak
    ```

    ```step
    done: C:\app\app.config.bak exists and has the same size as app.config.
    fails: Stop here. Do not run the next step. Send the error text with Respond.
    rollback: Delete C:\app\app.config.bak. Nothing else changed.
    ```

- `done` (required): what the person sees when the step worked. Something they can check by eye:
  a line of output, a file, a screen. "The command succeeds" fails this rule.
- `fails` (required): what to do when it did not work. Say whether to stop or to retry, and what
  to send back.
- `rollback` (optional): how to undo this one step. Leave it out when the step changes nothing.
  When the step changes something and the source gives no undo, write
  `rollback: "No undo in the source: ask the owner before you run this step."`
- The three values are plain text on one line. Inline `code` and `**bold**` work in them; links
  and lists do not.
- One action per step. A step with two commands that can fail separately is two steps.
- Every command is complete and can be pasted as it stands. A value the person must fill in is
  written `<LIKE-THIS>`, and the step text says where to get it.
- The reader has never seen the system. Name each window, file and button by what it says on screen.
- Every fact in a step comes from the source. When the source gives no way to tell that a step
  worked and nobody can be asked, write the best line a person can see, start it with
  `UNVERIFIED:`, and name the step in the closing "Not covered:" line. Never present a guess as
  the check.

Runbook conventions:

- Intro. Under the title, before the first `##`, write one to three sentences: what the runbook
  installs or changes, who should run it, and how to report back ("Tick Done on each step. At the
  end press Respond and paste the copied text into your reply."). The intro is not numbered. An
  overview drawing (a `pipeline` of the steps, a `system-map` of the machines) may follow it as
  one more paragraph with one `vv` block. A runbook needs no `think` block.
- Parts. To group steps, start each heading with the part name and a colon: "Claude: Update the
  marketplace", "Codex: Close every window". Numbering runs through the whole page.
- A step some readers skip. End the heading with the condition in brackets: "Add the marketplace
  (first install only)". The first sentence of the step says who skips it and where they go next.
- Refer to another step by its heading, never by its number. The page assigns the numbers.
- Fence language: `powershell`, `bash` or `cmd` for a shell command; `text` for anything typed
  into an app (a slash command, a search box, a form field).
- Two shells. When the steps use more than one shell or window, each step's first sentence names
  where to type: "In PowerShell:", "In the Claude Code prompt:".
- The closing "Not covered:" line is the last paragraph of the file (section 2).

### What each reader needs first

- Boss: the first section is the answer and what you need from them, in three sentences or fewer.
  The decisions follow, each with its `ask`. Background goes last. For a boss or a client this
  order beats the source's order (section 3).
- Client: plain words, no internal names, no notes about your own draft. Gloss every system name.
  Never name another client, or anything that identifies one; write "another firm". No
  `INFERRED reading:` on a client page (`present` or `draft`): confirm the fact, or leave it out
  and list it under "Not covered:". An open question the client owns is an `ask`. An open question
  somebody else owns stays off the page; put it in your hand-back message to the requester.
- Team, code walk: the first idea is the structure drawing (`system-map`, `layered-architecture`,
  `shared-base`). Later ideas quote the real lines in fenced code blocks: name the file and the
  line range in the paragraph, using the file's own line numbers, then put the lines in a fence
  with its language (`tsx`, `python`). Keep a fence under about 25 lines. The page adds a Copy
  button to every code fence in `present`, `draft` and `runbook`. To put notes on single lines,
  use a `code-pins` block instead of a fence (SKILL.md block table): `path` + `lines: a-b`, and
  `pins:` keyed by the file's own line numbers. `path` is relative to the folder you run the build
  from, so run it from the repo root for repo code. Use `code-pins` for the 2-4 lines that matter most.
  For a code walk with no clear tie-break between looks, use `redline`.
- Team, report or retro: each idea's `key` is the finding. Numbers carry their source.
- The owner, learning: the full `think` block, and quiz items that make them apply the model.

## 2. What you produce

One markdown file: the frontmatter, the `# Title`, then for each idea, in this order:

    ## Section heading
    One paragraph: the idea, in the source's own words.
    ```vv
    {"type": "...", ...}
    ```
    ```think
    {"key": "...", "shape": "...",
     "breaks": {"q": "What breaks if ...?", "a": "..."},
     "whynot": {"q": "Why not ...?", "a": "..."},
     "myth": {"wrong": "...", "right": "..."},
     "predict": {"q": "...", "reveal": "..."},
     "check": [{"q": "...", "a": "..."}]}
    ```

`key` and `shape` are required. `breaks`, `whynot` and `myth` are notes: the page shows them open,
under the figure. Write a note only when it adds something (section 9); a note you leave out
leaves no trace on the page. `predict` and `check` are quiz items: write them only on a page with
`quiz: true`. After the `think` block come the idea's code fences, then its `ask` blocks. The
page prints the code under the paragraph and the asks last. A runbook step follows the step
layout in section 1 instead.

The `vv` and `think` blocks are JSON. The `ask` and `step` blocks are YAML. ASCII only: no curly
quotes, no unicode dashes or arrows. Use single quotes inside JSON strings.

Text that is not an idea has three places, and no other:

- The intro: one to three plain sentences under the `# Title`, before the first `##`. It is
  printed under the title without a number. Say what the page covers and what the reader should
  do with it.
- The closing line: the last paragraph of the file starts with "Not covered:" (section 3).
- A sources line: one paragraph after it that starts with "Sources:".

The page prints the last two as a small footer. Every other paragraph is an idea: give it a `vv`
block, or cut it. Always set `mode:` in the frontmatter, so the page treats plain text as text.
A paragraph may hold `inline code`, `**bold**` and a "- " list. Links are not drawn.

Page length: one idea fills about one screen. "A two-page summary" means four to six ideas. When
the request gives a length, it beats the idea counts in section 3.

## 3. Split the content into ideas

- One idea is one claim a reader could repeat in one sentence. If the sentence needs "and also",
  it is two ideas.
- Follow the source's order and its headings. Do not merge sections to save space or reorder them.
  One exception: a boss or client page puts the answer and the decisions first, whatever the
  source's order. When you write a heading of your own, name the topic ("The judge", "Cost"). The key under it
  states the answer, so a heading that also states it says the point twice. The page title (the
  H1) follows the same rule: the source's title, or a topic name.
- 5 to 8 ideas for a short source. A long source keeps one idea per section.
- Keep the source paragraph as the idea text. When you have to distill (a table, a diagram, a long
  section), write one paragraph in your own words that states only what the source states.
- Skip a section that has no claim (a title page, a list of links). Do not invent an idea for it.
  A section that holds a claim is not skipped to stay under 8 ideas. End the file with one plain
  line that lists what was left out and why: "Not covered: Saving the run (file paths only)."
  Group the cuts by reason when there are several: "Not covered: left out for this reader:
  pricing, staffing. No claim of its own: the link list."
- When the source uses a term before the section that explains it, gloss it in a few words the
  first time it appears in an idea paragraph ("seat 5, the reviewer who gets no context").
- Test the split on the key: if the key needs "and", check which half the drawing shows and which
  half the notes discuss. If they differ, it is two ideas.
- A gap in the source can be an idea. "Seven of the eight cells say TO FILL" is a real message.

## 4. Write the key before you pick a type

The `key` is the one sentence the reader should be able to say afterwards. The page prints it as
the idea's headline. Write it first, then ask what kind of statement it is. The type follows from
the kind of statement, never from the topic.

- Weak key: "The system has five layers." Strong key: "Most of the system sits below the pages:
  about 1,220 stored procedures under about 380 pages."
- A key that names one thing (one switch, one shared table, the row that stays) tells you where the
  accent goes.

## 5. Pick the type whose shape says the message

Find the row that matches the key's kind of statement. Check the never-use column. If it applies,
take the runner-up.

| The key says | Type | Never use it when | Runner-up |
|---|---|---|---|
| "If X then this path, else that path" (a switch, a router, a rule with cases) | `fork` | the cases differ by time, not by a condition | `decision-tree` |
| "It repeats: the last step leads back to the first" | `cycle` | the items do not cause or follow each other | `converge` |
| "Several things all rest on one shared X" | `shared-base` | each thing has its own copy of X | `layered-architecture` |
| "A is inside B is inside C" (scope, trust boundary, wrapping) | `nested` | the containment is not literal; an exception has to show | `layered-architecture` |
| "A sits on top of B" (a stack, zones, a priority order) | `layered-architecture` | the message is flow or a choice | `pipeline` |
| "These parts talk to each other like this" | `system-map` | there are more than about 9 parts, or one path is the point | `fork`, `pipeline` |
| "Steps in a fixed order, some with a gate" | `pipeline` | the source gives no order | `converge` |
| "This happened, then this" (dates, versions, commit order, a time window) | `timeline` | the items are not ordered in time | `pipeline` |
| "It was like this, now it is like that" | `before-after` | the rows do not match one to one | `venn` |
| "These overlap here and differ there" (also: same set or not) | `venn` | one side replaces the other | `before-after` |
| "Several independent causes or tests bear on one thing" | `converge` | they have an order or cause each other | `cycle`, `pipeline` |
| "One number is the story" | `big-number` | the point is a comparison of three or more values | `chart` |
| "These magnitudes compare like this" | `chart` | you would have to invent a value | `big-number` |
| "Two measured axes place the items" | `quadrant` | either axis has no real values, or the reader must read every dot's label to get the point | `chart` |
| "Who has what" where the holes are the message | `matrix` | every cell would be the same | `converge` |
| "Options, each with a pro and a con" | `comparison-table` | the page already has a grid | `decision-tree` |
| "One question, a few answers, one recommended" | `decision-tree` | the answers are paths of a running system | `fork` |
| "The long way round against the short cut" | `two-routes` | the two routes do not share both end points | `before-after` |
| "Work passes between people, and the handoff is the claim" | `swimlane` | one actor does it all, or it is really a switch | `cycle`, `fork` |
| "Each step builds on the last and can be undone" | `staircase` | the source gives no undo per step | `timeline` |
| "A person's experience dips here" | `journey` | the source gives no feeling per stage | `timeline` |
| "We ruled these out, this was the cause" | `debugging-trail` | every check confirmed a cause | `pipeline` |
| "Setup, trouble, turn, result" | `story-spine` | the story returns to its start | `cycle` |

Rules that override the table:

- A switch is never a straight line. A loop is always a drawn ring. Shared means one slab.
- Never invent order. A row, a ring, a stack of numbered steps and a set of nested rings all claim
  an order. If the source lists items without one, use `converge`, `venn` or `matrix`.
- Never invent facts to fill a required field. No positions for a `quadrant`, no feelings for a
  `journey`, no undo for a `staircase`, no values for a `chart`. If the field cannot be filled from
  the source, the type is wrong.
- If one item is an exception, the drawing must show the exception (a `gaps` cell, a `door`, a
  `same` row, a `focal` force). A shape that gives the exception the same style as the rest hides
  the point.
- The shape must say the point with the small labels covered. Four bars of 6, 1, 1 and 1 say
  "one is bigger", not "six of nine held": that is a `big-number` with a `grid` of nine cells. Ten
  labelled dots say nothing until each label is read: that is a `chart` in rank order.
- When the reader asked for a particular shape, draw it, make it as truthful as it can be (no
  accent, no exit, where those would add a claim), and add the literal drawing as a second block.
- `router-map` and `loop` are older forms of `fork` and `cycle`. Use `fork` and `cycle` on a new page.
- No type fits exactly? Two common cases. Code that wraps other code (middleware, a hook round a
  call) is `nested`, outer wrapper first, when every call really passes through each ring; else a
  `pipeline` with the wrapper as a guarded step. A translation table (this name maps to that one)
  is a `before-after` with matching rows, or a `matrix` with text cells when there are three or
  more columns. Say in `shape` what you bent.
- Phone drawing beats the table. The types without one (DATA-SHAPES.md: swimlane, staircase,
  router-map, journey, learning-path, story-spine, debugging-trail, loop, annotated-screenshot) make
  a phone reader swipe sideways. When the table points at one of them, take its runner-up. Use the
  listed type only when every runner-up would need an invented order or fact, and say so in `shape`.
  For "work passes between three or more hands" that means `cycle` when it returns to its start,
  else `pipeline` with the hand named in each step label, or a `system-map` of the hands when the
  claim is who may hand work to whom.
- A shared bar, a rejoin, a return arrow and an exit are claims too. Leave `shared` out of a `fork`
  when the source does not say the branches end in the same place.

## 6. Spread caps

- No type on more than a quarter of one page's ideas, rounded up (21 ideas: 5; 6 to 8 ideas: 2).
- At most one grid form per page among `matrix` and `comparison-table`, two on a page of 12 or more.
- `swimlane`, `staircase` and `comparison-table`: at most twice per page, only where they win.
- When the cap forces a change, change the idea whose runner-up loses least. Never bend a type to
  a message it does not carry in order to add variety.

## 7. Fill the block

- Labels come from the source's words. About 30 characters, 40 at most. Put detail in `note`.
  A label must fit without being cut; if it will not, shorten it, do not rely on wrapping.
- Do not repeat the same sub-label on several items ("each release" three times). Say it once, in
  the `center`, `note` or `caption`.
- Accent: put `focal`, `live`, `recommended`, `changed`, `callout` or `accent` on the node the key
  sentence names. If the key names none, accent none. An accent by position is a defect.
  DATA-SHAPES.md says how each type takes its accent and how to leave it off. A `decision-tree`
  with no recommended answer simply has no `recommended`; that is the neutral drawing.
- Use the numbers the source gives and say where they come from in `source`. A derived number
  (a midpoint, a sum) is allowed only when the `shape` field says how it was derived.
- Empty is blank. Use `null` for an empty matrix cell and `gaps` for the empties that matter.
- Prefer few parts. Drop a part that carries none of the message and say so in `shape`.
- `caption` is optional and is printed under the figure in every mode. Put nothing essential only
  there. The message belongs in the shape; a caption may add one qualifying fact, and it never
  repeats the key. A `chart` cannot draw a threshold line: give the threshold its own bar
  ("Limit") or state it in the caption.
- A fact from general knowledge, not from a file, is allowed on a learning page. Write
  `"source": "General knowledge"` where the type has a `source` field. Use only numbers and dates
  you are sure of; leave out the ones you are not, and say so under "Not covered:".

### When to add a second drawing

One block per idea is the rule. Add a second block only when:

- the reader asked for one shape and another shape is the literal one (put the requested one first
  and make the `whynot` ask which is true), or
- the idea has two messages that no one shape holds, and splitting it into two ideas would break
  the source's structure.

## 8. The think block

`key` - one sentence, a full claim, with the number or the name in it. It is the idea's headline.

`shape` - one or two sentences for a reviewer: how the drawing alone says the key, where the accent
is and why, and every part you derived, added or left out. This holds for flow types as much as
for numbers: a rule dropped from a `decision-tree`, a leaf worded beyond the source, a lane merged,
a step omitted from a `pipeline` are each named here. The page does not print it.

The three notes are printed open under the figure, as a short list of questions with their
answers. The reader sees the question and the answer together, so write each one to be read, not
guessed at.

`breaks` ("What breaks if") - remove or change one real part; the answer names the concrete
failure and who meets it.

`whynot` ("Why not") - the alternative a competent engineer would actually propose, and the real
reason against it.

`myth` ("Common mistake") - a belief a smart newcomer would hold after a first read, and the
sentence that corrects it.

`predict` and `check` are quiz items. They are not printed in the idea. Section 10 covers them.

Which notes to write, by reader:

- The owner, learning: all three, when each adds something.
- Team: the notes a reviewer would raise. Usually `breaks` and `whynot`.
- Boss or client: at most one per idea, and only the one that changes what they decide or do.
  A boss page with three notes under every figure buries the decision. An idea with no note at
  all is fine: `key` and `shape` alone make a complete `think` block.

Rules for every answer:

- State facts from the source only. No invented numbers, names or behaviour.
- When the source does not say, do not stop there. Give the most likely reading, labelled
  `INFERRED reading:`, with its basis in one clause, then the question to put to the author. A bare
  "the source does not say" is allowed only when no reading is more likely than another.
- No forward references. An answer may use this idea and earlier ideas. If a later idea adds
  something, state the fact in full and say "a later idea adds", never "see idea 7". Name another
  idea by its heading, never by its number.
- An answer must agree with every other idea on the page. Reread the neighbours before you finish.
- Two to four sentences per answer. Sentences of 20 words or fewer.

## 9. State each point once

A reader who meets the same answer in the headline, the paragraph, the caption and a note stops
reading. Each idea says its point in three places, and each place has its own job:

1. The headline (`key`): the answer, in one sentence.
2. The figure: the same answer as a shape. Its labels name the parts; they do not restate the key.
3. The short why (the paragraph): the facts behind the answer, in the source's words.

Everything else must add something new:

- A note that restates the key, the paragraph or another note is filler. Leave it out. A `myth`
  whose `right` is the key reworded is the usual case.
- `breaks` and `whynot` must have different answers. If they come out the same, keep the stronger.
- The section heading names the topic and the key states the answer. Do not write the answer in both.
- Do not open the paragraph with the key's sentence. When the source paragraph already is that
  sentence, shorten the key to the claim and let the paragraph carry the detail.
- A number appears with its source once. Later mentions use the number alone.
- Name the thing, never "the input" or "the source text". Say what it is: "the draft", "the
  review", "the retro", "`run_state.py`", "the skill". The reader has no file called "the input".
  Pick one name per page and repeat it.
- Say who must answer an open question: "ask the platform team", "ask the author of the skill".
  On a client page, an open question the client owns becomes an `ask` block, not a note.

## 10. Quiz items (only with `quiz: true`)

The Pop quiz is one section at the end of the page. It lists each idea's `predict`, then its
`check` items, in idea order. Each item is a question with its answer closed until the reader opens
it. The reader has already read the whole page, so an item that asks for a sentence from the page
is recall and teaches nothing. Every item must make the reader apply the model to a case the page
did not show.

`predict` - one question per idea, with a `reveal`. `check` - one or two more, each with an `a`.
The quality bar is the same for both:

- The reader can reason to an answer from the page plus what the question states. A pure guess
  ("how many of the nine survived?") fails.
- The answer is not the obvious one, or the obvious answer is wrong for a stated reason.
- The reader commits to something checkable: a number, a choice, a short list, an order.
- Good forms: a concrete case ("switched on Monday, switched back Wednesday: where is Tuesday's
  data?"), a changed number, a fault to locate, a consequence ("if payoff were equal, what order
  results?"), a case where two instincts disagree (a secret found in a file the change did not
  touch: in scope or not?).
- Too-easy test: would a senior engineer answer correctly within five seconds, from instinct or
  from the key? Then it fails. Add the constraint that makes the instinct wrong, or move to the
  case where the rule bites. "Should reviewers see each other's findings?" fails (everyone says
  no). "Reviewer 3 finds the same defect as reviewer 1: is that a waste or a signal, and what
  would sharing have cost?" passes.
- "Which of A, B or something else?" fails: "something else" is always the answer.
- "What may start?" and "who pays?" are recall and fail the bar.
- The reader can verify the answer against the idea's drawing: a marked node, a bar, a gap, a count.
- The `reveal` or `a` gives the answer, the reason, and what the likely wrong answer missed. Its
  reason must come from the source or carry the `INFERRED reading:` label.

Anti-spoiler, inside the quiz only. The quiz is the one place answers are closed, and all its
questions are visible together:

- A question must not contain its own answer.
- Read all the quiz questions as one list. No question may state a fact that another item asks for.
  ("The outsider who sees no context" in one question answers a later one.) Move the fact into the
  answer, or reword the other question to a harder case.
- A question carries the facts of its own case. Example times and amounts you invent for a worked
  case are fine when the question says they are an example ("a sale ends at 8:00") and the source's
  rule is what is being tested.
- An answer may not bring in a new real-world fact. It follows from the page plus the case the
  question states. A fact worth teaching belongs in an idea, not in a quiz answer.

Nothing outside the quiz is written to hide an answer. Headings, keys, paragraphs, captions and
notes say what they mean.

## 11. Check your page before you finish

1. Is the frontmatter there, with the `mode` and `reader` that fit who opens the page?
2. Cover every label: does the shape still say the key? If not, repick the type.
3. Is every arrow, order and containment in the drawing stated by the source?
4. Is the accent on the node the key names, and nowhere else?
5. Count types per page against the caps. Count grids. Does every type have a phone drawing?
6. For each idea, read the heading, the key, the paragraph, the caption and the notes in a row.
   Is any point said twice? Does any line say "the input"?
7. Does any answer stop at "the source does not say" without a labelled reading?
8. Does any answer cite a later idea, cite an idea by number, or disagree with another idea?
9. Does `shape` name every part derived, added or left out? Is every unlabelled reason sourced?
10. Is there a closing "Not covered:" line, and is each term glossed where it first appears?
11. `present` or `draft`: is each `ask` a decision this reader owns, with options from the source
    and a unique `id`? Does a boss page open with the answer?
12. `runbook`: does every step have a `done` the person can see and a `fails` that says stop or
    retry? Can every command be pasted as it stands?
13. `quiz: true`: is each item reasoned to, not recalled from the page? Does any question answer
    itself or another item? No quiz fields on any other page.
14. Parse every `vv` and `think` block as JSON and every `ask` and `step` block as YAML. Scan for
    non-ASCII characters. Check label lengths.
15. Build the page: `python <skill folder>/md-to-html.py <page>.md --style v2`. The frontmatter
    sets the mode and the look. A bad block stops the build with a message that names the type and
    the field. `--check` is for the default style only; for v2 a clean build is the check.

## 12. Worked examples

The three examples are written for a learning page with `quiz: true`, so each `think` block carries
`predict` and `check`. On any other page, leave those two fields out and keep the rest.

### Code structure

Idea: "Three screens save an order: the web form, the import job and the phone app. All three call
`save_order`, and it is the only code that writes the Orders table."

Key: "Three callers share one function, and that function is the only writer of the Orders table."

Bad pick: `pipeline` (web form, save_order, Orders table). It draws one caller's path as three
steps and hides the point, which is that the other two callers go through the same place. A
`system-map` is closer but gives the shared function no more weight than its callers.

    ```vv
    {"type": "shared-base",
     "columns": [{"title": "Web form", "parts": ["calls save_order"], "state": "new"},
                 {"title": "Import job", "parts": ["calls save_order"], "state": "new"},
                 {"title": "Phone app", "parts": ["calls save_order"], "state": "new"}],
     "base": "save_order: only writer of Orders"}
    ```
    ```think
    {"key": "Three callers share one function, and that function is the only writer of the Orders table.",
     "shape": "Three columns stand on one slab. The slab is the function; no column reaches the table by itself.",
     "predict": {"q": "A new rule says an order needs a customer number. Three screens save orders. In how many places do you add the check?", "reveal": "One, in save_order. All three screens call it, and nothing else writes the table."},
     "breaks": {"q": "What breaks if the import job writes rows with its own INSERT to go faster?", "a": "The table has a second writer. A rule added to save_order no longer holds for imported orders, and nothing in the other two screens shows it."},
     "whynot": {"q": "Why not let each screen validate its own input?", "a": "Three copies of each rule, which drift apart. The source keeps one writer so that a rule is stated once."},
     "myth": {"wrong": "The phone app is a separate system with its own save.", "right": "It is a third caller of the same function."},
     "check": [{"q": "Bad rows show up in Orders, and only on days the import job ran. By this model, where can the fault be?", "a": "In what the import job passes to save_order, or in a write that does not go through it. The second would mean the 'only writer' claim is no longer true."}]}
    ```

### Decision

Idea: "An invoice over 10,000 needs a manager's approval before it posts. Any other invoice posts at
once. Both end in the same ledger."

Key: "One threshold splits invoices into an approved path and a direct path, and both land in one
ledger."

Bad pick: `swimlane` (clerk, manager, ledger). It draws every invoice passing the manager's lane,
which is the round 1 failure: a switch drawn as a straight line. A `decision-tree` shows the split
but not that the paths rejoin.

    ```vv
    {"type": "fork", "question": "Total over 10,000?", "input": "An invoice",
     "branches": [{"label": "yes", "result": "Manager approves, then it posts", "live": false},
                  {"label": "no", "result": "Posts at once", "live": false}],
     "shared": "The same ledger", "accent": "shared"}
    ```
    ```think
    {"key": "One threshold splits invoices into an approved path and a direct path, and both land in one ledger.",
     "shape": "One line into a diamond, two paths out, one bar where they rejoin. The accent is on the bar: the ledger cannot tell which path a row took.",
     "predict": {"q": "Large invoices need a manager's approval and small ones do not. Looking only at the ledger afterwards, can you tell which invoices were approved?", "reveal": "Not from the ledger as described: both paths end in the same ledger and the source names no mark. The approval lives on the path, not in the result."},
     "breaks": {"q": "What breaks if a 30,000 invoice is entered as three invoices of 10,000?", "a": "Each one is not over the threshold, so each posts at once. The rule tests one invoice, not a customer's total."},
     "whynot": {"q": "Why not send every invoice to the manager?", "a": "INFERRED reading: volume. The source gives no reason; a threshold exists so that the manager sees only the invoices worth the time. Ask the author how 10,000 was chosen."},
     "myth": {"wrong": "Approved invoices go to a separate ledger.", "right": "Both paths end in the same ledger."},
     "check": [{"q": "An invoice of exactly 10,000 arrives. Which path?", "a": "The direct one. The rule says over 10,000."}]}
    ```

### Numbers

Idea: "After the index was added, the slowest requests improved a lot: the 95th percentile fell
from 2.4 s to 0.9 s. The median barely moved, from 0.40 s to 0.38 s."

Key: "The index fixed the slow tail, not the typical request: p95 fell from 2.4 s to 0.9 s while
the median stayed near 0.4 s."

Bad pick: `big-number` with 0.9 s. One figure drops the median, and the median not moving is half
of the message. A `before-after` with two rows states both pairs but hides their sizes, so 2.4
against 0.4 is not seen.

    ```vv
    {"type": "chart", "unit": "seconds",
     "series": [{"label": "Median before", "value": 0.40}, {"label": "Median after", "value": 0.38},
                {"label": "p95 before", "value": 2.4}, {"label": "p95 after", "value": 0.9}],
     "callout": "p95 after", "source": "Load test, before and after the index"}
    ```
    ```think
    {"key": "The index fixed the slow tail, not the typical request: p95 fell from 2.4 s to 0.9 s while the median stayed near 0.4 s.",
     "shape": "Four bars on one scale. The two median bars are short and equal; the two p95 bars are tall and unequal. The marked bar is p95 after.",
     "predict": {"q": "An index is added to a table and a load test is run again. Which do you expect to move more, the median request time or the slowest 5 percent, and why?", "reveal": "The slowest 5 percent. The typical request was already fast, so it had little to gain; the slow ones were the queries that scanned."},
     "breaks": {"q": "What would you wrongly conclude from the median alone?", "a": "That the index did nothing: 0.40 s to 0.38 s. The gain is in the requests the median does not describe."},
     "whynot": {"q": "Why not report the average?", "a": "An average mixes the two groups into one number that describes neither. The source reports the median and the 95th percentile so each group can be seen."},
     "myth": {"wrong": "Every user got faster pages.", "right": "The typical request barely changed. The users who had the slow requests are the ones who gained."},
     "check": [{"q": "After a second change the median is 0.2 s and the 95th percentile is 2.0 s. Better or worse for the users who complained?", "a": "Worse. Complaints come from the slow tail, and it went up while the typical request went down."}]}
    ```
