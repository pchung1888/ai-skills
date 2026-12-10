"""SerpApi client for the personal-serpapi skill. Standard library only, ASCII only.

Commands:
  account                                   free; prints plan and searches left, never the key or email
  search --out DIR [--cap N] engine=E k=v   one search; saves E-<hash>.json + .txt summary in DIR
  engines [WORD ...]                        free, no key; lists SerpApi's APIs and doc pages from its
                                            live index (llms.txt), filtered by every WORD

DIR/ledger.json counts the searches of one run folder. The count goes up BEFORE the request is
sent, and goes back down only when SerpApi answers with an error (SerpApi does not bill errors).
A lost or unreadable reply stays counted, so the count can run high but never low. A search is
refused (exit 3) once the count reaches --cap. The cap guards one folder, not the whole account.
Same params in the same DIR are reused, not re-bought.
Exit codes: 0 ok, 2 usage or missing key, 3 cap reached, 4 API error or uncertain, 5 rate limited (HTTP 429).
"""
import argparse
import hashlib
import http.client
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://serpapi.com"
ENV_FILE = os.path.join(os.path.expanduser("~"), ".claude", ".env")
KEY_HELP = "fill SERPAPI_API_KEY in ~/.claude/.env (copy it from https://serpapi.com/manage-api-key)"
# no_cache always spends; async needs polling; output=html/md is not JSON; the key comes from .env only
FORBIDDEN = {"no_cache", "async", "output", "api_key"}
ENGINE_RE = re.compile(r"^[A-Za-z0-9_-]+$")  # the engine name becomes a file name
ACCOUNT_FIELDS = ("plan_name", "searches_per_month", "plan_searches_left", "extra_credits",
                  "total_searches_left", "this_month_usage", "this_hour_searches",
                  "account_rate_limit_per_hour", "plan_renewal_date")
GENERIC_FIELDS = ("position", "title", "name", "price", "rating", "reviews", "address", "date", "source", "link", "snippet")
ASCII_MAP = {0x2014: "--", 0x2013: "-", 0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"',
             0x2026: "...", 0x00a0: " ", 0x2022: "*"}


def load_key(env_file=ENV_FILE):
    key = os.environ.get("SERPAPI_API_KEY", "").strip()
    if key or not os.path.isfile(env_file):
        return key
    with open(env_file, encoding="utf-8-sig", errors="replace") as fh:  # -sig: Notepad may add a BOM
        for line in fh:
            name, sep, value = line.strip().partition("=")
            name = name.strip()
            if name.startswith("export "):
                name = name[len("export "):].strip()
            if sep and name == "SERPAPI_API_KEY":
                return value.strip().strip('"').strip("'")
    return ""


def fetch(url, opener=urllib.request.urlopen):
    """GET url, return (http_status, parsed_json_or_None). Status 0 = no reply (network error or
    timeout). Tests replace this function."""
    try:
        try:
            with opener(url, timeout=90) as resp:
                body, status = resp.read(), resp.status
        except urllib.error.HTTPError as err:
            body, status = err.read(), err.code
    except (urllib.error.URLError, OSError, http.client.HTTPException):  # HTTPException: truncated body
        return 0, None
    try:
        return status, json.loads(body.decode("utf-8"))
    except ValueError:
        return status, None


def scrub(text, key):
    return text.replace(key, "<redacted>") if key else text


def to_ascii(text):
    """Common punctuation to ASCII; anything else becomes a \\uXXXX escape, so nothing is lost."""
    return text.translate(ASCII_MAP).encode("ascii", "backslashreplace").decode("ascii")


def mmss(ms):
    try:
        s = int(ms) // 1000
    except (TypeError, ValueError):
        return "??:??"
    return "%02d:%02d" % (s // 60, s % 60) if s < 3600 else "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)


def blocks(items, depth=0):
    """Flatten AI Overview / AI Mode text_blocks into indented lines with [ref n] marks."""
    out = []
    for b in items or []:
        if not isinstance(b, dict):
            continue
        refs_ = b.get("reference_indexes") or []
        mark = (" [ref %s]" % ",".join(str(r) for r in refs_)) if refs_ else ""
        if b.get("snippet"):
            out.append("  " * depth + ("- " if depth else "") + b["snippet"] + mark)
        elif b.get("type") in ("table", "comparison", "top_stories"):
            out.append("  " * depth + "[%s block: see the .json]" % b["type"])
        out += blocks(b.get("list"), depth + 1)
        out += blocks(b.get("text_blocks"), depth + 1)
    return out


def refs(items):
    return ["[ref %s] %s | %s" % (r.get("index"), r.get("title", ""), r.get("link", "")) for r in items or []]


def deferred_token(d):
    ai = d.get("ai_overview")
    if not isinstance(ai, dict):
        return None
    return ai.get("page_token") if ai.get("page_token") and not ai.get("text_blocks") else None


def ai_block(ai):
    if not ai:
        return []
    if ai.get("error"):
        return ["AI-OVERVIEW-ERROR " + ai["error"]]
    if ai.get("page_token") and not ai.get("text_blocks"):
        return ["AI-OVERVIEW-DEFERRED (the follow-up command is on the OK line)"]
    return ["## AI Overview (Google's generated answer, not a verified fact)"] + blocks(ai.get("text_blocks")) + refs(ai.get("references"))


def summarize(engine, d):
    L = []
    if engine == "google":
        L += ai_block(d.get("ai_overview"))
        L += ["## Organic results"] + ["%s. %s | %s\n   %s" % (r.get("position"), r.get("title"), r.get("link"), r.get("snippet", ""))
                                       for r in d.get("organic_results") or []]
        L += ["## People also ask"] + ["- " + q.get("question", "") for q in d.get("related_questions") or []]
    elif engine == "google_ai_overview":
        L += ai_block(d.get("ai_overview") or d)
    elif engine in ("google_ai_mode", "google_gemini"):
        L += [d["reconstructed_markdown"]] if d.get("reconstructed_markdown") else blocks(d.get("text_blocks"))
        L += refs(d.get("references"))
        if d.get("subsequent_request_token"):
            L.append("follow-up: subsequent_request_token=" + d["subsequent_request_token"])
    elif engine == "google_trends":
        for row in (d.get("interest_over_time") or {}).get("timeline_data") or []:
            L.append(row.get("date", "") + " | " + ", ".join("%s=%s" % (v.get("query"), v.get("extracted_value")) for v in row.get("values") or []))
        for k in ("related_queries", "related_topics", "interest_by_region", "compared_breakdown_by_region"):
            if k in d:
                L.append("## %s\n%s" % (k, json.dumps(d[k], ensure_ascii=True)[:3000]))
    elif engine == "google_news":
        for r in d.get("news_results") or []:
            if r.get("title"):
                L.append("%s | %s | %s | %s" % (r["title"], (r.get("source") or {}).get("name", ""), r.get("iso_date", r.get("date", "")), r.get("link")))
            else:  # story cluster: its shape is not documented, so keep it whole
                L.append("cluster: " + json.dumps(r, ensure_ascii=True)[:1500])
    elif engine == "google_scholar":
        for r in d.get("organic_results") or []:
            il = r.get("inline_links") or {}
            cited = (il.get("cited_by") or {})
            L.append("%s | cited by %s | %s | %s | cites_id=%s cluster_id=%s" % (
                r.get("title"), cited.get("total", "?"), (r.get("publication_info") or {}).get("summary", ""), r.get("link"),
                cited.get("cites_id", "-"), (il.get("versions") or {}).get("cluster_id", "-")))
    elif engine in ("google_videos", "youtube"):
        L += ["%s | %s | %s views | %s | %s | %s" % (r.get("title"), (r.get("channel") or {}).get("name", r.get("displayed_link", "")),
                                                      r.get("views", "?"), r.get("length", r.get("duration", "")), r.get("published_date", ""), r.get("link"))
              for r in d.get("video_results") or []]
    elif engine == "youtube_video":
        L += ["%s | %s | %s views | %s" % (d.get("title"), (d.get("channel") or {}).get("name", ""), d.get("views"), d.get("published_date"))]
        L += ["chapter: " + json.dumps(c, ensure_ascii=True) for c in d.get("chapters") or []]  # sub-field names not documented
        L += [(d.get("description") or "")[:1500]]
    elif engine == "youtube_video_transcript":
        L += ["[%s] %s" % (mmss(t.get("start_ms")), t.get("snippet", "")) for t in d.get("transcript") or []]
    if not L:  # any other engine: list each result array with its common fields; the .json has the rest
        L = ["keys: " + ", ".join(k for k in d if k not in ("search_metadata", "search_parameters"))]
        for k, v in d.items():
            items = [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []
            if items:
                L.append("## %s (%d)" % (k, len(items)))
                L += [" | ".join("%s=%s" % (f, x[f]) for f in GENERIC_FIELDS if x.get(f) not in (None, ""))
                      for x in items[:20]]
    return "\n".join(str(x) for x in L) + "\n"


def cmd_engines(words, fetch_text=None):
    """Print the API lines of SerpApi's public index that contain every word. Free: no key, no search."""
    try:
        text = (fetch_text or (lambda u: urllib.request.urlopen(u, timeout=30).read().decode("utf-8")))(BASE + "/llms.txt")
    except (urllib.error.URLError, OSError, ValueError):
        print("ERROR engines: could not read %s/llms.txt" % BASE)
        return 4
    hits = [ln.strip() for ln in text.splitlines()
            if ln.lstrip().startswith("- [") and all(w.lower() in ln.lower() for w in words)]
    print(to_ascii("\n".join(hits)) if hits else "NO-MATCH %s: try a broader word" % " ".join(words))
    return 0 if hits else 4


def ledger(out):
    path = os.path.join(out, "ledger.json")
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            return path, json.load(fh)
    return path, {"counted": 0, "calls": []}


def write_ledger(path, led):
    with open(path, "w", encoding="ascii") as fh:
        json.dump(led, fh, indent=1)


def cmd_account(key):
    status, d = fetch(BASE + "/account.json?" + urllib.parse.urlencode({"api_key": key}))
    if status != 200 or not d or d.get("error"):
        print(scrub("ERROR account http=%s %s" % (status, (d or {}).get("error", "")), key))
        return 5 if status == 429 else 4
    for f in ACCOUNT_FIELDS:
        print("%s: %s" % (f, d.get(f, "")))
    return 0


def save(out, stem, d, engine, key):
    raw = scrub(json.dumps(d, ensure_ascii=True, indent=1), key)
    with open(os.path.join(out, stem + ".json"), "w", encoding="ascii") as fh:
        fh.write(raw)
    try:
        text = to_ascii(summarize(engine, json.loads(raw)))
    except (AttributeError, TypeError, ValueError, KeyError) as err:  # odd third-party shape
        text = "SUMMARY-FAILED (%s): read %s.json\n" % (type(err).__name__, stem)
    with open(os.path.join(out, stem + ".txt"), "w", encoding="ascii") as fh:
        fh.write(text)
    return len(text.split())


def cmd_search(key, out, cap, pairs):
    if any("=" not in p for p in pairs):
        print("USAGE every param must be name=value; quote values with spaces: \"q=two words\"")
        return 2
    params = dict(p.split("=", 1) for p in pairs)
    bad = FORBIDDEN & set(params)
    if bad or not ENGINE_RE.match(params.get("engine", "")):
        print("USAGE need engine=<letters, digits, _ or ->; refused params: %s" % ", ".join(sorted(bad)))
        return 2
    os.makedirs(out, exist_ok=True)
    engine = params["engine"]
    stem = "%s-%s" % (engine, hashlib.sha1(json.dumps(params, sort_keys=True).encode()).hexdigest()[:8])
    if os.path.isfile(os.path.join(out, stem + ".txt")):
        print("REUSED %s (no search spent) -> %s.txt" % (engine, os.path.join(out, stem)))
        return 0
    lpath, led = ledger(out)
    if led["counted"] >= cap:
        print("CAP-REACHED counted=%d cap=%d: show the user the plan and ask before raising --cap" % (led["counted"], cap))
        return 3
    # Reserve first: if the reply is lost after SerpApi billed it, the count already holds it.
    led["counted"] += 1
    call = {"engine": engine, "file": stem, "state": "sent"}
    led["calls"].append(call)
    write_ledger(lpath, led)
    status, d = fetch(BASE + "/search.json?" + urllib.parse.urlencode(dict(params, api_key=key)))
    if status == 0 or not isinstance(d, dict):  # no reply, or one SerpApi did not write: may be billed
        call["state"] = "uncertain"
        write_ledger(lpath, led)
        print("UNCERTAIN %s http=%s: no readable reply; counted as spent. Run account to check" % (engine, status))
        return 4
    failed = status != 200 or (d.get("error") and (d.get("search_metadata") or {}).get("status") != "Success")
    if failed:  # SerpApi answered with an error: errored and rate-limited searches are not billed
        led["counted"] -= 1
        call["state"] = "refunded http=%s" % status
        write_ledger(lpath, led)
        msg = (d or {}).get("error", "")
        if status == 429:
            print(scrub("RATE-LIMITED %s: hourly limit or no searches left; stop and run account" % msg, key))
            return 5
        print(scrub("ERROR %s http=%s %s (not counted)" % (engine, status, msg), key))
        return 4
    call["state"] = "ok"
    call["id"] = (d.get("search_metadata") or {}).get("id")
    write_ledger(lpath, led)
    words = save(out, stem, d, engine, key)
    note = (" NOTE " + scrub(to_ascii(d["error"]), key)) if d.get("error") else ""
    tok = deferred_token(d) if engine == "google" else None
    if tok:  # the token expires about a minute after the search, so the next command must be this one
        note += ' AI-OVERVIEW-DEFERRED run now: python -I "%s" search --out "%s" --cap %d engine=google_ai_overview page_token=%s' % (
            os.path.abspath(__file__), out, cap, tok)
    print("OK %s counted=%d/%d words=%d -> %s.txt%s" % (engine, led["counted"], cap, words, os.path.join(out, stem), note))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("account")
    s = sub.add_parser("search")
    s.add_argument("--out", required=True)
    s.add_argument("--cap", type=int, default=5)
    s.add_argument("params", nargs="+")
    e = sub.add_parser("engines")
    e.add_argument("words", nargs="*")
    args = ap.parse_args(argv)
    if args.cmd == "engines":
        return cmd_engines(args.words)
    key = load_key()
    if not key:
        print("NO-KEY: " + KEY_HELP)
        return 2
    if args.cmd == "account":
        return cmd_account(key)
    return cmd_search(key, args.out, args.cap, args.params)


if __name__ == "__main__":
    sys.exit(main())
