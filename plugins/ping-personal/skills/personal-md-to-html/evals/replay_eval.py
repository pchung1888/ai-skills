"""Replay eval: the type picker must keep putting a sensible type on the option sheet.

The fixture is neutral (a bakery, a library, a garage: no client words). Each idea has the set of
types a reader would accept. The picker's candidate list (tries 1 and 2 in the replay) must hold at
least one accepted type for at least MIN_HITS ideas. Exit 0 = pass, 1 = the hit count dropped.
Run: python replay_eval.py
"""
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL))
import typepicker  # noqa: E402

# (idea text, accepted types)
FIXTURE = [
    ("The order goes from the counter to the oven, then the packing desk, then the van, and a driver hands it over.",
     {"swimlane", "pipeline", "staircase"}),
    ("Baking in-house versus buying dough from a supplier, side by side, with cost on each side.",
     {"comparison-table", "before-after", "matrix"}),
    ("The shop stack has three layers: the till, the stock system and the bank link, and each layer depends on the one below.",
     {"layered-architecture", "system-map"}),
    ("Plan A versus plan B: close on Mondays or open late on Fridays.",
     {"before-after", "comparison-table"}),
    ("The loan desk checks the card, the shelf scan sends to the catalogue, and the catalogue talks to the late-fee tool.",
     {"system-map", "layered-architecture", "router-map"}),
    ("The garage failed the brake check. We ruled out the pads. The root cause was a leaking hose.",
     {"debugging-trail"}),
    ("Should we move to a bigger unit? We must decide by March: go or no go.",
     {"decision-tree", "comparison-table"}),
    ("Sales grew 4 percent in January, 6 percent in February and 9 percent in March.",
     {"chart", "timeline", "staircase"}),
    ("Learners must first learn knots, then splicing, then rigging, in that order.",
     {"learning-path", "staircase"}),
    ("Each week the team repeats the stock count, the reorder and the shelf check.",
     {"loop", "swimlane"}),
    ("The app screen shows the basket; the screenshot of the basket page marks the pay button.",
     {"annotated-screenshot", "before-after"}),
    ("Who may open the safe: the owner, the manager and the night clerk each have different permissions.",
     {"matrix", "swimlane", "comparison-table"}),
]

# Hits today (each idea counts when an accepted type is among the 2 or 3 picked candidates).
MIN_HITS = 12


def hits():
    n, used = 0, []
    for idea, accepted in FIXTURE:
        got = typepicker.pick(idea, used)
        used.append(got[0])
        n += bool(accepted & set(got))
    return n


if __name__ == "__main__":
    got = hits()
    print(f"replay eval: {got} of {len(FIXTURE)} neutral ideas have an accepted type on the sheet (minimum {MIN_HITS})")
    if got < MIN_HITS:
        print("FAIL: the picker lost hits against today's count")
        sys.exit(1)
    print("replay eval ok")
