"""Dry-run every check command of a stage spec once, in a clean shell, BEFORE the stage launches.
A check may fail because its task is not built yet; that is fine. A check that cannot run at all (a missing
command or file, a usage error) or that prints NOT-RUN is broken, and a broken check would fail its task
after the work was done (RETRO #5: hand-written checks once missed an argument and an environment variable).

  python dry_run_checks.py --state-dir docs/proj-123/autopilot --spec docs/proj-123/autopilot/stages/s3.json

Runs from the repo root (inputs.json repoPath, relative to the state folder), each command through the shell,
with a timeout. Prints "DRY OK <id>: ran" or "DRY BROKEN <id>: <reason>" per check (the stage
check is named "stage"), then "DRY RUN PASS (<n> checks)" or "DRY RUN FAIL (<ids>)". Exit 1 on FAIL.
"""
import argparse
import json
import os
import re
import subprocess
import sys

TIMEOUT_S = 120  # a dry run only proves the command starts; a slow check is cut off and counts as ran
BROKEN = re.compile(r"is not recognized as an internal or external command|command not found|"
                    r"No such file or directory|can't open file|cannot find the path|"
                    r"error: unrecognized arguments|error: the following arguments are required|"
                    r"^usage: |\bNOT-RUN\b", re.I | re.M)
NOT_FOUND_EXITS = (127, 9009)  # bash and cmd.exe "command not found"


def checks_of(spec):
    """(id, [commands]) for every non-review task, then ("stage", [command]) for the stage check."""
    out = []
    for step in spec.get("steps", []):
        for t in step if isinstance(step, list) else [step]:
            if t.get("kind") == "review" or not t.get("check"):
                continue
            out.append((t["id"], t["check"] if isinstance(t["check"], list) else [t["check"]]))
    sc = spec.get("stageCheck")
    if isinstance(sc, dict) and sc.get("command"):
        out.append(("stage", [sc["command"]]))
    return out


def dry_run(command, cwd):
    """None when the command ran (any exit code), else the reason it is broken."""
    try:
        r = subprocess.run(command, shell=True, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT_S,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return None
    text = (r.stdout or "") + (r.stderr or "")
    m = BROKEN.search(text)
    if r.returncode in NOT_FOUND_EXITS or m:
        line = (m.group(0) if m else f"exit {r.returncode}").strip()
        return f"{line} ({command})"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--state-dir", required=True, help="Example: docs/proj-123/autopilot")
    ap.add_argument("--spec", required=True, help="Example: docs/proj-123/autopilot/stages/s3.json")
    a = ap.parse_args()
    try:
        spec = json.load(open(a.spec, encoding="utf-8"))
        inputs = json.load(open(os.path.join(a.state_dir, "inputs.json"), encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit(f"DRY RUN FAIL: cannot read the spec or inputs.json: {e}")
    cwd = os.path.join(a.state_dir, str(inputs.get("repoPath", "")))
    bad, n = [], 0
    for tid, commands in checks_of(spec):
        n += 1
        why = next((w for w in (dry_run(c, cwd) for c in commands) if w), None)
        if why:
            bad.append(tid)
            print(f"DRY BROKEN {tid}: {why}")
        else:
            print(f"DRY OK {tid}: ran")
    print(f"DRY RUN FAIL ({', '.join(bad)})" if bad else f"DRY RUN PASS ({n} checks)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
