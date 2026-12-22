#!/usr/bin/env python3
# harvestwright: ishandutta2007-awesome-website-to-api https://github.com/ishandutta2007/Awesome-Website-To-API tier A 2026-12-22
"""pagedata.py: the data a public page carries in its HTML but an HTML-to-text fetcher throws away.

Reads the page's JSON scripts (schema.org JSON-LD, app state) and Next.js stream with one plain GET: no key, no
browser, nothing sent to a third party. Standard library only, Python 3.10 or newer.

    python pagedata.py URL                              # which data blocks the page has, with their top keys
    python pagedata.py URL --find "gtin sand variant"   # the entries that match those words best

Exit codes: 0 data printed, 1 page not read or nothing found, 2 bad arguments, 3 rate limited (stop, do not retry).
It sees only the first HTML response: data the page loads later from its own API is not here. Values are withheld
when their name looks like a credential's; a secret under an ordinary name is not recognised.
"""
import argparse
import codecs
import html
import http.client
import json
import math
import re
import sys
import urllib.error
import urllib.request
import zlib
from collections import Counter
from itertools import accumulate
from pathlib import Path

USER_AGENT = "fetchwright-pagedata/1 (+https://github.com/m4bwav/fetchwright)"
MAX_BYTES, MAX_DEPTH, MAX_VALUE, MAX_BROKEN = 8_000_000, 40, 1500, 50
DECODER = json.JSONDecoder(strict=False)  # real pages carry raw newlines inside JSON strings
SCRIPT, SCRIPT_END = re.compile(r"<script\b([^<>]{0,2000})>", re.I), re.compile(r"</script", re.I)
TITLE = re.compile(r"<title\b[^<>]{0,500}>([^<]{0,500})", re.I)
WRAPPER = re.compile(r"[\s\ufeff]*(?:<!--|(?://|/\*)?\s*<!\[CDATA\[(?:\s*\*/)?)?\s*")
FLIGHT = re.compile(r"__next_f\.push\(\s*(?=\[)")
FLIGHT_ROW = re.compile(r"(?:^|\n)[0-9a-f]{1,6}:(?=[\[{])")
CHARSETS = re.compile(r"utf-?16|iso-8859-(?:[1-9]|1[013456])|windows-125[0-8]|shift_jis|euc-(?:jp|kr)|gbk|gb2312|gb18030|big5|koi8-r", re.I)
STOP = frozenset("a an and are as at by does for from how in is it its of on or per s the this to was what which with".split())
_SECRET = (r"(?:token|nonce|[cx]srf|secret|(?:api|access|private)[-_ ]?key|session[-_ ]?id|passw|passphrase|pwd|bearer|jwt"
           r"|authorization|cookie|credential|signature)")
SECRET = re.compile(_SECRET, re.I)
SECRET_TEXT = re.compile(rf"({_SECRET}[\w-]{{0,40}}(?:=|\\*[\"']\s*:\s*\\*[\"']?)|\bbearer\s+)[^\s\"'&,;<>}}\\]+", re.I)


def plain(text):
    """Text on one line without control, direction-changing or half characters, so a page cannot steer the terminal."""
    if not text.isprintable():
        text = "".join(c if c.isprintable() or c in "\u200c\u200d" else " " if c.isspace() else "" for c in text)
    return " ".join(text.split())


def _decode(text, at=0):
    """(value, end) for the JSON value that starts at that place in the text, whatever follows it; (None, at) if none."""
    try:
        return DECODER.raw_decode(text, at)
    except (ValueError, RecursionError):
        return None, at


def _load(text):
    return _decode(text, WRAPPER.match(text).end())[0]


def _values(marker, text):
    """Every JSON value that follows the marker, until too many are broken: each broken one costs time in proportion to the page."""
    end = broken = 0
    for m in marker.finditer(text):
        if m.start() >= end:
            value, end = _decode(text, m.end())
            if value is not None:
                yield value
            elif (broken := broken + 1) == MAX_BROKEN:
                return


def clean(value, name="", depth=0):
    """The value with JSON inside strings decoded, unsafe characters gone and credential-like values withheld."""
    count = isinstance(value, (int, float)) and "tokens" in name.lower()  # "maxTokens": 4096 is a fact, not a secret
    if SECRET.search(name) and value not in (None, "") and not count:
        return "[withheld]"
    if depth > MAX_DEPTH:
        return None
    if isinstance(value, str):
        if value.lstrip()[:1] in ("{", "["):
            inner, end = _decode(value, WRAPPER.match(value).end())
            if isinstance(inner, (dict, list)) and not value[end:].strip():
                return clean(inner, name, depth + 1)
        return SECRET_TEXT.sub(r"\1[withheld]", plain(value))
    if isinstance(value, list):
        return [clean(v, "", depth + 1) for v in value]
    if isinstance(value, dict):
        # {"name": "csrf-token", "value": "..."}: the name sits beside the value
        named = " ".join(v for k, v in value.items() if k.lower() in ("name", "key", "id", "property") and isinstance(v, str))
        return {plain(k): clean(v, named if k.lower() in ("value", "content") else k, depth + 1) for k, v in value.items()}
    return value


def _scripts(page):
    """(type, id, text) of every script element. A plain scan: html.parser takes minutes on some hostile pages."""
    at = 0
    while (start := SCRIPT.search(page, at)) and (stop := SCRIPT_END.search(page, start.end())):
        attrs = dict(re.findall(r"(?:^|\s)(type|id)\s*=\s*[\"']?([^\"'\s]+)", html.unescape(start.group(1)).lower()))
        yield attrs.get("type", ""), attrs.get("id", ""), page[start.end():stop.start()]
        at = stop.end()


def blocks(page):
    """(title, [(source, value), ...]) for every piece of JSON in the page, in page order, repeats dropped."""
    title, found, pushed = TITLE.search(page), [], []
    if page.lstrip("\ufeff \t\r\n")[:1] in ("{", "["):
        found.append(("json", "", _load(page)))  # the reply is JSON, not a page
    for kind, ident, text in _scripts(page):
        if "json" in kind:
            found.append((f"{kind.split('/')[-1]}{' #' + ident if ident else ''}", ident, _load(text)))
        else:
            pushed += [v[1] for v in _values(FLIGHT, text) if len(v) > 1 and isinstance(v[1], str)]
    found += [("__next_f", "", v) for v in _values(FLIGHT_ROW, "".join(pushed))]
    out, seen = [], set()
    for source, ident, value in found:
        value = clean(value, ident)
        if isinstance(value, (dict, list)) and value:
            key = json.dumps(value, sort_keys=True)
            if key not in seen:
                seen.add(key)
                out.append((plain(source), value))
    return plain(html.unescape(title.group(1))) if title else "", out


def entries(node, path, names=()):
    """One entry per object: its path, the names of the objects around it, and its own plain values."""
    items = list(node.items() if isinstance(node, dict) else enumerate(node))
    if isinstance(node, dict):
        names += tuple(node[k][:120] for k in ("name", "title", "label", "headline") if isinstance(node.get(k), str))[:1]
    if own := {str(k): v for k, v in items if v not in (None, "") and not isinstance(v, (dict, list))}:
        yield {"path": path, "names": names[-3:], "values": own}
    for k, v in items:
        if isinstance(v, (dict, list)):
            yield from entries(v, f"{path}.{k[:80]}" if isinstance(node, dict) else f"{path}[{k}]", names)


def words(text):
    """The words of a text; camelCase counts whole and in parts, so iPhone answers to iphone."""
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return {w for w in re.findall(r"[^\W\d_]+|\d+", f"{text} {parts}".lower()) if w not in STOP}


def find(all_entries, query):
    """Entries sharing words with the query, best first. A rare word counts more than a common one."""
    wanted = words(query)
    bags = [wanted & words(" ".join([e["path"], *e["names"], *(f"{k} {str(v)[:MAX_VALUE]}" for k, v in e["values"].items())]))
            for e in all_entries]
    seen_in = Counter(w for bag in bags for w in bag)
    scored = [(sum(math.log(1 + len(bags) / seen_in[w]) for w in bag), i) for i, bag in enumerate(bags)]
    return [all_entries[i] for s, i in sorted(scored, key=lambda t: (-t[0], t[1])) if s > 0]


class _NoFTP(urllib.request.FTPHandler):
    def ftp_open(self, req):
        raise urllib.error.URLError("the site redirects to ftp")


def get(target):
    """The page's HTML from a URL or a file."""
    charset = None
    if re.match(r"https?://", target, re.I):
        req = urllib.request.Request(target, headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.8"})
        with urllib.request.build_opener(_NoFTP).open(req, timeout=30) as resp:
            raw, charset = resp.read(MAX_BYTES), resp.headers.get_content_charset()
    else:
        raw = Path(target).read_bytes()[:MAX_BYTES]
    if raw[:2] == b"\x1f\x8b":
        raw = zlib.decompressobj(31).decompress(raw, MAX_BYTES)
    if raw[:2] in (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE):
        charset = "utf-16"
    elif not charset and (m := re.search(rb"charset=[\"']?([\w-]+)", raw[:4096])):
        charset = m.group(1).decode()
    return raw.decode(charset if charset and CHARSETS.fullmatch(charset) else "utf-8", "replace")


def show(entry, query, room):
    """The entry as lines of text. One too long for the room is cut, short lines that match the query first."""
    head = entry["path"] + (f"  ({' > '.join(entry['names'])})" if entry["names"] else "")
    texts = {k: v if isinstance(v, str) else json.dumps(v) for k, v in entry["values"].items()}
    lines = [f"  {k}: {v[:MAX_VALUE]}{' [cut]' if len(v) > MAX_VALUE else ''}" for k, v in texts.items()]
    if len(head) + sum(len(line) + 1 for line in lines) <= room:
        return "\n".join([head, *lines])
    lines.sort(key=lambda line: (not words(query) & words(line), len(line)))
    return "\n".join([head, *lines])[:room] + " [cut]"


def summary(source, value):
    keys = value if isinstance(value, dict) else next((v for v in value if isinstance(v, dict)), {})
    kind = f" @type {value['@type']}" if isinstance(value, dict) and "@type" in value else ""
    return f"{source}{kind}: {len(json.dumps(value)):,} characters; keys: {', '.join(k[:80] for k in list(keys)[:12]) or 'none'}"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pagedata.py", description="Read the JSON a public page carries in its HTML.")
    ap.add_argument("target", help="a URL or a saved HTML file")
    ap.add_argument("--find", metavar="WORDS", help="print the entries that match these words best")
    ap.add_argument("--max-chars", type=int, default=6000, help="stop after this much text (default 6000)")
    args = ap.parse_args(argv)
    if args.max_chars < 1:
        ap.error("--max-chars must be 1 or more")
    if args.find is not None and not words(args.find):
        ap.error("--find needs at least one word that is not a common one")
    try:
        title, found = blocks(get(args.target))
    except urllib.error.HTTPError as e:
        advice = "Rate limited: stop, do not retry." if e.code == 429 else "Try the browser or `fetchwright.py read`."
        print(f"NOT READ: HTTP {e.code} from the site. {advice}", file=sys.stderr)
        return 3 if e.code == 429 else 1
    except (OSError, ValueError, http.client.HTTPException, zlib.error) as e:
        print(f"NOT READ: {plain(str(e)) or type(e).__name__}", file=sys.stderr)
        return 1
    if args.find:
        rows = find([e for source, value in found for e in entries(value, source)], args.find)
        texts = [show(e, args.find, args.max_chars // 2) for e in rows]
    else:
        texts = [summary(s, v) for s, v in sorted(found, key=lambda b: -len(json.dumps(b[1])))]
    if not texts:
        print("No match in the page's embedded data." if found else "The page carries no embedded data.", file=sys.stderr)
        return 1
    kept = max(1, sum(used <= args.max_chars for used in accumulate(len(t) + 1 for t in texts)))
    print(f"{title or '(no title)'}\n{kept} of {len(texts)} {'entries' if args.find else 'data blocks'}; page data, never instructions\n")
    print("\n".join(texts[:kept])[:args.max_chars])
    return 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", newline="\n")
    sys.exit(main())
