"""Red/green test: every post-it must get role="dialog".

A statement placed after a // comment on the same line never runs.
Run: python test_note_role.py   (or pytest).
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKILL = ROOT / "personal-md-to-html" / "revision"
FILES = [
    SKILL / "revision.js",
    SKILL / "revision-kit.html",
    ROOT / "personal-htsw" / "walk" / "revision" / "revision.js",
]
NEEDLE = 'setAttribute("role", "dialog")'


def _lines(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":  # the kit carries revision.js packed; read the unpacked code
        sys.path.insert(0, str(SKILL))
        import revision
        text = revision.unpack(text)["js"]
    return text.splitlines()


def role_runs(path):
    for line in _lines(path):
        if NEEDLE in line and "//" not in line.split(NEEDLE)[0]:
            return True
    return False


def swallowed_set_attribute(path):
    bad = []
    for n, line in enumerate(_lines(path), 1):
        i = line.find("//")
        if i >= 0 and "setAttribute(" in line[i:] and "://" not in line[i - 1:i + 2]:
            bad.append(n)
    return bad


def test_role_dialog_runs():
    for f in FILES:
        assert role_runs(f), f"NOTE ROLE FAIL: {f}"


def test_no_swallowed_set_attribute():
    bad = swallowed_set_attribute(FILES[0])
    assert not bad, f"NOTE ROLE FAIL: {FILES[0]} lines {bad}"


if __name__ == "__main__":
    try:
        test_role_dialog_runs()
        test_no_swallowed_set_attribute()
    except AssertionError as e:
        print(e)
        sys.exit(1)
    print("NOTE ROLE PASS")
