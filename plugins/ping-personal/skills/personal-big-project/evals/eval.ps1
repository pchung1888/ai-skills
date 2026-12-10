#requires -Version 7
# Eval grader for personal-big-project. See evals/eval-plan.md for the failure-mode map.
# Deterministic red/green grader. Exit 0 = all checks pass; exit 1 = at least one fails.
# Runnable standalone OR from plugins/ping-personal/evals/run-all.ps1 (auto-discovered by glob).
# Needs python and node on PATH. ASCII only (Windows PowerShell 5.1 cp1252 pitfall).
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'   # cp1252 console guard

$SkillDir = Resolve-Path (Join-Path $PSScriptRoot '..')   # personal-big-project/
$Skill    = Join-Path $SkillDir 'SKILL.md'
# The check_run fixture needs a real git repo with a local bare remote, which cannot live in the
# plugin repo, so materialize.py builds a fresh copy in a temp folder for each eval run.
$FixSrc   = Join-Path $PSScriptRoot 'fixtures'
$Fix      = Join-Path ([IO.Path]::GetTempPath()) ("bp-fix-" + [guid]::NewGuid())
python (Join-Path $FixSrc 'materialize.py') $Fix | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'materialize.py failed' }
$Scripts  = Join-Path $SkillDir 'scripts'
$Agents   = Join-Path $SkillDir '../../agents'

# Rules that must stay in SKILL.md. Shared by the real check and its calibration mutation.
$Invariants = @(
    'model: inherit',                        # coordinator runs at the user's session tier, never pinned down
    'disable-model-invocation: false',       # the session can start it when the user's request names the skill
    'It must be Opus',                       # coordinator model gate
    'Ask only while the user is present',        # questions at the door, never after
    'Pass comes only from the done command', # no trust in agent claims
    'never re-taken from new code',          # baseline immutability
    'Side effects have hard caps',
    'explicit asks are inputs',              # owner asks are not renegotiated
    '## Fix, defer or stop',                 # fix what can be fixed, hand back the rest
    'is never deferred: that is a regression',
    'AGENT-DEFERRED',
    '## When the run is done',
    'no new item has passed across 2 stage attempts',  # no-progress stop
    'only repeat "done"',                    # self-termination
    'check_run.py',                          # final gate runs the run-state checker
    'context at 70% returns HANDOFF',        # context is a handoff, never a stop
    'run_state.py next',                     # next action comes from tested code, not memory
    'log/decisions.md',                      # every coordinator decision is logged
    '## Which agent for which job',          # coordinator picks any fitting agent
    'ping-personal:dora',                    # git work has an owner with a shell
    'verifier agent that did not do the',    # pass is never the worker's own claim
    'GOAL-BRIEF.md',                         # alignment interview ends in an approved brief
    'Corrections before approval',           # alignment metric read by retro_metrics.py
    'skill-friction.md',                     # every workaround of the skill is logged
    'retro_metrics.py',                      # retro starts from measured numbers
    'big-project-retros',                    # retros collect outside every repo for improve mode
    'baseCommit',                            # one fixed point for regressions, review and checks
    '`estimateK`',                           # every task sized to one fresh context
    '`stageCheck`',                          # full done command once per stage, not per task
    'finalReview: true',                     # two-axis final review, never merged
    'Transcript sample for the retro',       # retro reads raw transcripts, not only self-reports
    'references/glossary.md',                # one vocabulary for owner and agents
    'one decision per turn',                 # dependency-ordered questions, one at a time, each with a default
    'tested in a real browser',              # UI passes only in headless Chromium, never on stubs
    'proof/<task id>/',                      # UI checks save a screenshot or trace that check_run verifies
    'under "Deliverable"',                   # first-run test, manifest and folder contract settled at the door
    'record add-stage',                      # judge fix and unforeseen stages run through run_state.py
    'real downstream chain',                 # the done command proves the change end to end
    'scripts/log_row.py',                    # log rows and side effects go through one script
    'Report shape'                           # the user picks the report interval and shape at start
    "STATUS.md is the owner's one status file",   # one status file; no separate progress file
    'never a digest',                        # chat gets the full report text
    'protectedBranches',                     # never push the target of an open review request
    'feedback memories count as explicit asks', # saved owner rules beat skill steps
    'reply order is',                        # review replies only after fixes are done and proven
    'log_row.py send',                       # every send logs first, then runs
    '"kind": "review"',                      # read-only critics and judges run inside a stage
    'log/owner-feedback.md',                 # every owner message tagged once; drives the scorecard
    'the closing ask',                       # the owner score is asked before close, not left to retro mode
    'personal-return-briefing',              # FINAL leaves BRIEFING.html for the owner's return
    '<name>.old.png',                        # pair naming the briefing pairs side by side
    'scorecard.py trend',                    # improve mode starts from the scored trend
    'is improved in THAT skill'              # complaints route to the skill at fault
    'scripts/timeline.py'                    # TIMELINE.md is a script output, rebuilt every tick
    'scripts/box_health.ps1'                 # the box is watched like the quota, read-only
    'A stop rule is overridden only by a vote' # the coordinator never overrides a stop rule alone
    'never cost against the estimate'        # budget = weekly quota left vs workdays left (0.52)
    'dry_run_checks.py'                      # every check is dry-run before its stage launches (0.52)
    'signoff-check'                          # a check sign-off binds the file hash (0.52)
    'answer `<state-dir> <verb> [args]`'     # the band's needs-you buttons have a mode to land in (0.52)
    'plan_to_stage.py'                       # stage specs come from the plan table, not by hand
    '"expect": "fail"'                       # RED tasks have their own check type
    'log_row.py report'                      # reports are checked and saved before they are posted
    'table-fresh'                            # a frozen task table fails the run check
)
function Get-Missing([string]$text) {
    @($Invariants | Where-Object { -not $text.Contains($_) })
}
function Invoke-CheckRun([string]$state, [string]$transcript) {
    $out = (python (Join-Path $Scripts 'check_run.py') --state-dir $state --transcript $transcript 2>&1) -join "`n"
    @{ Code = $LASTEXITCODE; Out = $out }
}

$tests = @(
    @{
        Name = 'skill_rules: SKILL.md keeps every invariant (name, model, gates, done rules)'
        Run = {
            $s = (Get-Content $Skill -Raw) -replace "`r`n", "`n"
            if ($s -notmatch '(?m)^name:\s*personal-big-project\s*$') { throw 'frontmatter name not personal-big-project' }
            $m = Get-Missing $s
            if ($m) { throw "SKILL.md lost: $($m -join ' | ')" }
            # Calibration: removing one invariant must be detected.
            $mutant = $s.Replace('## When the run is done', '## Wrapping up')
            if (-not (Get-Missing $mutant)) { throw 'calibration: a removed invariant went unnoticed' }
        }
    },
    @{
        Name = 'referential_integrity: every file and agent the skill names exists'
        Run = {
            $text = (Get-ChildItem $SkillDir -Recurse -File -Include *.md, *.js, *.py, *.ps1 |
                Where-Object { $_.FullName -notmatch '\\(evals|fixtures)\\' } | Get-Content -Raw) -join "`n"
            $paths = [regex]::Matches($text, '(?<![\w/])(references|scripts)/[\w.-]+\.(md|json|js|py|ps1)\b') |
                ForEach-Object Value | Sort-Object -Unique
            $gone = @($paths | Where-Object { -not (Test-Path (Join-Path $SkillDir $_)) })
            # ping-personal:personal-<x> names a skill, not an agent, so it is skipped here.
            $agents = [regex]::Matches($text, 'ping-personal:(?!personal-)([a-z-]+)') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique
            $gone += @($agents | Where-Object { -not (Test-Path (Join-Path $Agents "$_.md")) } | ForEach-Object { "agent $_" })
            if ($gone) { throw "named but missing: $($gone -join ', ')" }
            if ($paths.Count -lt 5) { throw "only $($paths.Count) file references found; the extractor is broken" }
        }
    },
    @{
        Name = 'build_table: rebuilds the real run''s table from trimmed journals'
        Run = {
            $out = (python (Join-Path $PSScriptRoot 'test_build_table.py') 2>&1) -join "`n"
            if ($LASTEXITCODE -ne 0 -or $out -notmatch 'BUILD TABLE TEST PASS') { throw $out }
        }
    },
    @{
        Name = 'generate: tick and stage scripts filled, escaped, valid JS, bad specs refused'
        Run = {
            $out = (python (Join-Path $PSScriptRoot 'test_generate.py') 2>&1) -join "`n"
            if ($LASTEXITCODE -ne 0 -or $out -notmatch 'GENERATE TEST PASS') { throw $out }
        }
    },
    @{
        Name = 'python self-tests: run_state transitions, check_run fail-closed, retro_metrics parsing'
        Run = {
            foreach ($t in @(@('test_run_state.py', 'RUN STATE TEST PASS'), @('test_check_run.py', 'CHECK RUN TEST PASS'), @('test_retro_metrics.py', 'RETRO METRICS TEST PASS'), @('test_log_row.py', 'LOG ROW TEST PASS'), @('test_scorecard.py', 'SCORECARD TEST PASS'), @('test_box_health.py', 'BOX HEALTH TEST PASS'), @('test_timeline.py', 'TIMELINE TEST PASS'), @('test_run_check.py', 'RUN CHECK TEST PASS'), @('test_plan_to_stage.py', 'PLAN TO STAGE TEST PASS'), @('test_check_answers.py', 'CHECK ANSWERS TEST PASS'), @('test_dry_run_checks.py', 'DRY RUN TEST PASS'), @('test_retro_058.py', 'RETRO 058 TEST PASS'))) {
                $out = (python (Join-Path $PSScriptRoot $t[0]) 2>&1) -join "`n"
                if ($LASTEXITCODE -ne 0 -or $out -notmatch [regex]::Escape($t[1])) { throw "$($t[0]):`n$out" }
            }
        }
    },
    @{
        Name = 'check_run calibration: good run passes AND each broken rule fails by name'
        Run = {
            $good = Join-Path $Fix 'good-run/repo/autopilot'
            $tr = Join-Path $Fix 'transcript.jsonl'
            $r = Invoke-CheckRun $good $tr
            if ($r.Code -ne 0) { throw "good run did not pass:`n$($r.Out)" }
            # Each break: a file edit inside a temp copy, and the check that must catch it.
            $breaks = @(
                @{ Check = 'log-times';    File = 'log/run-log.md';      Append = "| 2026-10-17 evening | T2 | estimated time | - |`n" },
                @{ Check = 'report-plain'; File = 'reports/2026-10-16-2130.md'; Append = "Task T2 passed, commit 4b8d3b26.`n" },
                @{ Check = 'table-rows';   File = 'tasks.csv';           Append = "T3,Build,new task never shown,,`n" },
                @{ Check = 'side-effects'; File = 'log/side-effects.md'; Append = "| Sat 10-17 01:00 | mail | 38 | rerun |`n" },
                @{ Check = 'baselines';    File = '../baseline/expected.txt'; Append = "re-taken from new code`n" },
                @{ Check = 'verdict';      File = 'OWNER-REPORT.md';     Replace = @('1 deferred, 1 by agents', '1 deferred') },
                @{ Check = 'owner-report'; File = 'OWNER-REPORT.md';     Replace = @('## Merge danger', '## Danger') },
                @{ Check = 'no-questions'; File = '../../../transcript.jsonl'; Append = '{"type":"assistant","timestamp":"2026-10-17T03:00:00.000Z","message":{"content":[{"type":"tool_use","name":"AskUserQuestion"}]}}' + "`n" }
            )
            foreach ($b in $breaks) {
                $tmp = Join-Path ([IO.Path]::GetTempPath()) ("bp-eval-" + [guid]::NewGuid())
                Copy-Item $Fix $tmp -Recurse
                try {
                    $f = Join-Path $tmp "good-run/repo/autopilot/$($b.File)"
                    if ($b.Replace) { (Get-Content $f -Raw).Replace($b.Replace[0], $b.Replace[1]) | Set-Content $f -NoNewline }
                    else { Add-Content $f $b.Append -NoNewline }
                    $r = Invoke-CheckRun (Join-Path $tmp 'good-run/repo/autopilot') (Join-Path $tmp 'transcript.jsonl')
                    if ($r.Code -eq 0 -or $r.Out -notmatch "FAIL $($b.Check):") { throw "break of $($b.Check) was not caught:`n$($r.Out)" }
                } finally { Remove-Item $tmp -Recurse -Force }
            }
        }
    },
    @{
        Name = 'retro_metrics: real-run journals give the known numbers; a late question is counted'
        Run = {
            $state = Join-Path $Fix 'good-run/repo/autopilot'
            $args3 = @('--state-dir', $state, '--journals', (Join-Path $Fix 'journals'))
            $out = (python (Join-Path $Scripts 'retro_metrics.py') @args3 --transcript (Join-Path $Fix 'transcript.jsonl') 2>&1) -join "`n"
            if ($LASTEXITCODE -ne 0) { throw $out }
            # Known values: the 37-hour run (5 stages, 57 agents, 8,888,029 tokens) plus the good-run fixture.
            $want = @('| Stages (workflows) | 5 |', '| Workflow agents | 57 |', '| Workflow tokens | 8,888,029 |',
                '15.5 h', '| Ticks (quota-log rows) / pauses | 3 / 1 |', '| 5h window peak | 91% |',
                '| Skill friction rows (workarounds) | 1 |', '| Goal-brief corrections at the door | 2 |',
                '| Owner messages while unattended | 2 |', '| Questions asked while unattended | 0 |')
            $miss = @($want | Where-Object { -not $out.Contains($_) })
            if ($miss) { throw "retro metrics missing: $($miss -join ' ; ')`n$out" }
            # Calibration: one AskUserQuestion after unattendedSince must move the count to 1.
            $tmp = Join-Path ([IO.Path]::GetTempPath()) ("bp-retro-" + [guid]::NewGuid() + '.jsonl')
            Copy-Item (Join-Path $Fix 'transcript.jsonl') $tmp
            Add-Content $tmp '{"type":"assistant","timestamp":"2026-10-17T03:00:00.000Z","message":{"content":[{"type":"tool_use","name":"AskUserQuestion"}]}}'
            try {
                $out = (python (Join-Path $Scripts 'retro_metrics.py') @args3 --transcript $tmp 2>&1) -join "`n"
                if (-not $out.Contains('| Questions asked while unattended | 1 |')) { throw "late question not counted:`n$out" }
            } finally { Remove-Item $tmp -Force }
        }
    },
    @{
        Name = 'preflight calibration: good inputs all PASS, bad inputs fail every scripted check'
        Run = {
            $tmp = Join-Path ([IO.Path]::GetTempPath()) ("bp-pf-" + [guid]::NewGuid())
            New-Item -ItemType Directory "$tmp/state/log", "$tmp/usage" -Force | Out-Null
            'STATUS.md', 'log/run-log.md', 'log/quota-log.md', 'log/side-effects.md', 'log/skill-friction.md' |
                ForEach-Object { New-Item -ItemType File "$tmp/state/$_" | Out-Null }
            $now = [datetimeoffset]::UtcNow.ToString('o')
            @{ writtenAt = $now; model = 'Opus 5.5'; claude = @(@{ window = '7d'; percentUsed = 40 }) } | ConvertTo-Json -Depth 4 | Set-Content "$tmp/usage/good.json"
            @{ writtenAt = $now; model = 'Sonnet 5.5'; claude = @(@{ window = '7d'; percentUsed = 90 }) } | ConvertTo-Json -Depth 4 | Set-Content "$tmp/usage/bad.json"
            $sys = $env:SystemDrive
            try {
                $pf = Join-Path $Scripts 'preflight.ps1'
                $common = @('-RepoPath', $tmp, '-DoneCommand', "Write-Output 'ALL CHECKS: FAIL'", '-LiveUsageDir', "$tmp/usage", '-QuotaPs1', "$tmp/none.ps1")
                $out = (pwsh -NoProfile -File $pf @common -StateDir state -PassLine 'ALL CHECKS: PASS' -Disks $sys -MinGB 0.001 -SessionId good 2>&1) -join "`n"
                if ($LASTEXITCODE -ne 0 -or $out -notmatch 'PREFLIGHT SCRIPTED CHECKS PASS') { throw "good preflight failed:`n$out" }
                $out = (pwsh -NoProfile -File $pf @common -StateDir missing -PassLine 'ALL CHECKS: FAIL' -Disks $sys -MinGB 999999 -SessionId bad 2>&1) -join "`n"
                foreach ($c in 'coordinator-model', 'quota-sensor', 'disk-', 'state-folder', 'done-red') {
                    if ($out -notmatch "FAIL $c") { throw "bad preflight did not fail $c`n$out" }
                }
                if ($LASTEXITCODE -eq 0) { throw 'bad preflight exited 0' }
                # A broken done command (its last line is neither the pass nor the fail line) is not RED proof.
                $broken = @('-RepoPath', $tmp, '-DoneCommand', "Write-Output 'boom: command not found'", '-LiveUsageDir', "$tmp/usage", '-QuotaPs1', "$tmp/none.ps1")
                $out = (pwsh -NoProfile -File $pf @broken -StateDir state -PassLine 'ALL CHECKS: PASS' -Disks $sys -MinGB 0.001 -SessionId good 2>&1) -join "`n"
                if ($out -notmatch 'FAIL done-red') { throw "a broken done command passed done-red:`n$out" }
            } finally { Remove-Item $tmp -Recurse -Force }
        }
    },
    @{
        Name = 'ascii: every skill file is pure ASCII'
        Run = {
            $bad = Get-ChildItem $SkillDir -Recurse -File | Where-Object { $_.FullName -notmatch '__pycache__' } |
                Where-Object { [IO.File]::ReadAllBytes($_.FullName) | Where-Object { $_ -gt 127 } | Select-Object -First 1 }
            if ($bad) { throw "non-ASCII bytes in: $($bad.Name -join ', ')" }
        }
    },
    @{
        # Measured floor: about 150K per agent on a recent build run; a lower default makes every cost estimate too small.
        Name = 'cost_floor: pre-flight check 13 default tokens per agent is at least 120K'
        Run = {
            $pf = Get-Content (Join-Path $SkillDir 'references/pre-flight.md') -Raw
            $m = [regex]::Match($pf, 'without one, (\d+)K to (\d+)K')
            if (-not $m.Success) { throw 'pre-flight check 13 lost its "without one, <low>K to <high>K" default' }
            if ([int]$m.Groups[1].Value -lt 120) { throw "pre-flight per-agent default starts at $($m.Groups[1].Value)K; measured runs cost about 150K" }
        }
    }
    ,@{
        Name = 'reviewed_sha_rule: SKILL.md carries the literal Reviewed: <sha>'
        Run = {
            if (-not (Get-Content $Skill -Raw).Contains('Reviewed: <sha>')) { throw 'SKILL.md lost the literal Reviewed: <sha>' }
        }
    }
    ,@{
        Name = 'expect_head_rule: the final judge review compares Reviewed: <sha> with git rev-parse HEAD'
        Run = {
            $s = Get-Content $Skill -Raw
            foreach ($k in @('personal-critic-judge', 'UNATTENDED', 'git rev-parse HEAD', 'Judge review', 'all five seats in one message')) { if (-not $s.Contains($k)) { throw "SKILL.md lost: $k" } }
        }
    }
    ,@{
        Name = 'fixtures_lf: eval fixtures contain no CR bytes (.gitattributes eol=lf)'
        Run = {
            $bad = Get-ChildItem (Join-Path $PSScriptRoot 'fixtures') -Recurse -File |
                Where-Object { $_.FullName -notmatch '__pycache__' } |
                Where-Object { [IO.File]::ReadAllBytes($_.FullName) -contains 13 }
            if ($bad) { throw "CR bytes in fixtures: $($bad.Name -join ', ')" }
        }
    }
)

$pass = 0; $fail = 0
foreach ($t in $tests) {
    try { & $t.Run; $pass++; Write-Host "PASS $($t.Name)" -ForegroundColor Green }
    catch { $fail++; Write-Host "FAIL $($t.Name): $_" -ForegroundColor Red }
}
Remove-Item $Fix -Recurse -Force -ErrorAction SilentlyContinue
if ($fail -eq 0) { Write-Host "EVAL PASS personal-big-project ($pass)" -ForegroundColor Green; exit 0 }
else { Write-Host "EVAL FAIL personal-big-project ($fail of $($pass+$fail))" -ForegroundColor Red; exit 1 }
