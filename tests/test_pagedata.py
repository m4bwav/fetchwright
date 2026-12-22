"""Offline tests for pagedata.py. No network: every page here is invented.
Run from the repository root: python tests/test_pagedata.py"""
import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
import unittest.mock
import urllib.error
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "skills", "fetchwright", "scripts"))
import pagedata as pd  # noqa: E402

SHOP = """<html><head><title>Ridge Tent</title><meta property="og:type" content="product">
<script type="application/ld+json">{"@type":"Product","name":"Ridge Tent","offers":[
 {"name":"Sand","gtin13":"1111111111111","priceValidUntil":"2030-01-31"},
 {"name":"Moss","gtin13":"2222222222222","priceValidUntil":"2030-02-28"}]}</script></head>
<body><h1>Ridge Tent</h1><p>Two colours.</p></body></html>"""


def run(html, *args):
    """(exit code, stdout, stderr) of the CLI on a saved page."""
    out, err = io.StringIO(), io.StringIO()
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        path = Path(d, "p.html")
        path.write_bytes(html.encode("utf-8"))
        code = pd.main([str(path), *args])
    return code, out.getvalue(), err.getvalue()


def values(html):
    return dict(pd.blocks(html)[1])


class Blocks(unittest.TestCase):
    def test_json_scripts_and_meta(self):
        title, found = pd.blocks(SHOP)
        self.assertEqual(title, "Ridge Tent")
        self.assertEqual([s for s, _ in found], ["ld+json", "meta"])

    def test_assignments(self):
        got = values("""<script>window.A={"a":{"b":"x=[1]"}};let bad={a:1};w["k"]=[{"n":1}]</script>""")
        self.assertEqual(got, {"window.A": {"a": {"b": "x=[1]"}}, 'w["k"]': [{"n": 1}]})

    def test_json_parse_string(self):
        got = values(r"""<script>var s = JSON.parse('{\u0022q\u0022:\u0022it\'s\u0022,"n":[1]}')</script>""")
        self.assertEqual(got, {"s": {"q": "it's", "n": [1]}})

    def test_next_stream_split_over_two_scripts(self):
        a, b = (json.dumps([1, part]) for part in ('1:{"sku":"A', '9"}\n'))
        got = values(f"<script>self.__next_f.push({a})</script><script>self.__next_f.push({b})</script>")
        self.assertEqual(got, {"__next_f": {"sku": "A9"}})

    def test_data_attribute_and_json_inside_a_string(self):
        inner = json.dumps({"topic": json.dumps({"post": "hello from the first post"})}).replace('"', "&quot;")
        code, out, _ = run(f'<div data-preloaded="{inner}"></div>', "--find", "first post")
        self.assertEqual(code, 0)
        self.assertIn("post: hello from the first post", out)

    def test_repeats_and_broken_json_are_dropped(self):
        block = '<script type="application/ld+json">{"a":1}</script>'
        self.assertEqual(len(pd.blocks(block * 2 + '<script type="application/json">{oops</script>')[1]), 1)


class Find(unittest.TestCase):
    def test_best_entry_first(self):
        code, out, _ = run(SHOP, "--find", "GTIN of the moss colour")
        self.assertEqual(code, 0)
        self.assertLess(out.index("2222222222222"), out.index("1111111111111"))

    def test_output_is_capped(self):
        code, out, _ = run(SHOP, "--find", "gtin", "--max-chars", "40")
        self.assertEqual(code, 0)
        self.assertIn("1 of 2 entries", out)

    def test_credentials_are_not_printed(self):
        _, out, _ = run('<script>window.S={"shop":"Ridge","accessToken":"tok-123"}</script>', "--find", "ridge token")
        self.assertIn("Ridge", out)
        self.assertNotIn("tok-123", out)


class Edges(unittest.TestCase):
    def test_nothing_found(self):
        for html, args in (("", ()), ("<p>plain</p>", ()), (SHOP, ("--find", "zebra"))):
            code, out, err = run(html, *args)
            self.assertEqual((code, out), (1, ""))
            self.assertTrue(err)

    def test_bad_arguments(self):
        for args in (("--max-chars", "0"), ("--max-chars", "-5"), ("--find", ""), ("--find", "the of")):
            with self.assertRaises(SystemExit) as cm:
                run(SHOP, *args)
            self.assertEqual(cm.exception.code, 2)

    def test_http_errors(self):
        for status, want in ((429, 3), (403, 1)):
            error = urllib.error.HTTPError("https://example.org", status, "no", {}, None)
            with unittest.mock.patch.object(pd.urllib.request, "urlopen", side_effect=error) as op, \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(pd.main(["https://example.org"]), want)
            self.assertEqual(op.call_count, 1)

    def test_hostile_pages_finish(self):
        start = time.time()
        for body in ("a" * 1_000_000, 'a="' * 200_000, "a={" * 100_000, "a=JSON.parse('" * 50_000):
            pd.blocks(f"<script>{body}</script>")
        pd.blocks('<script type="application/json">' + "[" * 100_000 + "</script>")
        self.assertLess(time.time() - start, 20)


if __name__ == "__main__":
    unittest.main()
