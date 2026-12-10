#requires -Version 7
# Eval grader for personal-return-briefing. See evals/eval-plan.md for the failure-mode map.
# Deterministic red/green grader. Exit 0 = all checks pass; exit 1 = at least one fails.
#
# Usage:
#   pwsh eval.ps1    # run every check
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'

$SkillDir = Resolve-Path (Join-Path $PSScriptRoot '..')
$Skill    = Join-Path $SkillDir 'SKILL.md'
$Gather   = Join-Path $SkillDir 'scripts\gather.py'
$Fixtures = Join-Path $PSScriptRoot 'fixtures'
$Headings = @('## Verdict and what changed', '## Test it yourself', '## Old vs new', '## Decided while you were away')

function Read-Text([string]$Path) { (Get-Content $Path -Raw) -replace "`r`n", "`n" }

# Runs gather.py; returns @{ Code; Text } with stdout and stderr merged.
function Invoke-Gather([string[]]$GatherArgs) {
    $out = (python $Gather @GatherArgs 2>&1 | Out-String) -replace "`r`n", "`n"
    return @{ Code = $LASTEXITCODE; Text = $out }
}
function Get-Page([string]$Fixture) {
    $r = Invoke-Gather @('--state-dir', (Join-Path $Fixtures $Fixture))
    if ($r.Code -ne 0) { throw "gather.py exited $($r.Code) on $Fixture : $($r.Text)" }
    return $r.Text
}

$tests = @(
    @{
        Name = 'skill_frontmatter: name, Use-when description, ASCII, under 120 lines'
        Run = {
            $s = Read-Text $Skill
            if ($s -notmatch '(?m)^name:\s*personal-return-briefing\s*$') { throw 'frontmatter name is not personal-return-briefing' }
            if ($s -notmatch '(?m)^description:\s*Use when') { throw "description must start with 'Use when'" }
            $bad = @([System.IO.File]::ReadAllBytes($Skill) | Where-Object { $_ -gt 127 }).Count
            if ($bad) { throw "$bad non-ASCII bytes in SKILL.md" }
            $n = ($s -split "`n").Count
            if ($n -gt 120) { throw "SKILL.md has $n lines, limit is 120" }
        }
    },
    @{
        Name = 'skill_contract: triggers, sections, walkthrough, score capture and hand-offs are in SKILL.md'
        Run = {
            $s = Read-Text $Skill
            $must = @('/personal-return-briefing', 'brief me', 'what changed while I was away', "I'm back", 'return briefing',
                'FINAL', 'scripts/gather.py', '--state-dir', '--base', 'BRIEFING.md', 'BRIEFING.html',
                'personal-md-to-html', 'personal-copilot-talk', 'one test step per reply', 'NOT DONE:',
                'log_row.py', '--class score', 'return-briefing-scores.jsonl', 'personal-teach-me-how-to-code', 'how does this work',
                'no baseline captured') + $Headings
            foreach ($k in $must) { if ($s -notmatch [regex]::Escape($k)) { throw "SKILL.md lost: $k" } }
            # The four headings must appear in the fixed order.
            $pos = $Headings | ForEach-Object { $s.IndexOf($_) }
            if (($pos -join ',') -ne (($pos | Sort-Object) -join ',')) { throw 'section headings are out of order in SKILL.md' }
        }
    },
    @{
        Name = 'gather_headings: all fixtures print exactly the four H2 headings, in order'
        Run = {
            foreach ($f in 'pass-run', 'fail-run', 'no-baseline-run') {
                $h = @((Get-Page $f) -split "`n" | Where-Object { $_ -match '^## ' })
                if (($h -join '|') -ne ($Headings -join '|')) { throw "$f headings: $($h -join ' | ')" }
            }
        }
    },
    @{
        Name = 'gather_not_done: FAIL and STOPPED verdicts make line 1 start NOT DONE:, PASS does not'
        Run = {
            $first = ((Get-Page 'fail-run') -split "`n")[0]
            if ($first -notmatch '^NOT DONE: FAIL') { throw "fail-run first line: $first" }
            $first = ((Get-Page 'pass-run') -split "`n")[0]
            if ($first -match '^NOT DONE') { throw "pass-run first line is NOT DONE: $first" }
            $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("rb-stopped-" + [guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory $tmp | Out-Null
            try {
                Set-Content (Join-Path $tmp 'run-state.json') '{"verdict": "STOPPED (weekly-cap; 2 of 5 tasks passed)"}'
                $r = Invoke-Gather @('--state-dir', $tmp)
                if (($r.Text -split "`n")[0] -notmatch '^NOT DONE: STOPPED') { throw "STOPPED first line: $(($r.Text -split "`n")[0])" }
            } finally { Remove-Item $tmp -Recurse -Force }
        }
    },
    @{
        Name = 'gather_pairs: both files give an image pair; a missing old file says no baseline captured and shows no fake pair'
        Run = {
            $p = Get-Page 'pass-run'
            if ($p -notmatch '!\[old\]\(proof/T1/home\.old\.png\)') { throw 'pass-run has no old image link' }
            if ($p -notmatch '!\[new\]\(proof/T1/home\.new\.png\)') { throw 'pass-run has no new image link' }
            $n = Get-Page 'no-baseline-run'
            if ($n -notmatch 'no baseline captured') { throw 'no-baseline-run lacks "no baseline captured"' }
            if ($n -match '!\[old\]') { throw 'no-baseline-run shows an old image that does not exist' }
            # big-project's fidelity/index.html is the real old-vs-new page; link it when present only.
            if ($p -notmatch [regex]::Escape('[fidelity/index.html](fidelity/index.html)')) { throw 'pass-run lacks the fidelity page link' }
            if ($n -match 'fidelity/index\.html') { throw 'no-baseline-run links a fidelity page that does not exist' }
        }
    },
    @{
        Name = 'gather_decisions: STATUS.md decision rows are copied; no rows prints none recorded'
        Run = {
            $p = Get-Page 'pass-run'
            if ($p -notmatch [regex]::Escape('| D1 | Fri 11-27 21:10 | Kept the old date format on the home page | Edit the format string in home.asp | 3 of 5 |')) { throw 'decision row D1 not copied' }
            if ((Get-Page 'fail-run') -notmatch '(?s)## Decided while you were away\s+none recorded') { throw 'fail-run should say none recorded' }
        }
    },
    @{
        Name = 'gather_verdict_fallback: run-state.json verdict is used when OWNER-REPORT.md is absent'
        Run = {
            if ((Get-Page 'no-baseline-run') -notmatch 'Verdict: PASS \(2 of 2 tasks') { throw 'run-state.json verdict missing' }
        }
    },
    @{
        Name = 'gather_placeholders: Test it yourself holds exactly 3 numbered placeholders'
        Run = {
            $p = Get-Page 'pass-run'
            $n = [regex]::Matches($p, '(?m)^[123]\. <ACTION>').Count
            if ($n -ne 3) { throw "found $n placeholder steps, need 3" }
        }
    },
    @{
        Name = 'gather_missing_state: a missing state folder exits 1 with a clear message'
        Run = {
            $r = Invoke-Gather @('--state-dir', (Join-Path $Fixtures 'does-not-exist'))
            if ($r.Code -ne 1) { throw "exit code $($r.Code), want 1" }
            if ($r.Text -notmatch 'state folder not found') { throw "message: $($r.Text)" }
        }
    },
    @{
        Name = 'gather_base: --base lists the files changed between the ref and HEAD'
        Run = {
            $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("rb-git-" + [guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory $tmp | Out-Null
            try {
                git -C $tmp init -q
                git -C $tmp config user.email 'eval@example.com'; git -C $tmp config user.name 'eval'
                Set-Content (Join-Path $tmp 'a.txt') 'one'; git -C $tmp add a.txt; git -C $tmp commit -q -m first
                Set-Content (Join-Path $tmp 'b.txt') 'two'; git -C $tmp add b.txt; git -C $tmp commit -q -m second
                $r = Invoke-Gather @('--base', 'HEAD~1', '--repo', $tmp)
                if ($r.Code -ne 0) { throw "exit $($r.Code): $($r.Text)" }
                if ($r.Text -notmatch 'b\.txt') { throw 'diff stat lacks b.txt' }
                if ($r.Text -match 'a\.txt') { throw 'diff stat lists a.txt, which is before the base' }
                $h = @($r.Text -split "`n" | Where-Object { $_ -match '^## ' })
                if (($h -join '|') -ne ($Headings -join '|')) { throw "headings: $($h -join ' | ')" }
            } finally { Remove-Item $tmp -Recurse -Force }
        }
    },
    @{
        Name = 'gather_big_diff: past 30 files the list is per top folder and run output is left out'
        Run = {
            $tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("rb-big-" + [guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory $tmp | Out-Null
            try {
                git -C $tmp init -q
                git -C $tmp config user.email 'eval@example.com'; git -C $tmp config user.name 'eval'
                Set-Content (Join-Path $tmp 'a.txt') 'one'; git -C $tmp add a.txt; git -C $tmp commit -q -m first
                New-Item -ItemType Directory (Join-Path $tmp 'src'), (Join-Path $tmp 'evidence') | Out-Null
                1..35 | ForEach-Object { Set-Content (Join-Path $tmp "src/f$_.txt") "x$_" }
                Set-Content (Join-Path $tmp 'evidence/run.txt') 'log'
                git -C $tmp add -A; git -C $tmp commit -q -m second
                $r = Invoke-Gather @('--base', 'HEAD~1', '--repo', $tmp)
                if ($r.Code -ne 0) { throw "exit $($r.Code): $($r.Text)" }
                if ($r.Text -notmatch 'src/  35 files') { throw "no folder line: $($r.Text)" }
                if ($r.Text -match 'f12\.txt|evidence/run') { throw 'lists single files past the cap or run output' }
                if ($r.Text -notmatch 'not listed: 1 run-output') { throw 'run output not counted' }
            } finally { Remove-Item $tmp -Recurse -Force }
        }
    },
    @{
        Name = 'gather_ascii: every file in the skill folder is pure ASCII (PNG fixtures excepted)'
        Run = {
            foreach ($f in Get-ChildItem $SkillDir -Recurse -File | Where-Object { $_.Extension -ne '.png' -and $_.FullName -notmatch '__pycache__' }) {
                $bad = @([System.IO.File]::ReadAllBytes($f.FullName) | Where-Object { $_ -gt 127 }).Count
                if ($bad) { throw "$bad non-ASCII bytes in $($f.Name)" }
            }
        }
    }
)

$pass = 0; $fail = 0
foreach ($t in $tests) {
    try { & $t.Run; $pass++; Write-Host "PASS $($t.Name)" -ForegroundColor Green }
    catch { $fail++; Write-Host "FAIL $($t.Name): $_" -ForegroundColor Red }
}
if ($fail -eq 0) { Write-Host "EVAL PASS personal-return-briefing ($pass)" -ForegroundColor Green; exit 0 }
else { Write-Host "EVAL FAIL personal-return-briefing ($fail of $($pass+$fail))" -ForegroundColor Red; exit 1 }
