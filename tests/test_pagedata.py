"""Offline tests for pagedata.py. Every page here is invented; the web server in Web runs on this computer.
Run from the repository root: python tests/test_pagedata.py"""
import contextlib
import gzip
import io
import json
import socketserver
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "fetchwright" / "scripts"))
import pagedata as pd  # noqa: E402


def ld(value):
    text = value if isinstance(value, str) else json.dumps(value)
    return f'<script type="application/ld+json">{text}</script>'


SHOP = "<title>Ridge\nTent</title>" + ld({"@type": "Product", "name": "Ridge Tent", "offers": [
    {"name": "Sand", "gtin13": "1111111111111"}, {"name": "Moss", "gtin13": "2222222222222"}]})


def run(page, *args):
    """(exit code, stdout, stderr) of the CLI on a saved page or a URL. The output must survive strict UTF-8."""
    out, err = (io.TextIOWrapper(io.BytesIO(), encoding="utf-8", newline="\n") for _ in range(2))
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        path = Path(d, "p.html")
        path.write_bytes(page if isinstance(page, bytes) else page.encode("utf-8"))
        code = pd.main([page if str(page).startswith("http:") else str(path), *args])
        out.flush(), err.flush()
    return code, out.buffer.getvalue().decode(), err.buffer.getvalue().decode()


class Reading(unittest.TestCase):
    def test_block_list_and_repeats(self):
        code, out, _ = run(SHOP + ld({"a": 1}) * 2 + ld("{oops"))
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("Ridge Tent\n2 of 2 data blocks"))
        self.assertIn("ld+json @type Product:", out)

    def test_next_stream_split_over_two_scripts(self):
        a, b = (json.dumps([1, part]) for part in ('1:{"sku":"A', '9"}\n'))
        _, found = pd.blocks(f"<script>self.__next_f.push({a})</script><script>self.__next_f.push({b})</script>")
        self.assertEqual(found, [("__next_f", {"sku": "A9"})])

    def test_wrappers_and_encodings(self):
        body = '{"gtin":"777"}'
        pages = [ld(w) for w in (f"\ufeff{body}", f"//<![CDATA[\n{body}\n//]]>", f"/*<![CDATA[*/{body}/*]]>*/", f"<!--{body}-->")]
        for page in (*pages, body, ld(body).encode("utf-16"), gzip.compress(ld(body).encode())):
            self.assertIn("gtin: 777", run(page, "--find", "gtin")[1], page)

    def test_best_entry_first_and_case(self):
        out = run(SHOP, "--find", "GTIN of the moss colour")[1]
        self.assertLess(out.index("2222222222222"), out.index("1111111111111"))
        self.assertEqual(run(ld({"name": "iPhone"}), "--find", "iphone")[0], 0)

    def test_long_entry_does_not_hide_the_next(self):
        long = {f"key{i}": "tent " * 50 for i in range(40)} | {"gtin": "1"}
        out = run(ld([long, {"gtin": "2"}]), "--find", "gtin tent", "--max-chars", "1000")[1]
        self.assertIn("gtin: 1", out)
        self.assertIn("gtin: 2", out)

    def test_nothing_found_and_bad_arguments(self):
        for page, args in (("", ()), ("<p>plain</p>", ()), (SHOP, ("--find", "zebra"))):
            self.assertEqual(run(page, *args)[:2], (1, ""))
        for args in (("--max-chars", "0"), ("--find", ""), ("--find", "the of")):
            with self.assertRaises(SystemExit):
                run(SHOP, *args)


class Hostile(unittest.TestCase):
    def test_credentials_are_withheld(self):
        names = ("accessToken api-key x-api-key passwd pwd passphrase authorization bearer jwt sessionId cookie credentials "
                 "privateKey access_key xsrf").split()
        inner = json.dumps({"token": "LEAK"})
        cases = [{n: "LEAK"} for n in names] + [
            {"token": {"value": "LEAK", "gtin": "1"}}, {"gtin": {"password": ["LEAK"]}}, {"state": inner}, {"state": inner + ";"},
            {"name": "csrf-token", "value": "LEAK"}, {"url": "https://a.b/x?access_token=LEAK"}, {"h": "Bearer LEAK"}]
        pages = [ld([case, {"gtin": "1"}]) for case in cases]
        pages.append('<script type="application/json" id="auth-token">{"v":"LEAK"}</script>' + ld({"gtin": "1"}))
        for page in pages:
            code, out, _ = run(page, "--find", "gtin token value h url state " + " ".join(names))
            self.assertEqual(code, 0)
            self.assertNotIn("LEAK", out, page)
        self.assertIn("4096", run(ld({"maxTokens": 4096}), "--find", "tokens")[1])

    def test_a_page_cannot_steer_the_terminal(self):
        bad = "\x1b[2J\x9b\u202e\ud800"
        page = "<title>t&#27;\u202e</title>" + ld({f"gtin{bad}\nforged": f"x{bad}\ny", "@type": bad + "T"})
        for args in ((), ("--find", "gtin")):
            code, out, _ = run(page, *args)
            self.assertEqual(code, 0)
            self.assertTrue(all(c.isprintable() or c == "\n" for c in out), out)
            self.assertNotIn("\nforged", out)

    def test_hostile_pages_finish(self):
        pushes, deep = '<script>__next_f.push([1,"', '{"a":' * 100_000
        for page in ("<script>" + pushes[8:] * 400_000 + "</script>", '<a b="' * 400_000, "<!--" * 400_000, "<script " * 400_000,
                     "<script>" * 400_000, ld(deep), ld({"k" * 1_000_000: [{"gtin": 1}] * 20_000})):
            start = time.time()
            run(page, "--find", "gtin")
            self.assertLess(time.time() - start, 15, page[:40])


class Web(unittest.TestCase):
    def test_every_bad_answer_is_reported(self):
        answers = {"ok": b"200 OK\r\n\r\n" + SHOP.encode(), "slow": b"429 Slow\r\n\r\n", "no": b"403 No\r\n\r\n", "bad": None,
                   "ftp": b"302 F\r\nLocation: ftp://127.0.0.1/x\r\n\r\n", "port": b"302 F\r\nLocation: http://127.0.0.1:x/\r\n\r\n",
                   "cut": b"200 OK\r\nTransfer-Encoding: chunked\r\n\r\n50\r\nabc"}

        class Reply(socketserver.BaseRequestHandler):
            def handle(self):
                answer = answers[self.request.recv(4096).split()[1].decode().strip("/")]
                self.request.sendall(b"HTTP/1.1 " + answer if answer else b"garbage\x1b\r\n\r\n")

        with socketserver.TCPServer(("127.0.0.1", 0), Reply) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{server.server_address[1]}/"
            for name, want in {"ok": 0, "slow": 3, "no": 1, "bad": 1, "ftp": 1, "port": 1, "cut": 1, "a b": 1}.items():
                code, out, err = run(base + name)
                self.assertEqual((code, "NOT READ" in err, "\x1b" in err), (want, want > 0, False), name + err)
                self.assertEqual(name == "ftp", "ftp" in err)
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
