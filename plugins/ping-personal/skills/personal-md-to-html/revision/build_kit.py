#!/usr/bin/env python3
"""Build revision-kit.html from kit.src.html plus the revision runtime (standard library only).

Usage:
  python build_kit.py            write revision-kit.html next to this file
  python build_kit.py --check    print KIT OK (exit 0) or KIT STALE (exit 1)
"""
import hashlib
import re
import sys
from pathlib import Path

import revision

HERE = Path(__file__).resolve().parent
SRC = HERE / "kit.src.html"
OUT = HERE / "revision-kit.html"
HEADER = "<!-- generated file: edit kit.src.html, run build_kit.py -->\n"


def build():
    src = SRC.read_text(encoding="utf-8")
    # A stray closing script tag in the kit source would end its script early.
    stripped = re.sub(r"</script\s*>", "", src, flags=re.I)
    if re.search(r"</script", stripped, re.I):
        sys.exit("build_kit: kit.src.html has </script outside its own closing tags")
    css_block, snap_block, js_block, notes = revision.runtime_blocks(compact=True)  # coworkers get the packed runtime
    if notes:
        sys.exit("build_kit: " + "; ".join(notes))
    for marker in ("<!--KIT:CSS-->", "<!--KIT:JS-->", "<!--KIT:BUILD-->"):
        if src.count(marker) != 1:
            sys.exit("build_kit: kit.src.html needs exactly one %s" % marker)
    js_text = (HERE / "revision.js").read_text(encoding="utf-8")
    build_id = hashlib.sha256(js_text.encode("utf-8")).hexdigest()[:8]
    out = src.replace("<!--KIT:CSS-->", css_block).replace("<!--KIT:JS-->", snap_block + js_block)
    out = out.replace("<!--KIT:BUILD-->", build_id)
    return HEADER + out


def main():
    text = build()
    if "--check" in sys.argv[1:]:
        have = OUT.read_bytes().decode("utf-8").replace("\r\n", "\n") if OUT.exists() else None
        if have == text.replace("\r\n", "\n"):
            print("KIT OK")
            return 0
        print("KIT STALE")
        return 1
    OUT.write_bytes(text.encode("utf-8"))
    print("wrote %s (%d bytes)" % (OUT.name, len(text)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
