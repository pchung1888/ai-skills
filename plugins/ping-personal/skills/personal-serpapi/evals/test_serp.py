"""Offline tests for scripts/serp.py. No network: serp.fetch is replaced by a fake that serves
fixtures and counts calls, so no SerpApi credit is ever spent. Prints SERP TEST PASS on success."""
import contextlib
import http.client
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import serp  # noqa: E402

KEY = "FAKEKEY-0123456789"


def fx(name):
    with open(os.path.join(HERE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fake:
    def __init__(self, status, body):
        self.status, self.body, self.urls = status, body, []

    def __call__(self, url):
        self.urls.append(url)
        return self.status, (None if self.body is None else json.loads(json.dumps(self.body)))


def run(fake, *argv):
    serp.fetch = fake
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = serp.main(list(argv))
    return code, buf.getvalue()


def read(path):
    with open(path, encoding="ascii") as fh:
        return fh.read()


def counted(out):
    return json.loads(read(os.path.join(out, "ledger.json")))["counted"]


def main():
    os.environ["SERPAPI_API_KEY"] = KEY

    # the real fetch: a truncated body or a dropped connection is "no reply" (status 0), never a traceback
    def truncated(url, timeout):
        raise http.client.IncompleteRead(b"{")
    assert serp.fetch("https://example.invalid", opener=truncated) == (0, None)
    t = tempfile.mkdtemp()

    # summaries
    s = serp.summarize("google", fx("google-inline.json"))
    assert "shaping what a model sees. [ref 0]" in s and "  - Tool outputs [ref 1]" in s, s
    assert "[ref 1] Tools | https://example.com/tools" in s and "1. What is context engineering" in s, s
    assert "not a verified fact" in s and "- Is context engineering the same" in s, s
    assert "Oct 2026 | context engineering=71" in serp.summarize("google_trends", fx("trends.json"))
    tr = serp.summarize("youtube_video_transcript", fx("transcript.json"))
    assert "[00:00] welcome" in tr and "[01:05] context is the program" in tr and "[1:02:05] thanks" in tr, tr
    assert serp.summarize("youtube_video_transcript", {"transcript": [{"start_ms": None, "snippet": "x"}]}).startswith("[??:??] x")
    assert serp.summarize("bing", {"organic_results": [], "search_metadata": {}}).startswith("keys: organic_results")
    sch = serp.summarize("google_scholar", {"organic_results": [{"title": "P", "inline_links": {}}]})
    assert "cited by ? |" in sch, sch  # a missing count is unknown, never 0
    assert serp.to_ascii("a" + chr(0x2014) + "b " + chr(0x201c) + "q" + chr(0x201d) + " " + chr(0x4e2d)) == 'a--b "q" ' + chr(92) + 'u4e2d'

    # deferred AI Overview: the full follow-up command, with the run's --cap and a quoted --out, is on the OK line
    out = os.path.join(t, "defer dir")
    code, txt = run(Fake(200, fx("google-deferred.json")), "search", "--out", out, "--cap", "7", "engine=google", "q=d")
    want = 'AI-OVERVIEW-DEFERRED run now: python -I "%s" search --out "%s" --cap 7 engine=google_ai_overview page_token=TOKEN-XYZ' % (
        os.path.abspath(serp.__file__), out)
    assert code == 0 and want in txt, txt
    code, txt = run(Fake(200, {"search_metadata": {"status": "Success"}, "ai_overview": "odd"}), "search", "--out", out, "engine=google", "q=s")
    assert code == 0 and txt.startswith("OK") and "DEFERRED" not in txt, txt  # a malformed ai_overview never crashes

    # cap: third call refused before any fetch; same params reused for free
    out = os.path.join(t, "cap")
    f = Fake(200, fx("trends.json"))
    assert run(f, "search", "--out", out, "--cap", "2", "engine=google_trends", "q=a")[0] == 0
    code, txt = run(f, "search", "--out", out, "--cap", "2", "engine=google_trends", "q=a")
    assert code == 0 and txt.startswith("REUSED") and len(f.urls) == 1, txt
    assert run(f, "search", "--out", out, "--cap", "2", "engine=google_trends", "q=b")[0] == 0
    code, txt = run(f, "search", "--out", out, "--cap", "2", "engine=google_trends", "q=c")
    assert code == 3 and txt.startswith("CAP-REACHED counted=2 cap=2") and len(f.urls) == 2, txt

    # lost or unreadable reply: stays counted (SerpApi may have billed it), exit 4
    for name, fake in (("lost", Fake(0, None)), ("html", Fake(200, None)), ("gateway", Fake(502, None)), ("list", Fake(200, ["x"]))):
        out = os.path.join(t, name)
        code, txt = run(fake, "search", "--out", out, "engine=google", "q=u")
        assert code == 4 and txt.startswith("UNCERTAIN") and counted(out) == 1, (name, txt)

    # SerpApi error answers are refunded; an empty-result Success is counted (SerpApi bills it)
    out = os.path.join(t, "err")
    code, txt = run(Fake(400, fx("error-failed.json")), "search", "--out", out, "engine=google", "q=x")
    assert code == 4 and "not counted" in txt and counted(out) == 0, txt
    code, txt = run(Fake(200, fx("error-no-results.json")), "search", "--out", out, "engine=google", "q=y")
    assert code == 0 and "counted=1/5" in txt and "NOTE Google hasn't returned" in txt, txt
    assert run(Fake(429, {"error": "Your account has run out of searches."}), "search", "--out", out, "engine=google", "q=z")[0] == 5
    assert counted(out) == 1
    code, txt = run(Fake(200, {"search_metadata": {"status": "Success"}, "organic_results": ["odd"]}), "search", "--out", out, "engine=google", "q=odd")
    assert code == 0 and any("SUMMARY-FAILED" in read(os.path.join(out, n)) for n in os.listdir(out) if n.endswith(".txt")), txt

    # key never leaks: not in stdout, saved json, or summary, even when the response echoes it
    out = os.path.join(t, "leak")
    body = fx("google-inline.json")
    body["organic_results"][0]["snippet"] = "echo " + KEY
    code, txt = run(Fake(200, body), "search", "--out", out, "engine=google", "q=leak")
    files = [read(os.path.join(out, n)) for n in os.listdir(out)]
    assert code == 0 and KEY not in txt and all(KEY not in x for x in files) and any("<redacted>" in x for x in files)
    code, txt = run(Fake(200, fx("account.json")), "account")
    assert code == 0 and "total_searches_left: 1250" in txt and KEY not in txt and "@" not in txt, txt

    # refused params, unsafe engine names, malformed params, missing key
    f = Fake(200, {})
    for p in ("no_cache=true", "async=true", "output=html", "api_key=x"):
        assert run(f, "search", "--out", t, "engine=google", "q=x", p)[0] == 2, p
    for argv in (["engine=../x", "q=x"], ["engine=google", "context"], ["q=x"]):
        assert run(f, "search", "--out", t, *argv)[0] == 2, argv
    assert f.urls == [] and not os.path.exists(os.path.join(os.path.dirname(t), "x-"))
    envf = os.path.join(t, "env")
    with open(envf, "w", encoding="ascii") as fh:
        fh.write("# comment\nOTHER=1\nSERPAPI_API_KEY=\n")
    del os.environ["SERPAPI_API_KEY"]
    assert serp.load_key(envf) == ""
    with open(envf, "w", encoding="ascii") as fh:
        fh.write('OTHER=1\nSERPAPI_API_KEY="plain"\n')  # the form KEY_HELP tells the user to write
    assert serp.load_key(envf) == "plain"
    with open(envf, "w", encoding="utf-8-sig") as fh:
        fh.write('export SERPAPI_API_KEY="abc"\n')
    assert serp.load_key(envf) == "abc"

    # any engine: the free index lookup matches every word; the generic summary lists result arrays
    with open(os.path.join(HERE, "fixtures", "llms-sample.txt"), encoding="utf-8") as fh:
        index = fh.read()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = serp.cmd_engines(["walmart", "reviews"], fetch_text=lambda u: index)
    assert code == 0 and buf.getvalue().strip().startswith("- [Walmart Reviews API]") and "Search API" not in buf.getvalue(), buf.getvalue()
    with contextlib.redirect_stdout(io.StringIO()):
        assert serp.cmd_engines(["zillow"], fetch_text=lambda u: index) == 4
    g = serp.summarize("walmart", {"search_metadata": {}, "organic_results": [{"title": "Drill", "price": 49, "rating": 4.5, "link": "https://x"}]})
    assert "## organic_results (1)" in g and "title=Drill | price=49 | rating=4.5 | link=https://x" in g, g
    print("SERP TEST PASS")


if __name__ == "__main__":
    main()
