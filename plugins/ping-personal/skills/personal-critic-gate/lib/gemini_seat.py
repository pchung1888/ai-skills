"""
gemini_seat.py -- the Gemini (Antigravity `agy` CLI) reviewer seat for
personal-critic-gate and personal-critic-judge.

Usage:
    python gemini_seat.py --probe
        Exit 0 and print "GEMINI_PROBE_OK <seconds>s <model>" when agy answers.
        Exit 2 and print "GEMINI_UNAVAILABLE: <reason>" otherwise (skip the seat).
    python gemini_seat.py --review --brief-file <path> --cwd <repo root>
        Runs one read-only review and prints the model's answer.
        Exit 0 = answered, 2 = agy missing/failed/timed out, 4 = brief holds a secret marker.

Availability check order (cheapest first): find the agy binary on disk (no process
starts, so boxes without agy skip in milliseconds), then one live probe that must
print PROBE_OK. agy exits 0 even when it is stuck at a sign-in prompt, so the exit
code alone never counts as available.

Model: PING_PERSONAL_AGY_MODEL env var, else gemini-4-neon-high.
Example: set PING_PERSONAL_AGY_MODEL=gemini-4-neon-medium for a cheaper seat.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

DEFAULT_MODEL = "gemini-4-neon-high"
PROBE_PROMPT = "Reply with only the word PROBE_OK and nothing else."
READ_ONLY_LINE = "Review only. Do not edit any files. Do not run state-changing commands."
# Headless agy cannot ask permission, so any shell command is auto-denied and the
# turn ends with no answer. Steer the seat to file-read tools only.
TOOLS_LINE = "Use only file-read tools. Do not run any shell command: headless mode denies it."
NO_OUTPUT_MARK = "no output produced"
SECRET_MARKERS = ("PRIVATE KEY", "glpat-", "AIza", "xoxb-", "ghp_", "sk-ant-")
SECRET_RE = re.compile(r"\bsk-[A-Za-z0-9]{20,}")


def find_agy() -> str:
    """Path to agy, or "" when it is not installed. A session started before the
    install has a stale PATH, so the default install folder is checked too."""
    found = shutil.which("agy")
    if found:
        return found
    local = os.environ.get("LOCALAPPDATA", "")
    candidate = os.path.join(local, "agy", "bin", "agy.exe") if local else ""
    return candidate if candidate and os.path.isfile(candidate) else ""


def model_id() -> str:
    return os.environ.get("PING_PERSONAL_AGY_MODEL", "").strip() or DEFAULT_MODEL


def redact(text: str) -> str:
    """Owner's words never leave for another vendor: drop any ## Requirement
    section and every ASK:<fragment> cell (personal-critic-gate cross-vendor rule)."""
    text = re.sub(r"(?ms)^## Requirement\b.*?(?=^## |\Z)",
                  "## Requirement\n[requirement withheld from cross-vendor seat]\n\n", text)
    return re.sub(r"ASK:[^|\n]*", "ASK:[withheld]", text)


def secret_marker(text: str) -> str:
    for m in SECRET_MARKERS:
        if m in text:
            return m
    hit = SECRET_RE.search(text)
    return hit.group(0)[:5] + "..." if hit else ""


def build_cmd(agy: str, prompt: str, model: str, timeout_s: int, add_dir: str = "") -> list:
    # --mode plan is the read-only mode. Never add --disable-slash-commands: agy then
    # prints "--mode plan has no effect" and the seat could write files.
    cmd = [agy, "-p", prompt, "--mode", "plan", "--model", model,
           "--print-timeout", f"{timeout_s}s"]
    if add_dir:
        cmd += ["--add-dir", add_dir]
    return cmd


def run(cmd: list, timeout_s: int, cwd: str = None):
    """Returns (exit code, combined output). stdin is closed so agy can never hang
    waiting for keyboard input."""
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                           timeout=timeout_s + 30, cwd=cwd, encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    except OSError as exc:
        return 127, str(exc)


def probe(timeout_s: int = 60) -> int:
    agy = find_agy()
    if not agy:
        print("GEMINI_UNAVAILABLE: agy not installed")
        return 2
    model = model_id()
    start = time.time()
    code, out = run(build_cmd(agy, PROBE_PROMPT, model, timeout_s), timeout_s)
    took = time.time() - start
    if code == 0 and "PROBE_OK" in out:
        print(f"GEMINI_PROBE_OK {took:.0f}s {model}")
        return 0
    reason = "timed out" if code == 124 else f"exit {code}, no PROBE_OK (sign-in needed?)"
    print(f"GEMINI_UNAVAILABLE: {reason}")
    return 2


def review(brief_file: str, cwd: str, timeout_s: int) -> int:
    agy = find_agy()
    if not agy:
        print("GEMINI_UNAVAILABLE: agy not installed")
        return 2
    with open(brief_file, encoding="utf-8") as f:
        text = f.read()
    hit = secret_marker(text)
    if hit:
        print(f"GEMINI_REFUSED: brief holds a secret marker ({hit}); not sent")
        return 4
    text = redact(text) + "\n\n" + READ_ONLY_LINE + "\n" + TOOLS_LINE + "\nWrite in English, ASCII only.\n"
    # agy ignores stdin, and a long brief would overflow the command line, so the
    # brief goes in a temp file that agy reads with its read-only file tool.
    tmp = tempfile.mkdtemp(prefix="gemini-seat-")
    try:
        path = os.path.join(tmp, "brief.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        prompt = f"Read the file {path} and do exactly what it says. {READ_ONLY_LINE} {TOOLS_LINE}"
        code, out = run(build_cmd(agy, prompt, model_id(), timeout_s, add_dir=tmp), timeout_s, cwd=cwd)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # agy exits 0 even when a denied tool call ended the turn with no answer.
    if code != 0 or NO_OUTPUT_MARK in out or not out.strip():
        print(f"GEMINI_UNAVAILABLE: review exit {code}: {out[-300:]}")
        return 2
    print(out)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Gemini reviewer seat via the agy CLI.")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--review", action="store_true")
    ap.add_argument("--brief-file")
    ap.add_argument("--cwd", default=None, help="Repo root so the seat can open cited files.")
    ap.add_argument("--timeout", type=int, default=0, help="Seconds. Default 60 probe, 600 review.")
    a = ap.parse_args()
    if a.probe:
        return probe(a.timeout or 60)
    if a.review and a.brief_file:
        return review(a.brief_file, a.cwd, a.timeout or 600)
    ap.error("use --probe, or --review --brief-file <path>")
    return 1


if __name__ == "__main__":
    sys.exit(main())
