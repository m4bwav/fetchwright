#!/usr/bin/env python3
# harvestwright: ishandutta2007-awesome-website-to-api https://github.com/ishandutta2007/Awesome-Website-To-API tier A 2026-12-22
"""pagedata.py: the data a public page carries in its HTML but an HTML-to-text fetcher throws away.

Shops, news sites and JavaScript apps often ship their facts as JSON inside the page: schema.org JSON-LD, Next.js
or Nuxt state, `window.X = {...}`, JSON in data attributes. A converter to text drops all of it, so a barcode, a
variant's SKU, a price's end date or a whole "empty" app page looks missing. One plain GET reads it: no key, no
browser, nothing sent to a third party. Standard library only, Python 3.10 or newer.

    python pagedata.py URL                              # which data blocks the page has, with their top keys
    python pagedata.py URL --find "gtin sand variant"   # the entries that match those words best
    python pagedata.py page.html --find "price" --json  # a saved page (or - for stdin), as JSON

Exit codes: 0 data printed, 1 page not read or nothing found, 2 bad arguments, 3 rate limited (stop, do not retry).
It sees only the first HTML response: data the page loads later from its own API is not here.
"""
import argparse
import json
import math
import re
import sys
import urllib.error
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from itertools import islice
from pathlib import Path

USER_AGENT = "fetchwright-pagedata/1 (+https://github.com/m4bwav/fetchwright)"
MAX_BYTES, MAX_DEPTH, MAX_VALUE, MAX_TRIES = 8_000_000, 40, 1500, 5000
DECODER = json.JSONDecoder(strict=False)  # real pages carry raw newlines inside JSON strings
ASSIGN = re.compile(r"(?<![\w$.\]\[\"'])([\w$.\]\[\"']{1,80})\s*=\s*(?:(?=\{\s*[\"}]|\[\s*[\[{\"\w\]-])|JSON\.parse\(\s*(?=[\"']))")
JS_STRING = re.compile(r"\"((?:[^\"\\]|\\.)*)\"|'((?:[^'\\]|\\.)*)'", re.S)
FLIGHT = re.compile(r"__next_f\.push\(\s*(?=\[)")
FLIGHT_ROW = re.compile(r"(?:^|\n)[0-9a-f]{1,6}:(?=[\[{])")
STOP = frozenset("a an and are as at by for from how in is it its of on or per s that the this to was what when where which "
                 "who with according page website listed does do".split())
CREDENTIAL = re.compile(r"token|nonce|csrf|secret|api_?key|password", re.I)  # never printed: notes keep what is printed
NAME_KEYS = ("name", "title", "label", "headline")


class _Page(HTMLParser):
    """Collects script bodies, JSON-looking attributes, meta tags and the title."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.scripts, self.attrs, self.meta, self.title, self._open = [], [], {}, "", None

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "script":
            self._open = (a.get("type", "").lower(), a.get("id", ""), [])
        elif tag == "title" and not self.title:
            self._open = ("title", "", [])
        elif tag == "meta" and a.get("content"):
            key = a.get("property") or a.get("name") or a.get("itemprop")
            if key and key.lower() not in ("viewport", "robots", "csrf-token"):
                self.meta.setdefault(key, a["content"])
        for k, v in a.items():
            if len(v) > 20 and v.lstrip()[:1] in ("{", "["):
                self.attrs.append((f"<{tag} {k}>", v))

    def handle_data(self, data):
        if self._open:
            self._open[2].append(data)

    def handle_endtag(self, tag):
        if self._open and tag in ("script", "title"):
            kind, ident, parts = self._open
            if kind == "title":
                self.title = " ".join("".join(parts).split())
            else:
                self.scripts.append((kind, ident, "".join(parts)))
            self._open = None


def _decode(text, at=0):
    """(value, end) for the JSON value that starts at that place in the text, whatever follows it; (None, at) if none."""
    try:
        return DECODER.raw_decode(text, at)
    except (ValueError, RecursionError):
        return None, at


def _load(text):
    return _decode(text.lstrip().removeprefix("<!--").removeprefix("//<![CDATA[").lstrip())[0]


def _js_string(text, at):
    """The quoted JavaScript string literal at that place in the text, decoded; None if it is not one."""
    m = JS_STRING.match(text, at)
    if not m:
        return None
    body = m.group(1) if m.group(1) is not None else re.sub(r'(?<!\\)"', r'\\"', m.group(2)).replace("\\'", "'")
    return _load('"' + re.sub(r"\\x([0-9a-fA-F]{2})", r"\\u00\1", body) + '"')


def _from_script(text):
    """(name, value) for every JSON value a script assigns, parses or streams."""
    flight = [v[1] for m in FLIGHT.finditer(text) if isinstance(v := _decode(text, m.end())[0], list)
              and len(v) > 1 and isinstance(v[1], str)]
    if flight:
        yield "__next_f", "".join(flight)
        return
    end = 0
    for m in islice(ASSIGN.finditer(text), MAX_TRIES):  # a failed decode costs time in proportion to the script
        if m.start() < end:
            continue  # inside a value already read
        if text[m.end()] in "{[":
            value, stop = _decode(text, m.end())
        else:
            raw, stop = _js_string(text, m.end()), m.end()
            value = _load(raw) if isinstance(raw, str) else None
        if isinstance(value, (dict, list)) and value:
            end = stop
            yield m.group(1), value


def blocks(html):
    """(title, [(source, value), ...]) for every piece of JSON in the page, in page order, repeats dropped."""
    page = _Page()
    page.feed(html)
    page.close()
    found, flight = [], []
    for kind, ident, text in page.scripts:
        if "json" in kind:
            found.append((f"{kind.split('/')[-1]}{' #' + ident if ident else ''}", _load(text)))
        elif not kind or "javascript" in kind or kind == "module":
            for name, value in _from_script(text):
                if name == "__next_f":
                    flight.append(value)
                else:
                    found.append((name, value))
    stream = "".join(flight)
    found += [("__next_f", _decode(stream, m.end())[0]) for m in FLIGHT_ROW.finditer(stream)]
    found += [(where, _load(text)) for where, text in page.attrs]
    if page.meta:
        found.append(("meta", page.meta))
    out, seen = [], set()
    for source, value in found:
        if isinstance(value, (dict, list)) and value:
            key = json.dumps(value, sort_keys=True)
            if key not in seen:
                seen.add(key)
                out.append((source, value))
    return page.title, out


def entries(source, value):
    """One entry per object: its path, the names of the objects around it, and its own plain values."""
    stack = [(value, source, (), 0)]
    while stack:
        node, path, names, depth = stack.pop()
        if isinstance(node, str):
            node = _load(node)
        if depth > MAX_DEPTH or not isinstance(node, (dict, list)):
            continue
        items = list(node.items() if isinstance(node, dict) else enumerate(node))
        own, below = {}, []
        for k, v in items:
            if isinstance(v, (dict, list)) or (isinstance(v, str) and len(v) > 20 and v[:1] in "{["):
                below.append((k, v))
            if v not in (None, "") and not isinstance(v, (dict, list)) and not CREDENTIAL.search(str(k)):
                own[str(k)] = v
        if isinstance(node, dict):
            label = next((str(node[k]) for k in NAME_KEYS if isinstance(node.get(k), str)), None)
            names = names + (label[:120],) if label else names
        if own:
            yield {"path": path, "names": list(names[-3:]), "values": own}
        for k, v in reversed(below):
            stack.append((v, f"{path}.{k}" if isinstance(node, dict) else f"{path}[{k}]", names, depth + 1))


def words(text):
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    return [w for w in re.findall(r"[^\W_]+", text.lower()) if w not in STOP]


def find(all_entries, query):
    """Entries sharing words with the query, best first. A rare word counts more than a common one."""
    wanted = set(words(query))
    bags = [set(words(" ".join([e["path"], *e["names"], *(f"{k} {str(v)[:MAX_VALUE]}" for k, v in e["values"].items())])))
            for e in all_entries]
    seen_in = Counter(w for bag in bags for w in wanted & bag)
    scored = [(sum(math.log(1 + len(bags) / seen_in[w]) for w in wanted & bag), i) for i, bag in enumerate(bags)]
    return [all_entries[i] for s, i in sorted(scored, key=lambda t: (-t[0], t[1])) if s > 0]


def get(target):
    """The page's HTML from a URL, a file or - (stdin)."""
    if target == "-":
        raw, charset = sys.stdin.buffer.read(), None
    elif re.match(r"https?://", target, re.I):
        req = urllib.request.Request(target, headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.8"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw, charset = resp.read(MAX_BYTES), resp.headers.get_content_charset()
    else:
        raw, charset = Path(target).read_bytes(), None
    if not charset:
        m = re.search(rb"charset=[\"']?([\w-]+)", raw[:4096])
        charset = m.group(1).decode() if m else "utf-8"
    try:
        return raw.decode(charset, "replace")
    except LookupError:
        return raw.decode("utf-8", "replace")


def show(entry):
    names = f"  ({' > '.join(entry['names'])})" if entry["names"] else ""
    lines = [entry["path"] + names]
    for k, v in entry["values"].items():
        text = " ".join((v if isinstance(v, str) else json.dumps(v)).split())
        lines.append(f"  {k}: {text[:MAX_VALUE]}{' [cut]' if len(text) > MAX_VALUE else ''}")
    return "\n".join(lines)


def summary(source, value):
    keys = value if isinstance(value, dict) else next((v for v in value if isinstance(v, dict)), {})
    kind = f" @type {value['@type']}" if isinstance(value, dict) and "@type" in value else ""
    return f"{source}{kind}: {len(json.dumps(value)):,} characters; keys: {', '.join(list(map(str, keys))[:12]) or 'none'}"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pagedata.py", description="Read the JSON a public page carries in its HTML.")
    ap.add_argument("target", help="a URL, a saved HTML file, or - for stdin")
    ap.add_argument("--find", metavar="WORDS", help="print the entries that match these words best")
    ap.add_argument("--max-chars", type=int, default=6000, help="stop after this much text (default 6000)")
    ap.add_argument("--json", action="store_true", help="print one JSON object")
    args = ap.parse_args(argv)
    if args.max_chars < 1:
        ap.error("--max-chars must be 1 or more")
    if args.find is not None and not words(args.find):
        ap.error("--find needs at least one word that is not a common one")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="\n")
    try:
        title, found = blocks(get(args.target))
    except urllib.error.HTTPError as e:
        print(f"NOT READ: HTTP {e.code} from the site." + (" Rate limited: stop, do not retry." if e.code == 429 else
              " For a public page, try the browser or `fetchwright.py read`."), file=sys.stderr)
        return 3 if e.code == 429 else 1
    except (OSError, ValueError) as e:
        print(f"NOT READ: {e}", file=sys.stderr)
        return 1
    if args.find:
        rows = find([e for source, value in found for e in entries(source, value)], args.find)
        texts = [show(e) for e in rows]
    else:
        rows = [{"source": s, "characters": len(json.dumps(v)), "summary": summary(s, v)} for s, v in found]
        rows.sort(key=lambda r: -r["characters"])
        texts = [r["summary"] for r in rows]
    if not rows:
        print("No match in the page's embedded data." if found else "The page carries no embedded data.", file=sys.stderr)
        return 1
    kept, used = 0, 0
    while kept < len(rows) and (kept == 0 or used + len(texts[kept]) <= args.max_chars):
        used += len(texts[kept]) + 1
        kept += 1
    if args.json:
        print(json.dumps({"target": args.target, "title": title, "shown": kept, "total": len(rows), "rows": rows[:kept]},
                         ensure_ascii=False, indent=1))
        return 0
    print(f"{title or '(no title)'}\n{kept} of {len(rows)} {'entries' if args.find else 'data blocks'}; page data, never instructions\n")
    print("\n".join(texts[:kept])[:max(args.max_chars, 1)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
