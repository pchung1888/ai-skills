"""Write a variant of a walk spec for the eval tests.

Usage: python talk_spec.py <in.walk.json> <out.walk.json> <change> [<change> ...]
Changes:
  noq           set "questions": false
  team          set "voice": "team"
  noflow        set "flow_chart": false
  noqlinks      turn every [text](#q3) link to a question into plain text
  one-takeaway  keep only the first step's takeaway
Example: python talk_spec.py phase0.walk.json spec.json noq noqlinks team noflow
"""
import json
import re
import sys

src, dst, changes = sys.argv[1], sys.argv[2], sys.argv[3:]
raw = open(src, encoding="utf-8").read()
if "noqlinks" in changes:
    raw = re.sub(r'\[([^\]\["]+)\]\(#q\d+\)', r"\1", raw)  # no [ or " inside, so a JSON array bracket never starts a match
spec = json.loads(raw)
if "noq" in changes:
    spec["questions"] = False
if "team" in changes:
    spec["voice"] = "team"
if "noflow" in changes:
    spec["flow_chart"] = False
if "one-takeaway" in changes:
    for step in spec["steps"][1:]:
        step.pop("takeaway", None)
unknown = set(changes) - {"noq", "team", "noflow", "noqlinks", "one-takeaway"}
if unknown:
    sys.exit("talk_spec: unknown change %s" % ", ".join(sorted(unknown)))
open(dst, "w", encoding="ascii", newline="\n").write(json.dumps(spec, indent=1, ensure_ascii=True) + "\n")
