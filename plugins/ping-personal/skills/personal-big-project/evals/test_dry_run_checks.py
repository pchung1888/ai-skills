"""Self-check for scripts/dry_run_checks.py. Run: python evals/test_dry_run_checks.py   Prints DRY RUN TEST PASS.
A check that fails on purpose (the task is not built yet) is fine; a check that cannot run at all is not."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DRY = os.path.join(HERE, "..", "scripts", "dry_run_checks.py")


def main():
    tmp = tempfile.mkdtemp()
    try:
        state = os.path.join(tmp, "autopilot")
        os.makedirs(os.path.join(state, "stages"))
        json.dump({"repoPath": ".."}, open(os.path.join(state, "inputs.json"), "w"))
        spec = os.path.join(state, "stages", "s2.json")
        json.dump({"steps": [
            {"id": "T1", "check": 'python -c "import sys; sys.exit(1)"'},       # fails: the work is not done yet
            [{"id": "T2", "check": "python does_not_exist_t2.py"},              # cannot run: missing file
             {"id": "T3", "check": "python -c \"print('NOT-RUN: browser missing')\""}],  # NOT-RUN counts as fail
            {"id": "T4", "check": ['python -c "print(1)"']},                    # list form
            {"id": "J1", "kind": "review", "text": "judge"}],                   # review steps have no check
            "stageCheck": {"command": "nosuchtool_xyz --all", "passLine": "ALL OK"}}, open(spec, "w"))
        r = subprocess.run([sys.executable, DRY, "--state-dir", state, "--spec", spec], capture_output=True, text=True)
        out = r.stdout
        assert r.returncode == 1, out
        assert "DRY OK T1" in out and "DRY OK T4" in out, out
        assert "DRY BROKEN T2" in out and "DRY BROKEN T3" in out and "DRY BROKEN stage" in out, out
        assert "J1" not in out, out
        assert out.strip().splitlines()[-1] == "DRY RUN FAIL (T2, T3, stage)", out
        json.dump({"steps": [{"id": "T1", "check": 'python -c "print(2)"'}]}, open(spec, "w"))
        r = subprocess.run([sys.executable, DRY, "--state-dir", state, "--spec", spec], capture_output=True, text=True)
        assert r.returncode == 0 and r.stdout.strip().splitlines()[-1] == "DRY RUN PASS (1 checks)", r.stdout
        print("DRY RUN TEST PASS")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
