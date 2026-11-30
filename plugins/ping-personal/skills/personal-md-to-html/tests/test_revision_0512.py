"""Tests for the 0.51.2 ledger fields of revision.py: title, color, status and n.

Usage: python test_revision_0512.py [ClassName ...]
With no class names every class runs. The last line is REVISION 0512 TESTS PASS or REVISION 0512 TESTS FAIL.
All page text below is made up; no client page is ever read.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so pytest from any folder finds test_revision

from test_revision import (
    ReportTests, RevisionCase, annotation_item, ledger_rows, saved_page,
)

SETUP_QUOTE = "Setup guide"
INSTALL_QUOTE = "Install the widget before you start the demo."


class LedgerCase(RevisionCase):
    def extract_rows(self, item_list):
        saved = self.write("saved.html", saved_page(item_list))
        ledger_file = self.work / "saved.pins.json"
        exit_code, output = self.run_revision("extract", saved, "--out", ledger_file)
        self.assertEqual(exit_code, 0, output[-300:])
        return ledger_rows(json.loads(ledger_file.read_text(encoding="utf-8")))


class TitleTests(LedgerCase):
    def test_title_reaches_the_ledger_row(self):
        item = annotation_item(1, "intro-h-1", SETUP_QUOTE)
        item["body"]["title"] = "Heading wording"
        rows = self.extract_rows([item])
        self.assertIn("title", rows[0], "the ledger row has no title field")
        self.assertEqual(rows[0]["title"], "Heading wording")

    def test_no_title_gives_empty_string(self):
        rows = self.extract_rows([annotation_item(1, "intro-h-1", SETUP_QUOTE)])
        self.assertIn("title", rows[0], "the ledger row has no title field")
        self.assertEqual(rows[0]["title"], "")

    def test_report_keeps_working_with_titles(self):
        item = annotation_item(1, "intro-h-1", SETUP_QUOTE)
        item["body"]["title"] = "Heading wording"
        rows = self.extract_rows([item])
        self.assertIn("title", rows[0], "the ledger row has no title field")
        rows[0]["verdict"] = "done"
        rows[0]["note"] = "made up note"
        ledger_file = self.write("pins.json", json.dumps(rows))
        v2_file = self.write("v2.html", ReportTests.V2_PAGE)
        exit_code, output = self.run_revision("report", ledger_file, v2_file)
        self.assertEqual(exit_code, 0, output[-200:])
        self.assertEqual(output.strip().splitlines()[-1], "REVISE REPORT OK: 1 pins = 1 done, 0 kept, 0 orphaned")


class ColorTests(LedgerCase):
    def test_color_and_status_reach_the_ledger_row(self):
        item = annotation_item(1, "intro-h-1", SETUP_QUOTE)
        item["rev:color"] = "#ffd166"
        item["rev:status"] = "your-call"
        rows = self.extract_rows([item])
        self.assertIn("color", rows[0], "the ledger row has no color field")
        self.assertIn("status", rows[0], "the ledger row has no status field")
        self.assertEqual(rows[0]["color"], "#ffd166")
        self.assertEqual(rows[0]["status"], "your-call")

    def test_no_color_gives_empty_string(self):
        rows = self.extract_rows([annotation_item(1, "intro-h-1", SETUP_QUOTE)])
        self.assertIn("color", rows[0], "the ledger row has no color field")
        self.assertEqual(rows[0]["color"], "")
        self.assertEqual(rows[0]["status"], "new")

    def test_report_keeps_working_with_colors(self):
        item = annotation_item(1, "intro-h-1", SETUP_QUOTE)
        item["rev:color"] = "#ffd166"
        rows = self.extract_rows([item])
        self.assertIn("color", rows[0], "the ledger row has no color field")
        rows[0]["verdict"] = "kept"
        ledger_file = self.write("pins.json", json.dumps(rows))
        v2_file = self.write("v2.html", ReportTests.V2_PAGE)
        exit_code, output = self.run_revision("report", ledger_file, v2_file)
        self.assertEqual(exit_code, 0, output[-200:])
        self.assertEqual(output.strip().splitlines()[-1], "REVISE REPORT OK: 1 pins = 0 done, 1 kept, 0 orphaned")


class NumberTests(LedgerCase):
    def test_n_reaches_the_ledger_row(self):
        item = annotation_item(1, "intro-h-1", SETUP_QUOTE)
        item["rev:n"] = 7
        rows = self.extract_rows([item])
        self.assertIn("n", rows[0], "the ledger row has no n field")
        self.assertEqual(rows[0]["n"], 7)

    def test_missing_n_is_none_and_extract_succeeds(self):
        rows = self.extract_rows([
            annotation_item(1, "intro-h-1", SETUP_QUOTE),
            annotation_item(2, "intro-p-1", INSTALL_QUOTE),
        ])
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertIn("n", row, "the ledger row has no n field")
            self.assertIsNone(row["n"])

    def test_report_keeps_ledger_order(self):
        rows = self.extract_rows([
            annotation_item(1, "intro-p-1", INSTALL_QUOTE),
            annotation_item(2, "intro-h-1", SETUP_QUOTE),
            annotation_item(3, "intro-p-3", "Wipe the glass panel with a dry cloth."),
        ])
        for row, number in zip(rows, (9, 2, 5)):
            self.assertIn("n", row, "the ledger row has no n field")
            row["n"] = number
            row["verdict"] = "done"
            row["note"] = "made up note"
        id_order = [row["id"] for row in rows]
        ledger_file = self.write("pins.json", json.dumps(rows))
        v2_file = self.write("v2.html", ReportTests.V2_PAGE)  # drops intro-p-3 so pin 3 turns orphaned
        exit_code, output = self.run_revision("report", ledger_file, v2_file)
        self.assertEqual(exit_code, 0, output[-200:])
        reported = json.loads((self.work / "pins.json.reported.json").read_text(encoding="utf-8"))
        self.assertEqual([row["id"] for row in reported], id_order)
        self.assertEqual([row["n"] for row in reported], [9, 2, 5])


if __name__ == "__main__":
    names = sys.argv[1:]
    suite = unittest.TestSuite()
    loader = unittest.defaultTestLoader
    for case in (TitleTests, ColorTests, NumberTests):
        if not names or case.__name__ in names:
            suite.addTests(loader.loadTestsFromTestCase(case))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print("REVISION 0512 TESTS PASS" if result.wasSuccessful() else "REVISION 0512 TESTS FAIL")
    sys.exit(0 if result.wasSuccessful() else 1)
