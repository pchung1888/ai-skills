"""Layout diversity test for `md-to-html.py --style v2` (task B1, written RED first).

Contract for task B2: a v2 page marks every template block with `data-template="<name>"` and every
section with `data-shape="<shape>"`. The layout signature is the ordered list of those pairs. Three
different plans must not share one signature.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]

PLAN_A = """# Opening a small bakery

A writer, an editor and a legal reviewer pass a draft back and forth until it is approved.

## Choosing a site

Should we rent the corner shop or the market stall? Go or no go depends on cost.

## Sales so far

Orders per month grew from 120 in January to 310 in December, a 158 percent rise.
"""

PLAN_B = """# Training a new cook

A new cook must first learn knife skills, then sauces, then plating, in that order.

## Plan A versus plan B

Plan A versus plan B, set side by side on price and speed, instead of one plan.

## What went wrong on Friday

The oven failed. We ruled out the gas line and the timer. The root cause was a bad fuse.
"""

PLAN_C = """# How an order travels

A request sends to a cache, which depends on a service, which depends on a database.

## Maria and the helper

Maria ran the shop alone. Then she hired a helper, and it turned out the mornings got calmer.

## The weekly cycle

Each round we count stock, order more and shelve it again, every week.
"""

SIG_RE = re.compile(r'data-template="([^"]+)"|data-shape="([^"]+)"')


def signature(page):
    return [a or b for a, b in SIG_RE.findall(page)]


def render(plan, tmp, name):
    src = Path(tmp) / f"{name}.md"
    src.write_text(plan, encoding="utf-8")
    out = Path(tmp) / f"{name}.html"
    proc = subprocess.run(
        [sys.executable, str(SKILL / "md-to-html.py"), str(src), "--style", "v2", "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8",
    )
    return proc, out


class LayoutDiversity(unittest.TestCase):
    def test_three_plans_do_not_share_one_layout_signature(self):
        sigs = {}
        with tempfile.TemporaryDirectory() as tmp:
            for name, plan in (("a", PLAN_A), ("b", PLAN_B), ("c", PLAN_C)):
                proc, out = render(plan, tmp, name)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                sigs[name] = tuple(signature(out.read_text(encoding="utf-8")))
        for name, sig in sigs.items():
            self.assertTrue(sig, f"plan {name} has no data-template or data-shape marks")
        self.assertEqual(len(set(sigs.values())), 3, sigs)


if __name__ == "__main__":
    unittest.main()
