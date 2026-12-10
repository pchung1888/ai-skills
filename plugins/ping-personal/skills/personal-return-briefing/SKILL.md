---
name: personal-return-briefing
description: Use when the user comes back to work done while they were away - /personal-return-briefing, "brief me", "what changed while I was away", "I'm back", "return briefing" - or when personal-big-project reaches its FINAL step and must leave a page for their return. Not for a mid-run status report (personal-big-project tick reports) or a PR description (personal-pr-briefing).
---

# Return briefing

The user returns after a run said PASS and finds the breaks only by using the result. This skill gives
their first minutes a fixed path: read one page, test three things by hand, compare old and new, score.
A script gathers the facts. You write only the three test steps and the walkthrough.

## Two triggers

| Trigger | What you do |
|---|---|
| big-project FINAL, before CLOSE | Build the page and render it. Put its path in the closing phone message. No walkthrough: The user is away. |
| `/personal-return-briefing [state-dir or git ref]` | Build the page if it is missing. Give a 5-line chat summary and the link. Then start the walkthrough. |

## Build the page

1. Gather the facts. Use `--state-dir` for a big-project run, or `--base <git ref>` for other work:
   `python ${CLAUDE_SKILL_DIR}/scripts/gather.py --state-dir <state-dir> --out <state-dir>/BRIEFING.md`
   Example for other work: `python ${CLAUDE_SKILL_DIR}/scripts/gather.py --base main --out BRIEFING.md`
2. Replace the three `<ACTION>` lines under "Test it yourself". When the work is an app a person starts,
   step 1 is always: in a new terminal, start it exactly as the README says and sign in once (a past owner
   hit a README startup failure that no run check had tried). Steps 2 and 3, or all three for other work, are
   the riskiest changes. Each step names the action, the exact thing to look at, and the expected result copied
   from the run evidence. Never write "should work". If no evidence gives the result, write "UNKNOWN - no evidence".
3. Add a proof link (evidence/, proof/ or a diff path) to each line of the "What changed" list in section 1.
   The file list below it needs no links: gather.py lists files one by one up to 30, and past that one line per
   top folder, leaving out evidence, proof, scratch and binary files (it counts them on one line).
4. Render with personal-md-to-html: `BRIEFING.md` to `BRIEFING.html` in the same folder. Write no new HTML or CSS.

The page has four sections, always in this order:

1. `## Verdict and what changed` - the verdict line first. "NOT DONE:" leads the page when the verdict is FAIL or STOPPED.
2. `## Test it yourself` - exactly 3 numbered steps.
3. `## Old vs new` - a link to big-project's `fidelity/index.html` side-by-side page when the run has one,
   then `<name>.old.png` / `<name>.new.png` pairs only when both files exist. Otherwise "no baseline captured".
4. `## Decided while you were away` - the STATUS.md decisions table, copied as it is.

Never edit the script's facts. If a fact looks wrong, say so in chat and leave the line as gathered.

## The walkthrough (on-demand trigger only)

Use the reply shape of personal-copilot-talk: one test step per reply, bold-headed blocks, a "Tell me:"
block last. Give step 1. The user reports what they saw. Check their report against the expected result in the
page before you give the next step. A mismatch is a finding: say STOP, record it, then ask how to go on.

After step 3, ask two things: a 1-5 score, and what they had to catch themselves.

## Capture the score

| Work | Where the score goes |
|---|---|
| big-project run | Their owner score row, written with `python ${CLAUDE_SKILL_DIR}/../personal-big-project/scripts/log_row.py owner --state-dir <state-dir> --class score --skill big-project --missed "<what they caught>" --quote "<their words>" --like <1-5>`. Retro mode then needs no ask. |
| any other work | Append one JSON line to `~/.claude/return-briefing-scores.jsonl`: `{"when": "<ISO time>", "work": "<base ref or folder>", "score": 4, "caught": "<what they caught>"}` |

Quote their words verbatim. Never score for them.

## Hand-offs

- "how does this work" about a change: hand off to personal-teach-me-how-to-code with the changed file as the subject.
- "capture a baseline" or "why is there no old screenshot": say it is outside this skill, and name the gap in the page.
