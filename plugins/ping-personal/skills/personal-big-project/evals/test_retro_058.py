"""Self-check for the fixes from the 0.58 big-project retro (a run that needed workarounds the scripts now own).
Run: python evals/test_retro_058.py   Prints RETRO 058 TEST PASS. Needs git on PATH."""
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
import check_run  # noqa: E402
import generate  # noqa: E402
import plan_to_stage  # noqa: E402
import run_state  # noqa: E402
import statefiles  # noqa: E402

PY = sys.executable


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def stamp(t):
    return f"{('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')[t.weekday()]} {t:%m-%d %H:%M}"


def must_exit(fn, words):
    try:
        fn()
    except SystemExit as e:
        assert words in str(e), e
        return
    raise AssertionError(f"expected a refusal naming '{words}'")


def stale_usage(tmp):
    """Item 2: a stale live-usage file with a fallback that has no reset is used as it is, never a crash."""
    now = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
    usage = os.path.join(tmp, "usage.json")
    doc = {"writtenAt": "2026-12-06T10:00:00Z", "ctxPct": 30,
           "claude": [{"window": "5h", "percentUsed": 40, "resetsAt": "2026-12-06T13:00:00Z"},
                      {"window": "7d", "percentUsed": 20, "resetsAt": "2026-12-10T09:00:00Z"}]}
    write(usage, json.dumps(doc))
    old = run_state.quota_entries
    try:
        run_state.quota_entries = lambda: [{"window": "5h", "percentUsed": 1, "resetsAt": None},
                                           {"window": "7d", "percentUsed": 1, "resetsAt": None}]
        five, week, reset, ctx, _ = run_state.read_usage(usage, now)
        assert (five, week, reset, ctx) == (40, 20, "2026-12-06T13:00:00Z", 30), (five, week, reset, ctx)
        # the stale reading's 5h window has reset since: its old percentage no longer counts
        five, _, reset, _, _ = run_state.read_usage(usage, now + timedelta(hours=2))
        assert five == 0 and reset == "2026-12-06T19:00:00Z", (five, reset)
        doc["claude"][0]["resetsAt"] = None
        write(usage, json.dumps(doc))
        must_exit(lambda: run_state.read_usage(usage, now), "no 5h reset")
    finally:
        run_state.quota_entries = old


def missing_proof(tmp):
    """Item 7: a UI task that passed without proof is named at record time and passes once proof is copied in."""
    state = os.path.join(tmp, "proofrun")
    run_state.init(state, "s1-web")
    write(os.path.join(state, "stages", "s1-web.json"), json.dumps({"steps": [{"id": "W1", "ui": True}]}))
    journal = os.path.join(tmp, "wf_1.json")
    write(journal, json.dumps({"status": "completed", "result": {"results": {"W1": {"passed": True}}}}))
    run_state.record(state, "launch", ["s1-web", "wf_1"], None, datetime.now(timezone.utc))
    out = run_state.record(state, "result", ["s1-web"], journal, datetime.now(timezone.utc))
    assert out.get("missingProof") == ["W1"] and "record proof s1-web" in out["todo"], out
    must_exit(lambda: run_state.record(state, "proof", ["s1-web", "W1"], None, datetime.now(timezone.utc)), "still holds no")
    os.makedirs(os.path.join(state, "proof", "W1"))
    with open(os.path.join(state, "proof", "W1", "shot.png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    run_state.record(state, "proof", ["s1-web", "W1"], None, datetime.now(timezone.utc))
    st = run_state.load(state)
    assert st["stages"][0]["status"] == "done" and st["stages"][0]["tasks"]["W1"]["outcome"] == "passed", st


def verdict_suffix(tmp):
    """Item 12: 'record checked fail' extends the verdict; the verdict gate still finds the report's copy."""
    state = os.path.join(tmp, "verdict")
    base = "PASS (0 of 0 tasks; 0 deferred, 0 by agents)"
    write(os.path.join(state, "run-state.json"), json.dumps({"verdict": base + " - RUN CHECK FAIL (baselines)", "stages": []}))
    write(os.path.join(state, "OWNER-REPORT.md"), f"# Report\n\nVerdict: {base}\n")
    assert check_run.check_verdict(state) == "", check_run.check_verdict(state)


def npm_scripts(tmp):
    """Item 15: a check that runs Playwright through an npm script counts as launching a browser."""
    root = os.path.join(tmp, "repo")
    write(os.path.join(root, "e2e", "package.json"), json.dumps({"scripts": {"test": "playwright test", "lint": "eslint ."}}))
    assert check_run.launches_browser("npm --prefix e2e run test", (root,))
    assert check_run.launches_browser("cd x && npm --prefix e2e test", (root,))
    assert not check_run.launches_browser("npm --prefix e2e run lint", (root,))


def fidelity_waiver(tmp):
    """Item 16: GOAL-BRIEF.md may waive the old-vs-new page with a reason."""
    state = os.path.join(tmp, "fidelity")
    write(os.path.join(state, "stages", "s1.json"), json.dumps({"steps": [{"id": "W1", "ui": True}]}))
    write(os.path.join(state, "GOAL-BRIEF.md"), "## Old version\nweb/old.asp\n")
    assert "fidelity/index.html" in check_run.check_fidelity(state)
    write(os.path.join(state, "GOAL-BRIEF.md"), "## Old version\nweb/old.asp\n\n## Fidelity waiver\n"
                                                "The plan drops old-vs-new comparison: the new app has no old page per state.\n")
    assert check_run.check_fidelity(state) == ""


def owner_messages(tmp):
    """Items 17 and 18: a re-sent message matches its row by quote; a question right after an owner message is allowed."""
    state = os.path.join(tmp, "owner")
    start = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(hours=3)
    sent = start + timedelta(hours=1)
    text = "Please make the results grid wider and sort it by date"
    lines = [{"type": "user", "timestamp": sent.isoformat(), "message": {"content": text}},
             {"type": "assistant", "timestamp": (sent + timedelta(minutes=3)).isoformat(),
              "message": {"content": [{"type": "tool_use", "name": "AskUserQuestion"}]}}]
    transcript = os.path.join(tmp, "t.jsonl")
    write(transcript, "\n".join(json.dumps(x) for x in lines) + "\n")
    inputs = {"unattendedSince": start.isoformat()}
    late = (sent + timedelta(minutes=40)).astimezone()
    write(os.path.join(state, "log", "owner-feedback.md"),
          "| When | Class | Skill | Missed what | Like | Quote |\n|---|---|---|---|---|---|\n"
          f"| {stamp(late)} | steer | big-project | - | - | {text} |\n")
    assert check_run.check_owner_feedback(state, inputs, transcript) == ""
    write(os.path.join(state, "log", "owner-feedback.md"),
          "| When | Class | Skill | Missed what | Like | Quote |\n|---|---|---|---|---|---|\n"
          f"| {stamp(late)} | steer | big-project | - | - | something else entirely different |\n")
    assert "no feedback row" in check_run.check_owner_feedback(state, inputs, transcript)
    assert check_run.check_no_questions(inputs, transcript) == ""
    lines[1]["timestamp"] = (sent + timedelta(minutes=30)).isoformat()
    write(transcript, "\n".join(json.dumps(x) for x in lines) + "\n")
    assert "asked the owner 1 time" in check_run.check_no_questions(inputs, transcript)


def log_row_cases(tmp):
    """Items 8 and 9: an identical report draft is refused; a half score is accepted everywhere."""
    state = os.path.join(tmp, "logrow")
    write(os.path.join(state, "inputs.json"), json.dumps({"caps": {}}))
    draft = os.path.join(tmp, "draft.md")
    write(draft, "Stage two is done and stage three started.\n")
    lr = os.path.join(SCRIPTS, "log_row.py")
    first = subprocess.run([PY, lr, "report", "--state-dir", state, "--file", draft], capture_output=True, text=True)
    assert first.returncode == 0, first.stdout
    again = subprocess.run([PY, lr, "report", "--state-dir", state, "--file", draft], capture_output=True, text=True)
    assert again.returncode == 2 and "identical to the last saved report" in again.stdout, again.stdout
    score = subprocess.run([PY, lr, "owner", "--state-dir", state, "--class", "score", "--like", "4.5", "--quote", "how about 4.5"],
                           capture_output=True, text=True)
    assert score.returncode == 0, score.stdout
    assert check_run.check_owner_score(state) == ""
    assert statefiles.score_value("4.5") == 4.5 and statefiles.score_value("4") == 4 and statefiles.score_value("6") is None
    bad = subprocess.run([PY, lr, "owner", "--state-dir", state, "--class", "score", "--like", "4.3"], capture_output=True, text=True)
    assert bad.returncode == 2, bad.stdout


def chains(tmp):
    """Items 3 and 4: only top-level chains split; 'fails:' commands must fail; placeholders and late readers refused."""
    assert generate.split_chain("python a.py && (cd e2e && npx playwright test)")[0] == ["python a.py", "(cd e2e && npx playwright test)"]
    assert generate.split_chain("set X=1 && python a.py && python b.py")[0] == ["set X=1 && python a.py", "python b.py"]
    assert generate.split_chain('python -c "a && b"')[0] == ['python -c "a && b"']
    assert generate.split_chain("a || b")[1] is True
    assert plan_to_stage.parse_check("`python lint.py && fails: python -m pytest t.py`") == ["python lint.py", "fails: python -m pytest t.py"]
    t = {"id": "T1", "check": ["python lint.py", "fails: python -m pytest t.py"]}
    generate.prepare_check(t, tmp, write_checks=True)
    doc = json.load(open(os.path.join(tmp, "checks", "T1.json")))
    assert doc["expectFail"] == [2] and doc["commands"][1] == "python -m pytest t.py" and t["passLine"] == "T1 CHECK PASS", doc
    must_exit(lambda: generate.prepare_check({"id": "T2", "check": "python checks/TBD.py"}, tmp, False), "placeholder")
    must_exit(lambda: generate.refuse_chain("python a.py && python b.py", "T3"), "chains commands")
    generate.refuse_chain("(cd e2e && npx playwright test)", "T3")
    spec = {"steps": [{"id": "R1", "agent": "ping-personal:ms-mario", "phase": "P", "kind": "review", "text": "review", "estimateK": 10},
                      {"id": "T4", "agent": "ping-personal:bunny", "phase": "P", "text": "fix the R1 findings",
                       "check": "python -m pytest tests/test_a.py -q", "estimateK": 10}]}
    must_exit(lambda: generate.stage_body(spec, tmp, write_checks=False), "only when the stage ends")


def run_check_expect_fail(tmp):
    """Item 3: run_check.py runs expectFail commands as RED beside passing ones."""
    path = os.path.join(tmp, "rc.json")
    ok, bad = f'"{PY}" -c "import sys; sys.exit(0)"', f'"{PY}" -c "import sys; sys.exit(1)"'
    write(path, json.dumps({"task": "T9", "commands": [ok, bad], "expect": "pass", "expectFail": [2]}))
    out = subprocess.run([PY, os.path.join(SCRIPTS, "run_check.py"), path], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip().endswith("T9 CHECK PASS"), out.stdout
    write(path, json.dumps({"task": "T9", "commands": [ok, ok], "expect": "pass", "expectFail": [2]}))
    out = subprocess.run([PY, os.path.join(SCRIPTS, "run_check.py"), path], capture_output=True, text=True)
    assert out.returncode == 1, out.stdout


def graders(tmp):
    """Items 5 and 22: generate signs a grader made after baseCommit; a check script that is nowhere is refused."""
    repo = os.path.join(tmp, "grepo")
    os.makedirs(repo)
    git = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    write(os.path.join(repo, "a.txt"), "a\n")
    git("add", "a.txt")
    git("commit", "-q", "-m", "base")
    base = git("rev-parse", "HEAD")
    write(os.path.join(repo, "checks", "grade.py"), "print('ok')\n")
    state = os.path.join(repo, "state")
    write(os.path.join(state, "inputs.json"), json.dumps({"repoPath": "..", "baseCommit": base}))
    spec = {"name": "s2", "steps": [{"id": "T1", "check": "python checks/grade.py"}]}
    with redirect_stdout(io.StringIO()):
        generate.sign_graders(state, {"repoPath": "..", "baseCommit": base}, spec)
        generate.sign_graders(state, {"repoPath": "..", "baseCommit": base}, spec)  # signed once, not twice
    rows = [r for r in statefiles.table_rows(os.path.join(state, "log", "decisions.md")) if r[1].startswith("check-signoff: checks/grade.py")]
    assert len(rows) == 1, rows
    must_exit(lambda: generate.missing_check_file({"id": "T2", "check": "python checks/nowhere.py", "text": "fix it"}, state, repo),
              "does not exist")
    generate.missing_check_file({"id": "T3", "check": "python checks/nowhere.py", "text": "write checks/nowhere.py"}, state, repo)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for case in (stale_usage, missing_proof, verdict_suffix, npm_scripts, fidelity_waiver, owner_messages,
                     log_row_cases, chains, run_check_expect_fail, graders):
            case(tmp)
    print("RETRO 058 TEST PASS")


if __name__ == "__main__":
    main()
