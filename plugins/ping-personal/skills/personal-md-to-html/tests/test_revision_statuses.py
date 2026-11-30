"""Tests for `revision.py inject ... --statuses <ledger.json>`, which carries ledger pins into a rebuilt page.

Usage: python test_revision_statuses.py
A ledger pin with verdict done becomes an embedded annotation with rev:status done.
A pin with verdict orphaned (its target is gone from the new page) becomes a pin whose target is missing and whose status is not done.
Without --statuses the output is unchanged. The last line is STATUSES PY TESTS PASS or STATUSES PY TESTS FAIL.
"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parents[2]
REVISION_PY = SKILLS_DIR / "personal-md-to-html" / "revision" / "revision.py"
ROUNDTRIP = SKILLS_DIR / "personal-md-to-html" / "evals" / "revision" / "fixtures" / "roundtrip"
GONE_LINE = "<p data-rev-id=\"steps-p-1\">Wipe the glass panel with a dry cloth.</p>\n"
VERDICT_BY_TARGET = {"intro-h-1": "done", "intro-p-1": "done", "intro-p-2": "kept",
                     "intro-li-1": "kept", "steps-h-1": "kept", "steps-p-1": "orphaned"}


def run_revision(*args):
    run = subprocess.run([sys.executable, str(REVISION_PY), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return run.returncode, (run.stdout + run.stderr).strip()


def annotations_of(page_file):
    text = Path(page_file).read_text(encoding="utf-8")
    found = re.search(r'^<script type="application/ld\+json" id="rev-annotations">(.*?)</script>', text, re.S | re.M)
    return json.loads(found.group(1)) if found else None


class StatusesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        v1_text = (ROUNDTRIP / "v1.html").read_text(encoding="utf-8").replace("\r\n", "\n")
        assert GONE_LINE in v1_text, "fixture changed: the orphan paragraph line is missing"
        source = re.sub(r' data-rev-id="[^"]*"', "", v1_text.replace(GONE_LINE, ""))
        self.source = self.dir / "v2-source.html"
        self.source.write_text(re.sub(r' data-rev-doc="[^"]*"', "", source), encoding="utf-8")
        self.ledger = self.dir / "pins.json"
        code, out = run_revision("extract", ROUNDTRIP / "v1.saved.html", "--out", self.ledger)
        self.assertEqual(code, 0, out)
        rows = json.loads(self.ledger.read_text(encoding="utf-8"))
        for row in rows:
            row["verdict"] = VERDICT_BY_TARGET[row["target"]]
        self.ledger.write_text(json.dumps(rows), encoding="utf-8")
        self.rows = rows
        self.v2 = self.dir / "v2.html"

    def inject(self, *extra):
        return run_revision("inject", self.source, "--out", self.v2, "--carry-ids-from", ROUNDTRIP / "v1.html", "--default", "off", *extra)

    def test_done_pin_gets_done_status(self):
        code, out = self.inject("--statuses", self.ledger)
        self.assertEqual(code, 0, out)
        page = annotations_of(self.v2)
        self.assertIsNotNone(page, "rebuilt page has no annotations block")
        by_id = {item["id"]: item for item in page["items"]}
        done_ids = [r["id"] for r in self.rows if r["verdict"] == "done"]
        self.assertEqual(len(done_ids), 2)
        for pin_id in done_ids:
            self.assertEqual(by_id[pin_id].get("rev:status"), "done", pin_id)

    def test_orphan_pin_target_is_gone(self):
        code, out = self.inject("--statuses", self.ledger)
        self.assertEqual(code, 0, out)
        page = annotations_of(self.v2)
        self.assertIsNotNone(page, "rebuilt page has no annotations block")
        orphan = next(r for r in self.rows if r["verdict"] == "orphaned")
        item = next((i for i in page["items"] if i["id"] == orphan["id"]), None)
        self.assertIsNotNone(item, "orphaned pin was dropped")
        self.assertNotEqual(item.get("rev:status"), "done")
        v2_text = self.v2.read_text(encoding="utf-8")
        self.assertNotIn('data-rev-id="%s"' % orphan["target"], v2_text)

    def test_rebuilt_page_extracts_cleanly(self):
        code, out = self.inject("--statuses", self.ledger)
        self.assertEqual(code, 0, out)
        out_ledger = self.dir / "again.json"
        code, out = run_revision("extract", self.v2, "--out", out_ledger)
        self.assertEqual(code, 0, out)
        statuses = {r["id"]: r["status"] for r in json.loads(out_ledger.read_text(encoding="utf-8"))}
        self.assertEqual(sorted(statuses.values()).count("done"), 2)

    def _status_of_first_row_with(self, **change):
        rows = json.loads(self.ledger.read_text(encoding="utf-8"))
        row = next(r for r in rows if r["verdict"] == "kept")
        row["status"] = "done"
        row.pop("verdict")
        row.update(change)
        self.ledger.write_text(json.dumps(rows), encoding="utf-8")
        code, out = self.inject("--statuses", self.ledger)
        self.assertEqual(code, 0, out)
        item = next(i for i in annotations_of(self.v2)["items"] if i["id"] == row["id"])
        return item.get("rev:status")

    def test_done_with_no_verdict_keeps_done(self):
        self.assertEqual(self._status_of_first_row_with(), "done")

    def test_done_with_open_verdict_resets_to_new(self):
        self.assertEqual(self._status_of_first_row_with(verdict="open"), "new")

    def test_without_statuses_output_is_unchanged(self):
        code, out = self.inject()
        self.assertEqual(code, 0, out)
        first = self.v2.read_text(encoding="utf-8")
        self.assertIsNone(annotations_of(self.v2))
        code, out = self.inject()
        self.assertEqual(code, 0, out)
        self.assertEqual(first, self.v2.read_text(encoding="utf-8"))


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=1).result
    ok = result.wasSuccessful()
    print("STATUSES PY TESTS PASS" if ok else "STATUSES PY TESTS FAIL")
    sys.exit(0 if ok else 1)
