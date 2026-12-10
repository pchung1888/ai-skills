# personal-serpapi eval plan

Run: `pwsh -NoProfile -File evals/eval.ps1`. Offline; no SerpApi credit is spent.

The fixtures are shaped from the SerpApi doc pages (search-api, ai-overview, google-trends-api,
youtube-video-transcript, account-api, api-status-and-error-codes). They are not live recordings,
because the key was blank when the skill was built. After the first live run, replace a fixture
with a real response (key scrubbed) if its shape differs. `llms-sample.txt` holds four lines copied
from the live `https://serpapi.com/llms.txt` index.

| Failure mode | Why it matters | Check |
|---|---|---|
| Run spends past the user's cap of 5 | the baseline plan allowed 7 searches with retries | `test_serp.py` cap block |
| A billed search goes uncounted (lost reply, timeout, truncated body, non-JSON or non-object reply, gateway 502) | SerpApi bills when its server finishes, not when the reply arrives | `UNCERTAIN` loop and the real-`fetch` truncated-body assert: the count stays reserved |
| A SerpApi error answer is counted | docs: errored and failed searches are not billed | error block: 400 and 429 refund to 0; an empty-result Success stays counted |
| Same call bought twice in one run | the baseline had no reuse | `REUSED` assert, fetch count stays 1 |
| Key printed or saved | account.json echoes `api_key` and email | leak block scans stdout and every saved file |
| `no_cache`, `async`, `output` or `api_key` sent | `no_cache` always spends; `output=html` is not JSON | refused-params loop, no fetch made |
| An engine name writes outside the run folder | the engine name becomes a file name | `engine=../x` exits 2 |
| Deferred AI Overview token lost | the token expires about 1 minute after the search | OK-line assert: full `python -I` command with the run's `--cap` and a quoted `--out` |
| An odd third-party shape crashes after the search is counted | results are untrusted JSON | `SUMMARY-FAILED` and malformed `ai_overview` asserts |
| A missing value shown as fact | a missing Scholar count is unknown, not 0 | `cited by ?` assert |
| Engine names recalled from memory | a guessed call can still be billed | `engines` lookup on the index fixture; `Look engines up, never recall them` invariant |
| A future ask about a covered engine does not trigger the skill | The user should not need to remember the skill | `triggers` check on the description words |
| The `.env` key not found | The user writes the plain form; Notepad may add a BOM | `load_key` plain, export and BOM cases |
| Paid transcript before free yt-dlp | the baseline went to SerpApi first | `personal-watch first` invariant and the hand-off check |
| A rule silently deleted from SKILL.md | - | invariant list with a calibration mutation |
