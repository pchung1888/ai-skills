"""Print the facts half of a return briefing (BRIEFING.md) as a markdown skeleton.

Two modes, both read-only:
  python gather.py --state-dir <big-project state folder> [--repo <git repo>] [--out BRIEFING.md]
  python gather.py --base <git ref> [--repo <git repo>] [--out BRIEFING.md]

The page always has these four H2 sections, in this order:
  ## Verdict and what changed / ## Test it yourself / ## Old vs new / ## Decided while you were away
This script copies facts only (verdict line, change list, screenshot pairs, decision rows). The model
fills the three "Test it yourself" steps, because a script cannot pick which changes are riskiest.

Exit codes: 0 = skeleton written, 1 = missing state folder or bad arguments.
"""
import argparse
import json
import os
import re
import subprocess
import sys

HEADINGS = ("## Verdict and what changed", "## Test it yourself", "## Old vs new",
            "## Decided while you were away")
NOT_DONE_WORDS = ("FAIL", "STOPPED")
NO_BASELINE = "no baseline captured"
SHOT_DIRS = ("proof", "evidence")  # big-project saves screenshots under proof/<task>/ and evidence/
RUN_OUTPUT = {"evidence", "proof", "scratch", "journals", "test-results", "playwright-report"}  # folders of run output
MAX_FILES = 30  # past this many changed files the list is one line per top folder
SHOT_RE = re.compile(r"^(?P<name>.+)\.(?P<side>old|new)\.(png|jpg|jpeg|gif|webp)$", re.I)


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def read_json(path):
    try:
        return json.loads(read(path)) or {}
    except ValueError:
        return {}


def section_lines(text, heading):
    """Lines under an H2 heading, up to the next H2."""
    out, on = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            on = line.strip().lower() == heading.lower()
            continue
        if on:
            out.append(line.rstrip())
    return out


def verdict_of(state):
    """Verdict text from OWNER-REPORT.md ("Verdict: ..."), else run-state.json "verdict", else ''."""
    m = re.search(r"(?m)^Verdict:\s*(.+?)\s*$", read(os.path.join(state, "OWNER-REPORT.md")))
    if m:
        return m.group(1)
    return str(read_json(os.path.join(state, "run-state.json")).get("verdict") or "")


def is_not_done(verdict):
    v = verdict.strip().upper()
    return v.startswith(NOT_DONE_WORDS) or "RUN CHECK FAIL" in v


def diff_stat(repo, base):
    """The change list: each file when there are at most MAX_FILES, else one line per top folder. Run output
    (evidence, proof, scratch, journals, test results) and binary files are left out and counted on one line:
    a past run changed 1200 files, most of them evidence, which no reader could link line by line."""
    if not base:
        return "no base commit recorded in inputs.json, so no change list"
    try:
        r = subprocess.run(["git", "-C", repo, "diff", "--numstat", f"{base}...HEAD"],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return f"git diff unavailable: {e}"
    if r.returncode != 0:
        return f"git diff failed for base {base}: {r.stderr.strip()}"
    kept, skipped = [], 0
    for line in r.stdout.splitlines():
        parts = line.split("\t", 2)
        if len(parts) != 3:
            continue
        added, removed, path = parts
        if added == "-" or RUN_OUTPUT & set(path.lower().split("/")[:-1]):
            skipped += 1
            continue
        kept.append((path, int(added), int(removed)))
    if not kept and not skipped:
        return f"no changes between {base} and HEAD"
    if len(kept) <= MAX_FILES:
        out = [f"{p}  +{a} -{d}" for p, a, d in kept]
    else:
        folders = {}
        for p, a, d in kept:
            top = p.split("/")[0] + "/" if "/" in p else p
            n, a0, d0 = folders.get(top, (0, 0, 0))
            folders[top] = (n + 1, a0 + a, d0 + d)
        out = [f"{k}  {n} files  +{a} -{d}" for k, (n, a, d) in sorted(folders.items(), key=lambda x: -x[1][0])]
    if skipped:
        out.append(f"(not listed: {skipped} run-output or binary files: {', '.join(sorted(RUN_OUTPUT))})")
    return "\n".join(out)


def shot_pairs(state):
    """{name: {'old': path, 'new': path}} for every .old/.new screenshot under proof/ and evidence/."""
    pairs = {}
    for d in SHOT_DIRS:
        for root, _, files in os.walk(os.path.join(state, d)):
            for fn in sorted(files):
                m = SHOT_RE.match(fn)
                if m:
                    key = os.path.relpath(os.path.join(root, m.group("name")), state).replace(os.sep, "/")
                    pairs.setdefault(key, {})[m.group("side").lower()] = os.path.join(root, fn)
    return pairs


def old_vs_new(state, out_dir):
    lines = ["| State | Old | New |", "|---|---|---|"]
    pairs = shot_pairs(state) if state else {}
    for name in sorted(pairs):
        cell = {}
        for side in ("old", "new"):
            p = pairs[name].get(side)
            if p and os.path.isfile(p):
                cell[side] = f"![{side}]({os.path.relpath(p, out_dir).replace(os.sep, '/')})"
            else:
                cell[side] = NO_BASELINE if side == "old" else "no new screenshot"
        lines.append(f"| {name} | {cell['old']} | {cell['new']} |")
    if not pairs:
        lines.append(f"| (none) | {NO_BASELINE} | {NO_BASELINE} |")
    # A rebuild with an old version has big-project's side-by-side page; link it first.
    fidelity = os.path.join(state, "fidelity", "index.html") if state else ""
    if fidelity and os.path.isfile(fidelity):
        link = os.path.relpath(fidelity, out_dir).replace(os.sep, "/")
        lines = [f"Side-by-side page (old and new, every state): [{link}]({link})", ""] + lines
    return lines


def decision_rows(state):
    """The table under "## Decisions taken without the owner" in STATUS.md, copied as it is."""
    rows = [l for l in section_lines(read(os.path.join(state, "STATUS.md")),
                                     "## Decisions taken without the owner") if l.startswith("|")]
    return rows if len(rows) > 2 else ["none recorded"]


def build(state, repo, base, out_dir):
    inputs = read_json(os.path.join(state, "inputs.json")) if state else {}
    if state:
        verdict = verdict_of(state) or "no verdict recorded"
        base = base or inputs.get("baseCommit") or ""
        what = [l for l in section_lines(read(os.path.join(state, "OWNER-REPORT.md")), "## What changed") if l.strip()]
    else:
        verdict, what = f"no run verdict (git diff mode, base {base})", []
    top = [f"NOT DONE: {verdict}", ""] if is_not_done(verdict) else []
    out = top + ["# Return briefing", "", HEADINGS[0], "", f"Verdict: {verdict}", ""]
    out += what + [""] if what else []
    out += ["Files changed (git diff, lines added and removed):", "", "```", diff_stat(repo, base), "```", ""]
    out += [HEADINGS[1], "",
            "<!-- The model replaces each line with: the action, the exact thing to look at, the expected",
            "result copied from the run evidence. Example: 1. Open page X and click Save -> look at the",
            "status bar -> expect 'Saved 3 rows' (evidence/T3.txt). For an app a person starts, step 1 is",
            "always: in a NEW terminal, start it exactly as the README says and sign in once. -->",
            "1. <ACTION> -> look at <WHAT> -> expect <RESULT FROM EVIDENCE>",
            "2. <ACTION> -> look at <WHAT> -> expect <RESULT FROM EVIDENCE>",
            "3. <ACTION> -> look at <WHAT> -> expect <RESULT FROM EVIDENCE>", ""]
    out += [HEADINGS[2], ""] + old_vs_new(state, out_dir) + [""]
    out += [HEADINGS[3], ""] + (decision_rows(state) if state else ["none recorded (no state folder)"]) + [""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--state-dir", help="big-project state folder. Example: docs/proj-1/autopilot")
    ap.add_argument("--base", help="git ref to diff against HEAD. Example: main")
    ap.add_argument("--repo", default=os.getcwd(), help="git repo for the diff (default: current folder)")
    ap.add_argument("--out", help="write the skeleton here instead of printing it. Example: BRIEFING.md")
    a = ap.parse_args()
    if bool(a.state_dir) == bool(a.base):
        print("error: give exactly one of --state-dir or --base", file=sys.stderr)
        return 1
    if a.state_dir and not os.path.isdir(a.state_dir):
        print(f"error: state folder not found: {a.state_dir}", file=sys.stderr)
        return 1
    state = os.path.abspath(a.state_dir) if a.state_dir else None
    out_dir = os.path.dirname(os.path.abspath(a.out)) if a.out else (state or os.getcwd())
    text = build(state, a.repo, a.base, out_dir)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
