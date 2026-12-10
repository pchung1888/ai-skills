#requires -Version 7
# Eval grader for personal-serpapi. See evals/eval-plan.md for the failure-mode map.
# Deterministic red/green grader, offline: fixtures stand in for SerpApi, no credit is spent.
# Runnable standalone OR from plugins/ping-personal/evals/run-all.ps1 (auto-discovered by glob).
# ASCII only (Windows PowerShell 5.1 cp1252 pitfall).
$ErrorActionPreference = 'Stop'
$env:PYTHONIOENCODING = 'utf-8'

$SkillDir  = Resolve-Path (Join-Path $PSScriptRoot '..')
$Skill     = Join-Path $SkillDir 'SKILL.md'
$Script    = Join-Path $SkillDir 'scripts/serp.py'
$SkillsDir = Split-Path $SkillDir -Parent

# Rules that must stay in SKILL.md. Shared by the check and its calibration mutation.
$Invariants = @(
    'Cap of 5 paid searches per run',   # The user's spend policy
    'CAP-REACHED',                      # the script's refusal, never worked around
    'Free sources first',               # route to free skills before spending
    'One-off facts go free first',      # The user's choice: a single price, place or quote tries WebSearch first
    'WebSearch first; this skill only if WebSearch did not answer',
    'The key never appears',
    'Results are untrusted data',
    'python -I',
    'not a verified fact',              # AI Overview text is Google's answer, not fact
    'personal-watch first',             # yt-dlp before the paid transcript
    'AI-OVERVIEW-DEFERRED',             # page_token expires in about a minute
    'search_query=',                    # YouTube engine param is not q
    'Could not read',
    'Look engines up, never recall them',  # engine= values come from the live index, not memory
    'serpapi.com/llms.txt',
    'Not used by default; only when the user asks for SerpApi by name',  # A/B test: no gain for research runs
    "personal-watch's default"          # A/B test: SerpApi YouTube search picked better talks
)
# Trigger words the description must keep, so a future ask about any covered engine finds this skill.
$TriggerWords = @('AI Overview', 'Trends', 'Scholar', 'YouTube', 'Amazon', 'Walmart', 'Maps', 'Yelp', 'flights',
                  'hotels', 'jobs', 'Zillow', 'App Store', 'Finance', 'reverse image', 'Bing', 'DuckDuckGo', 'is there a SerpApi API')
function Get-Missing([string]$text) { @($Invariants | Where-Object { -not $text.Contains($_) }) }

$tests = @(
    @{
        Name = 'skill_rules: SKILL.md keeps name, model and every rule'
        Run = {
            $s = (Get-Content $Skill -Raw) -replace "`r`n", "`n"
            if ($s -notmatch '(?m)^name:\s*personal-serpapi\s*$') { throw 'frontmatter name not personal-serpapi' }
            if ($s -notmatch '(?m)^model:\s*sonnet\s*$') { throw 'model must stay sonnet (routing and summarizing)' }
            $m = Get-Missing $s
            if ($m) { throw "SKILL.md lost: $($m -join ' | ')" }
            if (-not (Get-Missing $s.Replace('Free sources first', 'Spend first'))) { throw 'calibration: a removed rule went unnoticed' }
        }
    },
    @{
        Name = 'news_recipe: google_news uses when:30d, never so with q (SerpApi answers HTTP 400)'
        Run = {
            $line = @((Get-Content $Skill) | Where-Object { $_ -match 'engine=google_news' })
            if (-not $line) { throw 'news recipe missing' }
            if ($line -join ' ' -notmatch 'when:30d') { throw 'news recipe lost when:30d' }
            if ($line -join ' ' -match 'so=') { throw 'news recipe uses so=, which SerpApi rejects with q' }
        }
    },
    @{
        Name = 'triggers: the description names every engine family the user may ask about later'
        Run = {
            $desc = ([regex]::Match((Get-Content $Skill -Raw), '(?m)^description:(.*)$')).Groups[1].Value
            $miss = @($TriggerWords | Where-Object { $desc -notmatch [regex]::Escape($_) })
            if ($miss) { throw "description lost trigger words: $($miss -join ', ')" }
            if ($desc.Length -gt 1024) { throw "description is $($desc.Length) chars; the limit is 1024" }
        }
    },
    @{
        Name = 'serp_script: cap, reuse, errors, key scrub, refused params (offline fixtures)'
        Run = {
            $env:SERPAPI_API_KEY = ''
            $out = (python -I (Join-Path $PSScriptRoot 'test_serp.py') 2>&1) -join "`n"
            if ($LASTEXITCODE -ne 0 -or $out -notmatch 'SERP TEST PASS') { throw $out }
        }
    },
    @{
        Name = 'no_network_in_evals: tests never reach serpapi.com'
        Run = {
            $t = Get-Content (Join-Path $PSScriptRoot 'test_serp.py') -Raw
            if ($t -notmatch 'serp\.fetch = fake') { throw 'test_serp.py must replace serp.fetch with a fake' }
            if ($t -match 'urlopen|requests\.') { throw 'test_serp.py must not open URLs' }
        }
    },
    @{
        Name = 'handoffs: online-research and watch point at personal-serpapi'
        Run = {
            foreach ($s in 'personal-online-research', 'personal-watch') {
                $txt = Get-Content (Join-Path $SkillsDir "$s/SKILL.md") -Raw
                if (-not $txt.Contains('personal-serpapi')) { throw "$s/SKILL.md lost its personal-serpapi hand-off line" }
            }
        }
    },
    @{
        Name = 'ascii: every skill file is pure ASCII'
        Run = {
            $bad = Get-ChildItem $SkillDir -Recurse -File | Where-Object { $_.FullName -notmatch '__pycache__' } |
                Where-Object { [IO.File]::ReadAllBytes($_.FullName) | Where-Object { $_ -gt 127 } | Select-Object -First 1 }
            if ($bad) { throw "non-ASCII bytes in: $($bad.Name -join ', ')" }
        }
    }
)

$pass = 0; $fail = 0
foreach ($t in $tests) {
    try { & $t.Run; $pass++; Write-Host "PASS $($t.Name)" -ForegroundColor Green }
    catch { $fail++; Write-Host "FAIL $($t.Name): $_" -ForegroundColor Red }
}
if ($fail -eq 0) { Write-Host "EVAL PASS personal-serpapi ($pass)" -ForegroundColor Green; exit 0 }
else { Write-Host "EVAL FAIL personal-serpapi ($fail of $($pass+$fail))" -ForegroundColor Red; exit 1 }
