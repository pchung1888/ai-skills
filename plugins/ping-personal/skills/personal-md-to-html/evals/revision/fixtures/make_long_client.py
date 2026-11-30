"""Rebuild the long client page fixture: python make_long_client.py

Writes long-client.orig.html (over 700 KB) next to this file, then runs
revision.py inject to write long-client.html (over 1 MB). The page has a sticky,
transparent nav.toc that covers the text until scrollY > 200, plus a fixed side menu.
"""
import os
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
orig = os.path.join(here, "long-client.orig.html")
client = os.path.join(here, "long-client.html")
cli = os.path.normpath(os.path.join(here, "..", "..", "..", "revision", "revision.py"))

css = (
    "body{font-family:serif;margin:0;color:#222;background:#fff}"
    ".content{margin:0 auto;padding:16px 24px;max-width:900px}"
    "nav.toc{position:sticky;top:0;float:left;width:100%;height:100vh;opacity:0;"
    "transition:opacity .2s;z-index:50;background:transparent}nav.toc.shown{opacity:1}"
    "div.sidemenu{position:fixed;top:0;left:0;width:240px;height:100vh;z-index:40;background:#eee}"
    ".content{margin-left:260px}"
)
body = [
    '<nav class="toc" id="toc"><a href="#s0">S0</a></nav>',
    '<div class="sidemenu"><a href="#s0">Menu</a></div>',
    '<div class="content"><h1>Long page</h1>',
]
for i in range(2500):
    body.append(
        '<section id="s%d"><h2>Section %d</h2>'
        "<p>Paragraph %d one: plain words about apples, pears and plums for the reader to scan.</p>"
        "<p>Paragraph %d two: more plain words about rivers, lakes and hills in simple sentences.</p>"
        "<ul><li>item a %d</li><li>item b %d</li></ul></section>" % (i, i, i, i, i, i)
    )
body.append("</div>")
js = 'addEventListener("scroll",function(){document.getElementById("toc").classList.toggle("shown",scrollY>200);});'
html = (
    '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Long</title>'
    "<style>%s</style></head><body>%s<script>%s</script></body></html>" % (css, "".join(body), js)
)
with open(orig, "w", encoding="utf-8", newline="\n") as f:
    f.write(html)
subprocess.run([sys.executable, cli, "inject", orig, "--out", client], check=True)
print(os.path.getsize(orig), os.path.getsize(client))
