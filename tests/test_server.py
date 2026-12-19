import http.client
import json
import os
import shutil
import tempfile
import threading
import unittest

from onebadmemory import server


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.write("a.txt", "hello")
        self.write("sub/b.md", "world")
        self.write("<img src=x onerror=alert(1)>.txt", "boom")
        self.httpd = server.make_server(self.folder, port=0)
        self.port = self.httpd.server_address[1]
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def write(self, rel, text):
        path = os.path.join(self.folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def request(self, method, path, body=None, headers=None, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.putrequest(method, path, skip_host=True)
        conn.putheader("Host", host if host is not None else f"127.0.0.1:{self.port}")
        for key, value in (headers or {}).items():
            conn.putheader(key, value)
        if body is not None:
            conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        res = conn.getresponse()
        data = res.read()
        conn.close()
        return res.status, {k.lower(): v for k, v in res.getheaders()}, data

    def post(self, path, body, headers):
        return self.request("POST", path, body, headers)

    def test_state(self):
        status, headers, data = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "application/json; charset=utf-8")
        state = json.loads(data)
        self.assertEqual(state["folder"], self.folder)
        names = [n["name"] for n in state["notes"]]
        self.assertEqual(names, ["<img src=x onerror=alert(1)>.txt", "a.txt", "sub/b.md"])
        self.assertEqual([n["id"] for n in state["notes"]], names)
        self.assertEqual(state["notes"][1]["size"], 5)
        self.assertEqual(state["pulled"], [])
        self.assertEqual(state["skipped"], [])
        self.assertEqual(set(state["model"]), {"name", "state", "line"})
        self.assertIn(state["model"]["state"], ("starting", "ready", "broken"))

    def test_state_lists_unreadable_note_as_skipped(self):
        if os.geteuid() == 0:
            self.skipTest("root can read any file")
        path = os.path.join(self.folder, "secret.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("hidden")
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o644)
        status, _, data = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        state = json.loads(data)
        names = [n["name"] for n in state["notes"]]
        self.assertNotIn("secret.txt", names)
        self.assertEqual([s["name"] for s in state["skipped"]], ["secret.txt"])
        self.assertIn("Permission denied", state["skipped"][0]["why"])

    def test_localhost_host_is_allowed(self):
        status, _, _ = self.request("GET", "/api/state", host=f"localhost:{self.port}")
        self.assertEqual(status, 200)

    def test_wrong_host_is_refused(self):
        for host in (f"evil.example:{self.port}", "127.0.0.1:1", "127.0.0.1", ""):
            status, _, _ = self.request("GET", "/api/state", host=host)
            self.assertEqual(status, 403, host)

    def test_post_with_foreign_origin_is_refused(self):
        status, _, _ = self.post("/api/ask", b"{}", {
            "Origin": "http://evil.example",
            "Content-Type": "application/json",
        })
        self.assertEqual(status, 403)

    def test_post_as_text_plain_is_refused(self):
        status, _, _ = self.post("/api/ask", b"{}", {
            "Origin": f"http://127.0.0.1:{self.port}",
            "Content-Type": "text/plain",
        })
        self.assertEqual(status, 403)

    def test_post_with_own_origin_and_json_passes_refusals(self):
        status, _, _ = self.post("/nowhere", b"{}", {
            "Origin": f"http://127.0.0.1:{self.port}",
            "Content-Type": "application/json",
        })
        self.assertEqual(status, 404)

    def test_post_without_origin_is_allowed_past_refusals(self):
        status, _, _ = self.post("/nowhere", b"{}", {"Content-Type": "application/json"})
        self.assertEqual(status, 404)

    def test_big_body_gets_413(self):
        body = b"{" + b" " * (64 * 1024) + b"}"
        status, _, _ = self.post("/api/ask", body, {
            "Origin": f"http://127.0.0.1:{self.port}",
            "Content-Type": "application/json",
        })
        self.assertEqual(status, 413)

    def test_page_headers_and_no_inline_script(self):
        for path, ctype in (
            ("/", "text/html; charset=utf-8"),
            ("/page.js", "text/javascript; charset=utf-8"),
            ("/look.css", "text/css; charset=utf-8"),
        ):
            status, headers, data = self.request("GET", path)
            self.assertEqual(status, 200, path)
            self.assertEqual(headers["content-type"], ctype)
            self.assertEqual(headers["content-security-policy"], "default-src 'self'")
            self.assertEqual(headers["x-content-type-options"], "nosniff")
            if path == "/":
                self.assertNotIn(b"<script>", data)
                self.assertNotIn(b"<style", data)
                self.assertNotIn(b" onerror=", data)

    def test_page_script_writes_text_only(self):
        _, _, data = self.request("GET", "/page.js")
        text = data.decode("utf-8")
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(bad, text)

    def test_unknown_path_is_404(self):
        status, _, _ = self.request("GET", "/nope")
        self.assertEqual(status, 404)
