---
name: personal-big-project
model: inherit
disable-model-invocation: false
argument-hint: "start <requirement.md> | resume|status|stop|retro <state-dir> | answer <state-dir> <verb> [args] | improve"
description: Hands a large multi-stage engineering goal to this Opus session to run unattended for hours or days (Friday night to Monday) - plan, test first, build, install, verify, commit - with a phone report every 15 or 30 minutes and self-imposed limits on quota, context, disk and side effects. Every run ends with a process retro that feeds the next version of the skill. Use when the user types or names /personal-big-project in their request to start, resume, check, stop or retro such a run, or to improve the skill from past retros.
---

# /personal-big-project

The user hands over a big goal before leaving. This session stays open as the coordinator: it makes
every decision while they are away, one background Workflow per stage does the work, a Cron tick
(every 30 minutes, or the interval the user picks) asks `scripts/run_state.py` what to do next, and state files let any new session pick
the run back up. Claude Code runs the skill (it needs Workflow and session Cron); Codex serves as a
critic seat when it is available, and `agents/openai.yaml` stops Codex from starting this skill on
its own.

## Rules that hold in every mode and every agent

1. **Ask only while the user is present.** Before they leave, ask everything (start step 2). After they
   leaves, never ask: the coordinator decides, or a critic gate votes; the choice is built to be easy
   to reverse, logged, and named in the next report. A question nobody answers freezes the run.
   The one exception is a side-effect cap (rule 4): the tick asks by phone and never waits.
2. **Pass comes only from the done command's output,** run by a verifier agent that did not do the
   work, never from a worker saying "passed". NOT-RUN is never PASS, and one NOT-RUN check anywhere
   keeps "complete" and "best" out of every headline and report (check_run's not-run-claims check).
3. **Baselines are captured before any change and never re-taken from new code's output.**
   Loosening an assertion needs predicted vs observed written down and a reviewer's sign-off.
   The stage check also runs `python <critic-gate>/lib/floor_guard.py --base <baseCommit>`
   (the personal-critic-gate floor-guard reference); a hit is a regression unless a
   `log/decisions.md` row signs it off.
4. **Side effects have hard caps** (inputs.json `caps`: mail, pushes, deploys, API calls). Every sending
   command runs through `scripts/log_row.py send ... -- <command>`, which logs the count first and refuses
   past the cap, so no send happens before its row exists (`effect` alone is for actions with no command).
   At the cap only that task stops; the tick asks the owner by phone to raise the cap or stop, and the rest of
   the run keeps going. Never push a tag. Push only to the target branch,
   never to a branch in inputs.json `protectedBranches` (the target of an open review request, pre-flight check 14).
5. **The owner's explicit asks are inputs, not proposals.** Offer a cheaper option once; the default
   stays what they asked for. Their saved feedback memories count as explicit asks: when one conflicts
   with a step of this skill, the memory wins and the conflict goes into `log/skill-friction.md`.
   Pre-flight check 15 lists those conflicts before they leave.
6. **Every timestamp comes from a real clock.** Owner-facing text uses `Day MM-DD HH:MM` local.
   Log rows come from `scripts/log_row.py`, which reads the clock; an agent with no shell gets the
   time in its brief.
7. **Owner-facing text is plain words in the run's own vocabulary:** the words in
   [references/glossary.md](references/glossary.md), never ids, hashes, stage codes or agent names;
   12 lines max. `scripts/log_row.py report` checks each report for codes BEFORE it is posted and saves it
   under `reports/` titled with the post time; only the saved file is posted. The report shape the user picks at start (inputs.json `report`) overrides the length
   and the ids rule (rule 5). Agents use the same words, because a shared vocabulary, not "be concise", is what
   keeps reports short and unambiguous.
8. **At most 3 agents at once:** parallel groups hold at most 2 tasks, leaving room for the
   reporter; critic gate seats run one after another. One exception: the final judge review runs
   all five seats in one message, because no stage runs then. Exclusive resources (a
   database, IIS, one browser) are declared per task and never shared inside a parallel group.
9. **State lives in files, and scripts keep them current.** `run_state.py next` rebuilds the STATUS.md
   task table and TIMELINE.md on every tick, and `log_row.py run` rebuilds the table after every verifier
   row, so neither depends on a prompt step: a report-only rebuild once froze the table for 9 hours.
   Each rewrite of STATUS.md's Now block is followed by
   `scripts/log_row.py status --note "<what changed>"`, so the scorecard can show the file stayed current.
   STATUS.md and run-state.json are enough to resume after a crash, a
   compaction or a new session. Only `run_state.py` writes run-state.json.
10. **Log every decision and every workaround.** Each decision the coordinator makes that a script
    did not dictate goes into `log/decisions.md` (`| Day MM-DD HH:MM | decision | options | why | cost |`);
    each time a template, rule or step of this skill does not fit, a row goes into
    `log/skill-friction.md` (`| Day MM-DD HH:MM | skill step | what did not fit | what I did instead |`).
    The retro and the next version of the skill learn from these rows; an unlogged one is lost.
11. ASCII only in every file. Agent findings carry EXTRACTED / INFERRED / UNKNOWN labels.
12. **Every owner message gets one row in `log/owner-feedback.md`** as it arrives, written by
    `scripts/log_row.py owner` (clock time of receipt; a fix, complaint or premature row also files a
    `log/skill-friction.md` row naming the skill, so the retro sees every complaint):
    `| Day MM-DD HH:MM | class | skill | missed what | like | quote |`. Class is exactly one of setup,
    steer, fix (they caught a miss), complaint (about a message or report), premature (the run said
    done while work remained), praise, answer, score (the like cell holds 1-5). Skill names the skill
    at fault: big-project, copilot-talk, critic-judge, reporting, or other:<name>. The quote stays on
    one line and never leaves the repo. check_run's owner-feedback check counts the rows against the
    transcript, so a skipped complaint fails the run. These rows drive the run's scorecard
    ([references/scorecard.json](references/scorecard.json)).
13. **A page or app is tested in a real browser, the way the user will use it.** A stub DOM harness
    never passes a UI task: in a past run a grid scored 100/100 on stubs and nobody could type in
    it in Chrome. Any task that ships HTML or a UI has a check in headless Playwright Chromium
    (unattended-safe; Claude in Chrome needs the user to confirm the browser by name, so it cannot run
    while they are away). The check clicks, types, uses the keys they named, and reloads to prove a save
    stuck. It opens the deliverable the way the recipient will (the zip unpacked into a new empty
    folder, opened from there), and it saves one screenshot per chart. A fresh reviewer reads the
    screenshots for: labels that do not overlap, a scale that spreads the points, distinct series
    colors, and every score header saying which end is best. Pre-flight check 16 proves Playwright runs.
    Mark such a task `"ui": true` in its stage spec. `run_state.py record result` marks a passed UI task
    failed when `proof/<task id>/` holds no PNG or trace zip, so the proof blocks done instead of only grading it.
    check_run's ui-browser check fails the run when a
    UI task's check never launches Chromium, or the run changed a page and no task is a UI task.
    The check also saves its proof in the state folder at `proof/<task id>/`: a PNG screenshot
    (`page.screenshot`) or a Playwright trace zip (`context.tracing.stop`). Example: `proof/T3/grid.png`.
    ui-browser fails a UI task that was not deferred and has no real PNG or trace there.

14. **A stop rule is overridden only by a vote.** A STOP condition written by the user or the plan is
    overridden only when a critic gate (2 agreeing seats) votes for it, never by the coordinator alone.
    The log/decisions.md row starts with `override:` and names the rule, the stage, the votes and the
    reverse step; then `run_state.py record override <stage>` lifts a critic-gate stop (never a hand edit).
15. **The box is watched like the quota.** `run_state.py next` runs `scripts/box_health.ps1` (read-only:
    disk, memory, commit, handles, nonpaged pool, orphan processes, resource events, hooks with no
    timeout) every tick, and the tick phones only new warnings with the command the user could run. The run
    never kills a process or changes a setting itself. A slow box in a past run came from orphan
    processes and a plugin hook, not from the run.
16. **No task or run grades itself.** A task never edits the check, limit or list that grades it (a size
    limit, a frozen case list, an expected count), unless its plan section says it writes that check.
    Every stage brief carries this rule, and the verifier diffs the check's files against `baseCommit`
    before it runs them; an edit fails the task as `CHECK EDITED: <file>`, unless
    `scripts/log_row.py signoff-check --file <file>` prints SIGNED. The coordinator writes that row with
    `log_row.py signoff --file <file> --note "<what changed, which reviewer agreed>"` (no task writes one);
    it binds the file's sha256, so any later edit of a signed file is UNSIGNED again. `generate.py stage`
    signs every check file that already differs from `baseCommit` when it builds a stage (a grader the
    coordinator or an earlier task made), so only an edit made during the stage reads as CHECK EDITED. A check edit that hides
    a product defect (a fixture moved away from a covering toolbar) is a relaxation and goes to the owner.
    Before launch, read every plan line that names a file a check reads against that check: a plan line once
    contradicted the grading design and a task then edited the check to satisfy it. Neither a task nor the
    coordinator picks the metric, margin or pass line that decides "done": the user sets each at the door,
    or the old version is the oracle (rule 17). A run that invented its own look score graded itself
    95.81 while the pages looked nothing like the old ones; the user scored it 1.
17. **Audit the old version first, even when the user does not ask.** When the goal builds a new version
    of anything (a v2 page, a rewrite, a port, a new release of a skill), the plan stage's first task
    audits the old version. It writes each finding into whatever guides the build (the build skill,
    the project rules, the plan template) before any build agent starts, so every build agent
    inherits the lessons. GOAL-BRIEF.md names the old version under `## Old version` (or `none`);
    check_run's audit-first check fails a run that names one and has no `audit-old.md` in the state
    folder. When the new version replaces an existing page, the old page is also the oracle. The done
    command compares old and new per state: a screenshot pair, and the controls listed both ways (by how
    each looks, so a link is not a button), with input values and every grid row. The user signs off from
    `fidelity/index.html`, the two pages side by side, and a fresh reviewer looks at it before they do.
    Each state's tag on that page carries its measured count (`data-state="edit" data-differences="0"`).
    check_run's fidelity check fails a rebuild without that page, with a state that has no count, or
    with a NOT-RUN state.

## The shape (fixed parts; the coordinator decides inside them)

| Part | What it is | Why |
|---|---|---|
| Coordinator | This session. It must be Opus; pre-flight refuses otherwise. It launches stages, reads journals, edits STATUS.md and answers the user, and never does heavy work itself. It never writes the git index (add, commit, rm, mv, stash) while a stage runs: a coordinator write once failed against a running stage, so repo hygiene goes into the next commit task. | The user can ask the running session anything; its context grows only by tick text |
| Next action | `scripts/run_state.py next` decides launch, retry, resume, pause, wait, handoff, final, stop or close from run-state.json, quota and disk | The stop, skip, no-progress and quota rules are tested code, so they hold after a compaction |
| Stages | One background `Workflow` per stage, generated from [references/stage-workflow.template.js](references/stage-workflow.template.js) by `scripts/generate.py` | `resumeFromRunId` replays finished agents after an interruption |
| Tick | Session `CronCreate` every 30 minutes (or the user's interval), prompt from [references/cron-tick.prompt.md](references/cron-tick.prompt.md) | One heartbeat; it does only what run_state.py says |
| State | `docs/<goal-slug>/autopilot/` in the target repo, from [references/STATUS.template.md](references/STATUS.template.md) | Survives everything the session does not |

The tick dies if Claude exits. Pre-flight warns the user, and STATUS.md always holds the resume command.

## Which agent for which job

The coordinator picks per task and may use any installed agent or built-in type that fits better;
`generate.py` refuses an agent that does not exist, a task given to an agent without the Write tool,
a committing task given to an agent without a shell, and a brief that names a tool ("the Bash tool") its
agent lacks. A read-only agent (ms-mario, a judge seat,
Explore) runs inside a stage as a review step (`"kind": "review"` in the stage spec): it returns
findings, `run_state.py` saves them to `reviews/<id>.md` and counts the open HIGH ones, so a judge
review before the plan or between stages is part of a stage, resumable and in the task table.

| Job | Default agent | Model / effort |
|---|---|---|
| Plan writing, tick report, boss report, retro draft | ping-personal:amanda (no shell: never give her a commit) | sonnet, low for reports |
| Code, scripts, tests, fixes | ping-personal:bunny | workerModel (sonnet), or inherit for hard tasks |
| Parsers, data contracts, SQL, ingestion | ping-personal:vex | workerModel |
| Research, discovery, fresh-eyes review | ping-personal:iris | sonnet, low |
| Verifier (re-runs the done-check), QA, test strategy | ping-personal:rhea | sonnet, low |
| Critic seats | ping-personal:ms-mario, ping-personal:rhea, and the domain critic (codex:codex-rescue when available; codex is never a task agent) | low |
| UI, design, charts | ping-personal:maggie | workerModel |
| Git: commit, push, tag check, PR | ping-personal:dora | sonnet |
| Advisor at fixed points (design, cut list, grader disagreement, final read) | a task or review step with `"model": "advisor"` | inputs.json `advisorModel`, for example fable |

Worker effort comes from inputs.json `effort`, asked at the door (default `low` on Fable, inherit on Opus). Helper effort (reporter, verifier, critic seats,
reviewer) is always `low`. Tokens are logged per stage, so the choices can be measured.

## start

Copy this checklist into the reply and tick it off. The user is present for steps 1-6.

```text
Start progress:
- [ ] 1 Inputs collected into inputs.json; every cap and fence has a value
- [ ] 2 Alignment at the door: grilled to shared understanding; GOAL-BRIEF.md approved by the user
- [ ] 3 State folder created; run_state.py init done
- [ ] 4 Pre-flight: every check in references/pre-flight.md prints PASS. If one fails, fix it and return to step 4
- [ ] 5 Plan stage launched and recorded; tick created
- [ ] 6 User told: keep this session open, how to resume, when the first report arrives
- [ ] 7 Unattended from here: rule 1 now means never ask. Write the current UTC time (ISO, ending in Z) as "unattendedSince" in inputs.json
```

**Step 1. Inputs.** Ask for anything missing, then save `<state-dir>/inputs.json` (shape at the top
of `scripts/generate.py`, including `caps` and `sessions`). Record the fixed point the whole run is
judged against: `baseCommit` from `git rev-parse HEAD`, and `remoteTagsAtStart` / `remoteHeadsAtStart`
from `git ls-remote --tags <remote>` and `git ls-remote --heads <remote>`; the regression rule, the
final review and check_run all diff against them. Done when each row has a value.

| Input | Example shape |
|---|---|
| Requirement, verbatim | path to a .md file |
| Done command | a command whose last line is `ALL ... PASS` only when everything passes, and `ALL ... FAIL` otherwise |
| Away window | Fri 19:00 -> Mon 08:00 |
| Phone channel | PushNotification on, Slack channel name or none |
| Scope fences | files never to touch; what counts as shipped code; protected branches |
| Side-effect caps | {"mail": 300, "push": 20}; push target branch; no deploys. Give headroom: about 2x the plan's expected count, mail at least 300, so a retry or a re-run does not hit the cap |
| Resources | exclusive resources; disks to watch with minimum free GB |
| Budget | weekly % at which to stop starting new stages (`weeklyCap`) |
| Days off | `holidays` in inputs.json: company holidays before the weekly reset, asked now ("any days off before the reset?"). Default: Mon-Fri are workdays, no holidays. `workdayPct` (default 15): weekly % one of the owner's workdays needs |
| Effort | `effort` (workers) and `reviewEffort` (critic-judge seats, code review) in inputs.json, asked now. Example: low, medium for review. A saved memory may already answer it (pre-flight check 15) |
| Project steps | `projectSteps` in inputs.json: steps this run adds to every tick, each with its condition. Example: ["After s1-plan has a RESULT, run personal-critic-judge on plan.md", "Post every report to Slack channel id C0123"] |
| Approved baseline changes | `baselineChangesApproved` in inputs.json: baselined files the plan must change, approved now. Example: ["web/MasterInclude.asp"] |
| Report shape | `report` in inputs.json: every 15 or 30 minutes; plain (12 lines) or copilot (narrated, for a 3-4 h weekday run they follow on the phone); full task list yes or no; task ids yes or no |

**Step 2. Alignment at the door.** A 30-hour run on a misread goal wastes the whole weekend, and
this is the last moment the user can be asked anything. Read the requirement and the code it touches,
then interview them one decision per turn (their saved feedback asks for that, and a page of
questions is not read). Treat the open questions as a dependency graph: ask next the question
whose prerequisites are answered, with a recommended safe default, so they can answer by voice
("agree" or "change it to ..."). A defaults table they approve in one answer is fine for the
low-stakes rest. Stop when no decision is left that a worker would have to guess. Call the Skill tool with grill-me
when a branch needs deeper questioning. Cover what done looks like to them on Monday, what is out of scope, and what would
disappoint them even if every test passes. Always ask which real downstream chain proves the change
works (example: a release feeds the next system, which feeds retention). The done command runs
that chain end to end, or the brief says why it cannot; unit checks alone missed one in a past run.
For a migration, ask how each moved feature is switched on (its own feature switch, or a shared
one), because a past run silently gave the second feature the first one's switch.
Always settle the deliverable too, because one run's owner asked six times what to send and
five times for data to load by itself: (a) who opens the result first, on what machine, and
what they may do by hand (default: nothing, so data loads by relative path with no picker);
(b) the manifest, meaning the exact files each recipient gets, one "latest" folder, and a
version number in the file name instead of a date; (c) the folder contract, meaning which kind
of file lives in which folder (client data never shares a folder with team files). The brief
lists them under "Deliverable" (a `## Deliverable` heading; check_run's deliverable check
fails without it), and the done command checks the manifest and the first-run test (rule 13). When the goal answers review comments, the reply order is
fixed, not asked: no reply goes out until every fix is done, checked and pushed (the REPLY ORDER rule in
the STATUS.md template). Ask only whether they want a different order. Find the old version yourself
(rule 17): a v1 page, the previous release, the code being rewritten. Do not ask the user whether to audit it;
only confirm which one it is. Then write `GOAL-BRIEF.md` in the state folder: the goal
in their words, done-on-Monday, out of scope, disappointments to avoid, every decision with its
answer, a `## Old version` section (its path, and the skill or rules file the build follows; or `none`),
and the line `Corrections before approval: <n>`. Show it and ask them to approve or correct
it; each correction round adds one to n. Copy the decisions verbatim into STATUS.md "Owner
decisions". Done when the user approves the brief.

**Step 3. State folder.** Create STATUS.md from the template, `plan.md`, `tasks.csv` (header
`id,stage,what,estimate,added`), `reports/`, and `log/` with `run-log.md`, `quota-log.md`, `side-effects.md`,
`skill-friction.md`, `decisions.md`, `owner-feedback.md`, `status-log.md` (header rows as in rules 10
and 12 and the template), then run
`python ${CLAUDE_SKILL_DIR}/scripts/run_state.py init --state-dir <state-dir> --stages s1-plan,...`.
Done when every file exists and is writable.

**Step 4. Pre-flight.** Run each check in [references/pre-flight.md](references/pre-flight.md).
On any FAIL, fix it or tell the user exactly what to run, then re-run that check. Never go unattended
with a FAIL.

**Step 5. Launch.** Write the plan stage's task sections into `plan.md` first (discover, plan,
critics, revise, commit, each with its done-check), because every agent executes its section of
plan.md and an empty section means a guaranteed failure. Write its spec to `stages/s1-plan.json`,
run `python ${CLAUDE_SKILL_DIR}/scripts/generate.py stage --state-dir <state-dir> --spec <spec>`,
launch the printed `.js` with Workflow `scriptPath` in the background, and record it with
`run_state.py record launch s1-plan <runId>`. Run `generate.py tick --state-dir <state-dir>` and
pass `tick-prompt.txt` to CronCreate with the cron line it prints (`7,37 * * * *` for 30 minutes), recurring. Never hand-edit the templates;
a GENERATE FAIL names what to fix. Write the run id and the resume command into the STATUS.md Now
block.

**Step 6. Tell the user** in at most 5 lines: what runs, when the first report arrives, keep the
session open, and the resume command for a new session.

## Stages (default; the plan may add or split)

1. Plan: audit the old version when GOAL-BRIEF.md names one (rule 17: findings into `audit-old.md`, then
   into the build guidance it names) -> discover (up to 3 in parallel) -> plan with task ids, done-checks,
   agent per task -> 3 critics -> revise -> dora commits.
2. Harness first: backups, test tools, pre-change baseline (`log_row.py baseline`, only files that must not change; `--none` when there are none), RED proof, adversarial and fresh-eyes review -> commit.
   The plan always has this stage, or puts the baseline task first in its first code stage:
   plan_to_stage.py refuses a committing stage while no baseline is captured and no task runs
   `log_row.py baseline`.
3. Build: spikes, parallel work on independent files, critic and TDD gate -> commit.
4. Install and verify: full done command, fix rounds until run_state.py stops them, rollback rehearsal.
   After every fix round the stage check re-measures every gate (speed, look, tests), not only the
   one the fix aimed at: a look fix once slowed cold load from 63 ms to 112 ms.
5. Final: fresh-eyes review of the evidence, one verdict, OWNER-REPORT.md, final commit verified on the remote.

The plan writes, per stage, a task table that the coordinator turns into each stage's spec: id,
agent, phase, needs, commits, resources, and two required fields:

- `check`: the task's own fast check (one test file, one script). The verifier runs it after the
  task. The full done command is slow (one full run took 3 h 42 m on the run this skill is built
  from), so it runs once per stage as `stageCheck`, never per task. A retry spec for a failed stage
  check carries the same `stageCheck` again, or that item can never resolve.
- `estimateK`: expected context in thousands of tokens, at most 100. Quality drops past about 140K,
  so a bigger task is split before launch; generate.py refuses it otherwise.

The plan writes each stage as a `## Stage <name>` heading with the table
`| id | agent | what | needs | resources | commits | check | passLine | estimateK |` (optional columns
`expect`, `ui`, `phase`, `kind` (review makes a review step), `model` (worker, inherit or advisor)) and one `## Task <id>` section per task. Then
`python ${CLAUDE_SKILL_DIR}/scripts/plan_to_stage.py --state-dir <state-dir> --plan <plan file> --stage <name>`
writes the stage spec and copies the task sections into plan.md and the rows into tasks.csv, the
same way every time (a past coordinator wrote this generator mid-run). Never join several check
commands by hand with `;` or `&&`: give `check` as a list, and generate.py runs them through
`scripts/run_check.py`, which reports which one failed. Before each stage launches, `scripts/dry_run_checks.py` runs every check
once in a clean shell: a check may fail because its task is not built, but a missing command, file or argument,
or a NOT-RUN line, is a broken check, fixed before launch. A check must pass with only its own task and the
tasks before it. Every brief carries the process hygiene rules (no search from a drive root, one scratch folder
`<state-dir>/scratch`, no git stash or index write outside a committing task; generate.py refuses a brief that
breaks the first or last), and a review step reads at most 12 images, using a shared frame sheet in
`<state-dir>/evidence/` made once by an earlier task. A `"blind": true` review step gets no status file, plan or
other review in its brief. A RED task (its test must fail until the
code exists) sets `"expect": "fail"`: run_check.py passes it only when the test file exists and
every command fails. A task that only reviews or gathers evidence sets `"ui": false`. A task that answers a review step's
findings checks with `scripts/check_answers.py --review reviews/<id>.md --answers <file>`: every open finding
needs its own numbered accepted or rejected line, because one accept word once let a reviser answer old findings.
A blind comparison (graders must not know which setup wrote an answer) names its worktrees and files
neutrally (`run-01`, never the setup name) and its stage check greps the answer set for every setup name
and worktree path: a worktree name once leaked through file links and cost a 1.7M-token re-grade.

Order and shape rules the plan follows (each one cost a past run extra stages):

- Lint and format tasks come before the commit task. A commit blocked by a hook stops and reports
  "commit blocked: <hook line>" in problems; it never does the lint cleanup itself.
- Every task has a real check: an existing check file, a file its own brief says it writes, or a named
  done-command gate. generate.py refuses a placeholder (TBD, TODO, `<...>`) or a check script that is nowhere.
- Two tasks that use one live resource (a database, a login, a port) are never in one parallel step, and a
  task never runs two test processes against it at once: name the resource in `resources`. Two test assemblies
  once ran in parallel against one database and one login, which cost 4 suite runs and left a test user behind.
- A task that uses a review step's findings goes in the NEXT stage: run_state.py saves `reviews/<id>.md` only
  when the stage ends, and generate.py refuses a later task in the same stage that names the review.
- A plan bigger than about 20K tokens is split: one file per stage, or every brief says "read only your
  `## Task <id>` section" (the template already says it). One 42K-token plan was read whole and carried
  through about 90 calls.
- A check that must fail (a RED test beside passing commands) is a list command written `fails: <cmd>`.
  plan_to_stage.py splits a check cell on top-level ` && ` and ` ; ` itself, keeping `(cd X && cmd)` and
  `set X=1 && cmd` whole.

README start gate. When the deliverable is an app a person starts, the last stage has a task whose check
starts the app exactly as the README says (pre-flight check 19): a new `pwsh -NoProfile` process, not the
coordinator's shell; the README's own commands, in order, with no extra variables; then one sign-in through
the page or the API. Its evidence file names what it saw: the environment name (for example
`ASPNETCORE_ENVIRONMENT`, `NODE_ENV`) and every app variable the shell already set (an inherited variable
overrides user secrets). Every other e2e check started the app its own way in a past run, and the owner hit
the README failure first. The run fixes the README or the startup message, never the gate.

The last stage's check list includes `check_run.py --state-dir <state-dir> --only owner-report` (the
Evidence and Merge danger sections), so the report shape fails inside the stage, not at close.
The last stage sets `finalReview: true`: two fresh reviewers, one after the other, report on two
separate axes that are never merged: Spec (amanda: the diff from baseCommit against GOAL-BRIEF.md)
and Standards (ms-mario: the repo's standards and conventions). After that stage the coordinator
runs personal-critic-judge with `UNATTENDED` on `git diff <baseCommit>...HEAD`: the Main goal quoted
from GOAL-BRIEF.md, Subtask "the whole run", all five seats in one message (rule 8). Its header carries
`Reviewed: <sha>`; a sha that differs from `git rev-parse HEAD` is stale and not a pass (an
owner's "ship anyway" on a FIX is not blocked). The judge runs before OWNER-REPORT.md is final: a stage's own fresh review once missed 13 fix-now rows the
judge found. Fix-now rows get one fix stage (one task per row),
added with `run_state.py record add-stage <name> <the stage it follows>` (the position is required;
a stage once landed after the final with no way to move it) so the tick runs and counts it like any stage
(the same event adds any stage the plan did not foresee, such as scorer hardening), then the judge's verify pass; flagged rows go to OWNER-REPORT.md "## Judge review". The judge does
not decide retry, defer or stop: that stays with the critic gate. A stage that tests code adds the
tests before the code.

## Fix, defer or stop (per failing item)

Each task runs `run()` from the template: worker -> verifier re-runs the done-check -> one
root-cause fix -> verifier -> critic gate (seats one at a time, 2 agreeing votes needed). The goal
is a finished run, not a perfect one: fix what can be fixed, hand back what cannot, and never spend
tokens repeating an attempt that already failed the same way.

| Situation | Action |
|---|---|
| A bug the run can find | Fix it (superpowers:systematic-debugging). A failure in code this run changed is never deferred: that is a regression |
| The fix needs an owner decision or business knowledge | Defer with a safe default, AGENT-DEFERRED; the stage carries on with the next task |
| Something outside the repo is missing (data, server, credential, access) | Defer, AGENT-DEFERRED, with what the user must provide |
| The second attempt fails with the same root cause | Critic gate votes retry (only with a new root cause), defer (never for a regression) or stop; with no 2-vote quorum the item is deferred, never the run stopped |
| A task needs a deferred task | It is deferred too ("blocked by"), so no retry burns tokens on it |
| A stage ends with failed items | run_state.py retries only those items in a fresh stage; 2 attempts in a row with no new pass stop the run |

A deferred item carries its failing output, the root cause found so far and how to resume it.
Only the user shrinks the scope, so every AGENT-DEFERRED item is counted in the verdict line and
listed in OWNER-REPORT.md for them to confirm or reverse.

## When the run is done

`run_state.py next` returns FINAL when every stage is done, meaning every task passed or was
deferred; this outranks every quota and disk check, so a finished run always closes cleanly.
FINAL: dora commits the state folder, pushes, and verifies the commit with `git ls-remote`; then
`run_state.py record final --done-line "<the done command's last line>"` (the final stage check's
lastLine in `run_state.py status`) prints the verdict, for example
`PASS (51 of 53 tasks; 2 deferred, 1 by agents)`, or `FAIL (done command: <line>; ...)` when the done
command did not pass: task counts never make a PASS on their own, and OWNER-REPORT.md gets that exact line plus
the "## Evidence" and "## Merge danger" sections from [references/reporter-brief.md](references/reporter-brief.md).
The next action is CHECK: run
`python ${CLAUDE_SKILL_DIR}/scripts/check_run.py --state-dir <state-dir> --transcript <this session's .jsonl>`
(every required state file present, inputs valid, real-clock log times, plain reports, no table
row lost, side effects within caps, baselines untouched, verdict matching the outcomes, no question
asked while away, one owner-feedback row per owner message, an owner score) and record `checked pass`
or `checked fail <names>`. A failed check is never hidden: the verdict gains "RUN CHECK FAIL (<names>)".
Before CLOSE, build the return briefing with the personal-return-briefing skill (big-project FINAL
trigger): `BRIEFING.html` in the state folder, its path in the closing phone message. Name any
screenshot pair `<name>.old.png` / `<name>.new.png` so the briefing shows it side by side.
Then the closing ask: in chat and by phone, ask the user for a 1-5 score (halves such as 4.5 are fine), what they had to catch
themselves, whether all the work they wanted is done, and show them the owner-feedback tags to correct.
Their answer is a score row (rule 12). If they are away, close with `record close awaiting-owner-score`; the owner-score
check stays FAIL until retro mode records it. Then CLOSE: write RETRO.md (Feedback loop),
push one phone message and delete the tick. When the verdict starts FAIL or carries RUN CHECK FAIL, that
message and the chat reply start with "NOT DONE:" and the open items, before any word like closed or
finished: an owner once read a close message and asked "are you telling me everything is completed?" Then, because later ticks would only repeat "done" and
spend tokens.

run_state.py stops the run early when any of these holds; the coordinator stops the running stage,
records `final --stopped <reason>` (verdict `STOPPED (...)`), writes OWNER-REPORT.md, runs CHECK
and the same closing actions:

- no new item has passed across 2 stage attempts in a row (more retries only burn tokens);
- weekly quota reaches the budget cap (the running stage finishes first);
- the quota pace: weekly quota left no longer covers the owner's workdays before the reset (workdays left x
  `workdayPct`; weekends and `holidays` spend freely). The running stage finishes first, then STOP `quota-pace`;
- the critic gate votes stop;
- free disk falls below the minimum.

Budget is workday pacing, never cost against the estimate: estimates run low, and a run 5x over its
estimate is fine while the owner's workdays stay covered. Every tick compares weekly quota left with what their
workdays before the weekly reset need (`next` output "pace"); when the spare drops under one workday it
phones once and puts the question on the band (needsOwner). The cost re-estimate against GOAL-BRIEF.md stays
in reports and on the band, and never phones. Launch gate: a stage starts under 60% of the 5-hour window, or
higher once a finished stage measured points per million tokens and the stage's `estimateTokens` fits
under 90%. The meter comes from the live-usage file (`next --usage`), never from typed numbers.

Not a stop: the 5-hour window. At 90%, or when the burn rate would run it out before the next
tick, run_state.py returns PAUSE; the coordinator stops the running stage, creates one one-shot
cron for 5 minutes after the reset, and the run resumes with `resumeFromRunId`. Also not a stop:
coordinator context at 70% returns HANDOFF once per crossing; write the handoff into STATUS.md and
keep running.

## resume, status, stop

- **resume `<state-dir>`:** append this session's id to inputs.json `sessions`, read STATUS.md top to
  bottom, run `generate.py tick` and re-create the tick, then run the tick's step 2 once by hand.
- **status `<state-dir>`:** answer from `run_state.py status`, the newest report and STATUS.md; do
  not dispatch agents. When the user asks what is built so far, add `git diff --stat <baseCommit>...HEAD`
  and one plain line per page, script or table the run created, with its path.
- **answer `<state-dir> <verb> [args]`:** The owner clicked a needs-you button on the ping-hud Run row (it
  fills this command; they pressed Enter). Log their answer with `log_row.py owner --class answer`, then do the
  verb: `keep-going` (nothing else), `stop-run` (the stop mode below), `skip-task <id>` (`run_state.py record
  defer <id> owner "skipped by the owner"`), `raise-cap <kind> <n>` (`log_row.py raise-cap --kind <kind>
  --to <n> --note "band answer"`). Last, `run_state.py record answered`, which clears the band question.
- **stop `<state-dir>`:** TaskStop the running stage, `run_state.py record close owner-stop`, write
  OWNER-REPORT.md and RETRO.md, delete the tick.
- **retro `<state-dir>`:** The owner is back. If the closing ask got no score, ask it now (a score row,
  rule 12), and ask what surprised them. Add both answers, verbatim, to RETRO.md
  under "Did it match what the owner wanted". When their surprise names something the skill missed,
  add it as proposed change 1. Re-run the metrics with `--json` and the export (Feedback loop steps 2-3).
- **improve:** run in the plugin repo. Start from
  `python ${CLAUDE_SKILL_DIR}/scripts/scorecard.py trend --dir ~/.claude/big-project-retros`: the
  owner scores over time, the largest gaps (weight x (5 - grade)) of the newest run, and owner
  complaints by skill. Then read every retro in that folder, group the friction rows, decision rows
  and proposed changes by the skill they name, and rank them by gap, by how many runs hit them and
  what they cost. A group that names another skill (personal-copilot-talk, personal-critic-judge, ...)
  is improved in THAT skill. Use the skill-creator-plus skill in REFINE mode on each named skill,
  changing nothing until the owner picks which changes to make.

## Feedback loop (every run)

Each run is also a test of this skill, so each run leaves evidence for the next version:

1. During the run: rule 10's decision and friction rows, plus critic votes and steering rules in STATUS.md.
2. At the closing actions: run `python ${CLAUDE_SKILL_DIR}/scripts/retro_metrics.py --state-dir
   <state-dir> --transcript <this session's .jsonl> --json <state-dir>/metrics.json --goal-kind
   "<kind of goal, no project names>" --skill-version <version>`, then
   `scripts/scorecard.py grade --metrics <state-dir>/metrics.json` for the run's score, coverage and
   safety flag; paste both into RETRO.md "Scorecard". Agents rarely report their own friction, so
   one fresh ping-personal:iris reads the transcripts in its "Transcript sample for the retro"
   list and reports the friction nobody logged. Then amanda drafts RETRO.md from
   [references/retro-template.md](references/retro-template.md) around the numbers, the two logs and
   that sample. Keep it about the process only, never the project's content, so the plugin repo can
   read it. RETRO.md only proposes; the user picks what changes (improve mode), because an automated
   fixer chases false positives.
3. Copy RETRO.md to `~/.claude/big-project-retros/<YYYY-MM-DD>-<goal-slug>.md`, outside every repo,
   so retros from all projects collect in one place. Export the metrics with `scripts/scorecard.py
   export --metrics <state-dir>/metrics.json --to ~/.claude/big-project-retros --name
   <YYYY-MM-DD>-<goal-slug> --inputs <state-dir>/inputs.json`: it refuses any quote, any key outside
   its allow-list and any match of inputs.json `scrubPatterns` (ticket ids, client and server names),
   so only numbers and short tokens leave the repo.
4. End OWNER-REPORT.md with one line: run `/personal-big-project retro <state-dir>` to rate this run.
5. When the user has a few retros, they run `improve` in the plugin repo.

## Reporting

- STATUS.md is the owner's one status file. `run_state.py next` rebuilds its Tasks section with
  `scripts/build_table.py` on every tick (from tasks.csv, every session's journals, run-state.json and
  the run log) at no token cost: the stage budget (estimate against actual tokens), then every task,
  with status, started and finished times and ADDED remarks. check_run's table-fresh check fails a run
  whose table fell more than one tick behind the run log. There is no separate progress file.
- TIMELINE.md is rebuilt by `scripts/timeline.py` in the same call: every logged event (verifier rows,
  decisions, side effects, owner messages, status rewrites, friction, box warnings, tick actions,
  saved reports), oldest first, each with its source row. Text outside its marked section is kept. Contract in [references/reporter-brief.md](references/reporter-brief.md).
- The reporter is amanda, fresh each time, on sonnet at low effort, reading only state files, and
  runs only when run_state.py says the run log changed. With a 15-minute interval the coordinator
  writes the report itself from the same state files: an agent costs about 83K tokens even for a
  one-word answer, so a 15-minute reporter would spend about 2M tokens on a run.
- In chat, paste the full report text and its path, never a digest; PushNotification its first
  sentence; post the full report to the owner's Slack channel when one is set. In copilot shape the
  reporter loads the personal-copilot-talk skill first, so chat gets real copilot text.
- When the user writes mid-run, answer in personal-copilot-talk style whatever the report shape: the
  answer first, short sentences, one decision at a time. A past owner asked mid-run for copilot talk
  because a chat answer was too long. Write a longer answer to a file and link it.

## References

| File | Open when |
|---|---|
| [references/pre-flight.md](references/pre-flight.md) | start step 4, and after any pre-flight FAIL |
| [references/stage-workflow.template.js](references/stage-workflow.template.js) | reading what a generated stage does |
| [references/cron-tick.prompt.md](references/cron-tick.prompt.md) | creating or re-creating the tick |
| [references/STATUS.template.md](references/STATUS.template.md) | start step 3 |
| [references/reporter-brief.md](references/reporter-brief.md) | each report; boss report on request |
| [references/retro-template.md](references/retro-template.md) | closing actions; retro mode |
| [references/glossary.md](references/glossary.md) | writing any report, prompt, log row or spec |
| [scripts/box_health.ps1](scripts/box_health.ps1) | pre-flight check 17; reading a box warning |
