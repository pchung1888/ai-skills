# Eval plan: personal-return-briefing

## Target behavior (the contract)

When the user returns to a finished or stopped big-project run, `scripts/gather.py` prints a
BRIEFING.md skeleton with four H2 sections in a fixed order. It copies facts only. A FAIL or
STOPPED verdict puts "NOT DONE:" on line 1. A screenshot pair appears only when both files
exist. A missing old file says "no baseline captured". The model then fills three test steps
and runs the walkthrough. SKILL.md holds the triggers, the score capture and the hand-offs.

## Failure modes -> graders

| # | Failure | Grader |
|---|---|---|
| 1 | Frontmatter drift, non-ASCII, or SKILL.md grows past 120 lines | code: skill_frontmatter |
| 2 | A trigger, section, walkthrough or score-capture rule is edited out of SKILL.md | code: skill_contract |
| 3 | A section is dropped, renamed or reordered in the page | code: gather_headings |
| 4 | A failed or stopped run reads as done | code: gather_not_done |
| 5 | A fake or half screenshot pair is shown | code: gather_pairs |
| 6 | Decision rows are lost or altered | code: gather_decisions |
| 7 | run-state.json verdict is ignored when OWNER-REPORT.md is absent | code: gather_verdict_fallback |
| 8 | The model gets more or fewer than 3 step slots | code: gather_placeholders |
| 9 | A missing state folder does not exit 1 | code: gather_missing_state |
| 10 | `--base` mode lists files from before the base | code: gather_base |
| 11 | Non-ASCII text enters any file | code: gather_ascii |

## Fixtures

- `fixtures/pass-run`: PASS verdict, a real PNG old/new pair, one decision row.
- `fixtures/fail-run`: FAIL verdict, no decision rows.
- `fixtures/no-baseline-run`: verdict only in run-state.json, a new screenshot with no old one.

## Mutation checks (run by hand when changing gather.py)

Break one rule, see its grader go red, restore. Example: make `is_not_done` return False and
`gather_not_done` fails; make `old_vs_new` print a pair for a missing old file and `gather_pairs` fails.

## Ship gate

eval.ps1 exits 0 AND run-all.ps1 prints ALL EVALS PASS.
