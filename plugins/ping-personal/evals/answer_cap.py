"""Check that the part of an answer the user reads fits on one screen.

The main answer is everything from the top through the end of the `## TL;DR` section
(the TL;DR ends at the next `## ` heading or at the end of the file). Text after it,
such as `## Appendix`, is not counted. Fenced code blocks (a prompt to paste) are not counted.

Usage:   python -I answer_cap.py <answer.md> [--cap 350]
         python -I answer_cap.py --selftest <short-answer.md>   (used by the skill evals)
Example: python -I answer_cap.py docs/research/2026-01-15-graphrag-research.md
Prints   ANSWER CAP PASS <words>/<cap> or ANSWER CAP FAIL <reason>; exit 0 on pass, 1 on fail.
"""
import re
import sys

CAP = 350  # hard limit; the skills aim for about 300 words


def main_answer(text):
    """Return the text through the end of the TL;DR section, or None when there is no TL;DR."""
    lines = text.splitlines()
    start = next((i for i, ln in enumerate(lines) if re.match(r"^##\s+TL;DR\s*$", ln)), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "\n".join(lines[:end])


def count_words(text):
    """Count words outside fenced code blocks; table pipes and rule lines are not words."""
    text = re.sub(r"(?ms)^```.*?^```[ \t]*$", " ", text)
    return sum(1 for tok in text.split() if re.search(r"\w", tok))


def check(text, cap=CAP):
    """Return (ok, message)."""
    main = main_answer(text)
    if main is None:
        return False, "no '## TL;DR' heading"
    if not re.search(r"(?mi)^(##\s+|\*\*)Bottom line", main):
        return False, "no 'Bottom line' before the TL;DR"
    n = count_words(main)
    if n > cap:
        return False, "%d words before the end of the TL;DR; the cap is %d (move detail after the TL;DR)" % (n, cap)
    return True, "%d/%d" % (n, cap)


def selftest(text):
    """A good fixture passes; the same detail moved before the TL;DR fails; moved after it passes."""
    filler = " ".join(["detail"] * (CAP + 50))
    tldr = text.index("## TL;DR")
    long_before = text[:tldr] + filler + "\n\n" + text[tldr:]
    long_after = text.rstrip() + "\n\n## Appendix\n\n" + filler + "\n"
    no_bottom = re.sub(r"(?mi)^(##\s+|\*\*)Bottom line", r"\1Summary", text)
    cases = [("fixture", text, True), ("detail before TL;DR", long_before, False),
             ("detail in appendix", long_after, True), ("no Bottom line", no_bottom, False)]
    bad = [name for name, t, want in cases if check(t)[0] != want]
    return not bad, "wrong verdict on: " + ", ".join(bad) if bad else "4 cases"


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--selftest"] and len(args) == 2:
        with open(args[1], encoding="utf-8") as fh:
            ok, msg = selftest(fh.read())
        print(("ANSWER CAP SELFTEST PASS " if ok else "ANSWER CAP SELFTEST FAIL ") + msg)
        sys.exit(0 if ok else 1)
    cap = CAP
    if "--cap" in args:
        i = args.index("--cap")
        cap = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__)
        sys.exit(2)
    with open(args[0], encoding="utf-8") as fh:
        ok, msg = check(fh.read(), cap)
    print(("ANSWER CAP PASS " if ok else "ANSWER CAP FAIL ") + msg)
    sys.exit(0 if ok else 1)
