#!/usr/bin/env python3
"""
Behavioral tests for lib/gemini_seat.py. No real agy call: subprocess.run and the
binary lookup are replaced, so the tests run on any box in under a second.
Exit 0 = all pass; 1 = failures.
"""

import os
import sys
import tempfile
from pathlib import Path

LIB_DIR = Path(__file__).resolve().parent.parent / "lib"
sys.path.insert(0, str(LIB_DIR))

import gemini_seat as gs


class Fake:
    """Stands in for subprocess.run and records every call."""

    def __init__(self, out="", code=0):
        self.out, self.code, self.calls = out, code, []

    def __call__(self, cmd, **kw):
        brief = ""
        if "--add-dir" in cmd:
            p = os.path.join(cmd[cmd.index("--add-dir") + 1], "brief.md")
            brief = open(p, encoding="utf-8").read()
        self.calls.append({"cmd": cmd, "kw": kw, "brief": brief})
        return type("R", (), {"returncode": self.code, "stdout": self.out, "stderr": ""})()


def _setup(out="", code=0, agy="C:/fake/agy.exe"):
    fake = Fake(out, code)
    gs.subprocess.run = fake
    gs.find_agy = lambda: agy
    return fake


def _brief(text):
    f = tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8")
    f.write(text)
    f.close()
    return f.name


def _assert(cond, msg):
    if not cond:
        raise AssertionError(msg)


def test_probe_needs_probe_ok():
    """Exit 0 from agy is not enough: a sign-in prompt also exits 0."""
    _setup("Opening authentication page in your browser. Do you want to continue? [Y/n]:")
    _assert(gs.probe() == 2, "sign-in prompt must count as unavailable")
    _setup("PROBE_OK")
    _assert(gs.probe() == 0, "PROBE_OK must count as available")


def test_missing_agy_skips_without_a_process():
    fake = _setup("PROBE_OK", agy="")
    _assert(gs.probe() == 2, "no agy -> exit 2")
    _assert(fake.calls == [], "no agy must start no process")


def test_read_only_flags_and_closed_stdin():
    fake = _setup("PROBE_OK")
    gs.probe()
    c = fake.calls[0]
    _assert(c["cmd"][c["cmd"].index("--mode") + 1] == "plan", "must run in plan (read-only) mode")
    _assert("--disable-slash-commands" not in c["cmd"], "that flag turns plan mode off")
    _assert("--dangerously-skip-permissions" not in c["cmd"], "never skip permissions")
    _assert(c["kw"].get("stdin") is gs.subprocess.DEVNULL, "stdin must be closed")


def test_review_redacts_owner_words():
    fake = _setup('findings\n{"VOTE": "PASS", "why": "ok"}')
    b = _brief("# Brief\n## Requirement\nPing said: secret plan words\n## Artifact\n| ASK:make it blue | x |\n")
    _assert(gs.review(b, None, 60) == 0, "review should pass")
    sent = fake.calls[0]["brief"]
    _assert("secret plan words" not in sent and "withheld from cross-vendor seat" in sent, "Requirement not stripped")
    _assert("make it blue" not in sent and "ASK:[withheld]" in sent, "ASK cell not stripped")
    _assert("## Artifact" in sent, "the artifact must survive redaction")
    _assert("Do not edit any files" in sent, "read-only line missing")


def test_review_refuses_secrets():
    fake = _setup("x")
    b = _brief("diff\n+key = AIzaSyD-example-not-real\n")
    _assert(gs.review(b, None, 60) == 4, "secret marker must exit 4")
    _assert(fake.calls == [], "a refused brief must never reach agy")


def test_review_failure_is_unavailable():
    _setup("boom", code=1)
    _assert(gs.review(_brief("artifact"), None, 60) == 2, "agy failure -> exit 2")


def test_denied_tool_is_unavailable():
    """agy exits 0 when a denied shell call ended the turn; that is not an answer."""
    _setup('jetski: no output produced - a tool required the "command" permission ...', code=0)
    _assert(gs.review(_brief("artifact"), None, 60) == 2, "denied-tool turn must exit 2")


TESTS = [test_denied_tool_is_unavailable, test_probe_needs_probe_ok, test_missing_agy_skips_without_a_process,
         test_read_only_flags_and_closed_stdin, test_review_redacts_owner_words,
         test_review_refuses_secrets, test_review_failure_is_unavailable]

fails = 0
for t in TESTS:
    real_run, real_find = gs.subprocess.run, gs.find_agy
    try:
        t()
        print(f"PASS {t.__name__}")
    except Exception as exc:
        fails += 1
        print(f"FAIL {t.__name__}: {exc}", file=sys.stderr)
    finally:
        gs.subprocess.run, gs.find_agy = real_run, real_find
print(f"\ngemini_seat behavioral: {len(TESTS) - fails} passed, {fails} failed")
sys.exit(1 if fails else 0)
