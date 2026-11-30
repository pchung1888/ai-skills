"""Type picker: one idea in, 2 or 3 ranked diagram type names out.

Written from the `## Type picker` section of the diagram catalog (steps 1 to 4). Step 1 names the
content kind with word signals, step 2 takes the ranked row, step 3 re-ranks by the data the idea
has, step 4 keeps a whole page varied through the optional `used` list.
Not built: step 5 (`none` for a one-fact idea) and step 6 (inventing a new diagram).
"""
import re

# Step 1: the first matching question sets the kind. Order is the catalog's order.
KIND_SIGNALS = [
    ("debugging trail", r"root cause|ruled out|symptom|\bfailed\b.*\b(check|rule)"),
    ("decision", r"should we|go or no go|\bwhich (one )?should|\bdecide\b|\bchoose\b"),
    ("big number", r"headline (figure|number)|\bone number\b|\bsingle number\b|\bthe (biggest|only) number\b"),
    ("numbers over time", r"per (month|week|day|year)|percent|%|\b(grew|rose|rise|fell|dropped)\b"),
    ("learning path", r"first learn|prerequisite|must (first )?learn|in that order"),
    ("comparison", r"\bversus\b|\bvs\.?\b|instead of|side by side|compared (to|with)"),
    ("story", r"\bthen (she|he|they)\b|it turned out|\bhired\b"),
    ("real screen", r"screenshot|\bthe screen\b"),
    ("access", r"who may|permissions?\b|\broles?\b"),
    ("quadrant", r"\bquick wins?\b|two axes|effort (and|against|versus) (value|impact)|(value|impact) (and|against|versus) effort|\bprioriti[sz]"),
    ("venn", r"overlap|in common|intersect|both (sets|groups|sides)"),
    ("nested", r"trust boundary|\binside (the|a|an|another)\b|\bcontains?\b|\bcontained\b|\bnested\b|\bperimeter\b"),
    ("shared base", r"\bshar(e|es|ed|ing)\b.{0,30}\b(one|the same|a single)\b|\bone (shared|common)\b|\bsame (database|base|cookie|table)\b"),
    ("converge", r"at the same time|all at once|\bpressures?\b|from every side|\bseveral (causes|forces|reasons)\b"),
    ("two routes", r"shortcut|short cut|the long way|long way round|\bdetour\b"),
    ("fork", r"\botherwise\b|\brouter\b|\bswitch(es)?\b|\bif\b.{0,60}\b(else|or)\b|\bdepending on\b"),
    ("cycle", r"each round|\bagain\b|every (week|day|month)|\brepeat|\bretr(y|ies)\b|\bloops?\b|over and over"),
    ("process", r"back and forth|approved|hand ?off|\bpass(es)?\b|\bsteps?\b|workflow|\bthen\b"),
    ("system", r"sends? to|depends? on|connects? to|talks? to"),
]

# Step 2: ranked candidates per kind.
RANKED = {
    "process": ["pipeline", "swimlane", "staircase"],  # swimlane and staircase lead only on actor or step wording (step 3)
    "comparison": ["before-after", "comparison-table", "matrix"],  # the table leads only on option wording (step 3)
    "big number": ["big-number", "chart", "before-after"],
    "quadrant": ["quadrant", "matrix", "comparison-table"],
    "venn": ["venn", "comparison-table", "matrix"],
    "nested": ["nested", "layered-architecture", "system-map"],
    "shared base": ["shared-base", "layered-architecture", "system-map"],
    "converge": ["converge", "system-map", "before-after"],
    "two routes": ["two-routes", "pipeline", "timeline"],
    "fork": ["fork", "decision-tree", "router-map"],
    "story": ["story-spine", "journey", "timeline"],
    "system": ["system-map", "layered-architecture", "router-map"],
    "decision": ["decision-tree", "comparison-table", "matrix"],
    "numbers over time": ["chart", "timeline", "staircase"],
    "debugging trail": ["debugging-trail", "timeline", "decision-tree"],
    "learning path": ["learning-path", "staircase", "journey"],
    "cycle": ["cycle", "loop", "system-map"],
    "access": ["matrix", "swimlane", "comparison-table"],
    "real screen": ["annotated-screenshot", "before-after", "journey"],
}
DEFAULT_KIND = "process"  # step 1 question 12 sends the rest to the process row, the broadest one.

MONTHS = r"jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|jun(e)?|jul(y)?|aug(ust)?|sep(tember)?|oct(ober)?|nov(ember)?|dec(ember)?"


def kind_of(idea):
    text = idea.lower()
    for kind, pattern in KIND_SIGNALS:
        if re.search(pattern, text):
            return kind
    return DEFAULT_KIND


def _front(ranked, name):
    return [name] + [t for t in ranked if t != name]


def _add(ranked, name):
    return ranked if name in ranked else ranked + [name]


def pick(idea, used=None):
    """Return 2 or 3 different type names, best first. `used` lists types already on the page."""
    text = idea.lower()
    kind = kind_of(idea)
    ranked = list(RANKED[kind])

    # Step 3: re-rank by the data the idea has.
    actors = set(re.findall(r"\b(writer|editor|reviewer|manager|clerk|customer|owner|approver|baker|developer|tester|admin|team|department|client|counter|bank)s?\b", text))
    if kind == "process" and len(actors) >= 2:
        ranked = _front(ranked, "swimlane")
    if kind == "process" and re.search(r"\bstep by step\b|\beach step (adds|builds)\b|\bone step at a time\b|\bgradually\b|\bstages? of\b", text):
        ranked = _front(ranked, "staircase")
    if kind == "comparison" and re.search(r"\b(plan|option|version|vendor|tool) [a-z0-9]\b|\boptions\b|\bpros and cons\b|\bprice and\b", text):
        ranked = _front(ranked, "comparison-table")
    if kind == "comparison" and re.search(r"\b(plan|option|version) [a-z]\b.*\b(versus|vs\.?)\b", text):
        ranked = _front(ranked, "before-after")
    if kind == "system" and re.search(r"\b(stack|level|layer)s?\b", text):
        ranked = _front(ranked, "layered-architecture")
    if kind == "system" and re.search(r"\b(if|rule|according to)\b", text):
        ranked = _front(ranked, "router-map")
    if kind == "story" and re.search(r"\b(app|product|screen|customer|user)\b", text):
        ranked = _front(ranked, "journey")
    if re.search(r"\b(" + MONTHS + r")\b|\b(19|20)\d\d\b", text):
        ranked = _add(ranked, "timeline")
    if len(re.findall(r"\d+(?:\.\d+)?", text)) >= 3:
        ranked = _add(ranked, "chart")

    # Step 4: keep the page varied.
    used = list(used or [])
    ranked.sort(key=lambda t: used.count(t) >= 2)  # stable: a type used twice drops to the back
    if used:
        ranked = [t for t in ranked if t != used[-1]] + ([used[-1]] if used[-1] in ranked else [])
    if "pipeline" in used:
        ranked = [t for t in ranked if t != "pipeline"] + ["pipeline"]
        if len(ranked) > 2:
            ranked = ranked[:-1] if ranked[-1] == "pipeline" else ranked
    return ranked[:3]


if __name__ == "__main__":
    assert pick("The nightly job failed. We ruled out disk. The root cause was a file lock.")[0] == "debugging-trail"
    assert 2 <= len(pick("Anything at all.")) <= 3
    print("typepicker ok")
