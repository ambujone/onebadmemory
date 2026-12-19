"""The local web server."""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import notes as notes_mod

MAX_BODY = 64 * 1024
PAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page")
MODEL = {"name": "Qwen/Qwen3-1.7B", "state": "starting", "line": ""}

FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/page.js": ("page.js", "text/javascript; charset=utf-8"),
    "/look.css": ("look.css", "text/css; charset=utf-8"),
}


def display_path(folder):
    home = os.path.expanduser("~")
    if folder == home:
        return "~"
    if folder.startswith(home + os.sep):
        return "~" + folder[len(home):]
    return folder


def state(folder):
    found, skipped = notes_mod.read_notes(folder)
    return {
        "folder": display_path(folder),
        "notes": [{"id": n["id"], "name": n["name"], "size": n["size"]} for n in found],
        "pulled": notes_mod.read_pulled(folder),
        "skipped": skipped,
        "model": dict(MODEL),
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "onebadmemory"

    def log_message(self, format, *args):
        pass

    def _send(self, code, body, ctype="text/plain; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj), "application/json; charset=utf-8")

    def _host_ok(self):
        port = self.server.server_address[1]
        host = self.headers.get("Host", "").lower()
        return host in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _post_ok(self):
        port = self.server.server_address[1]
        origin = self.headers.get("Origin")
        if origin is not None and origin.lower() not in (
            f"http://127.0.0.1:{port}", f"http://localhost:{port}"
        ):
            return False
        ctype = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        return ctype == "application/json"

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, "Forbidden")
        path = urlsplit(self.path).path
        if path == "/api/state":
            return self._json(200, state(self.server.folder))
        if path in FILES:
            name, ctype = FILES[path]
            with open(os.path.join(PAGE_DIR, name), "rb") as f:
                return self._send(200, f.read(), ctype)
        return self._send(404, "Not found")

    def do_POST(self):
        if not self._host_ok() or not self._post_ok():
            return self._send(403, "Forbidden")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self._send(400, "Bad request")
        if length < 0:
            return self._send(400, "Bad request")
        if length > MAX_BODY:
            return self._send(413, "Too large")
        self.rfile.read(length)
        return self._send(404, "Not found")


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, folder):
        super().__init__(address, Handler)
        self.folder = folder


def make_server(folder, port=8500):
    ports = [0] if port == 0 else range(port, port + 100)
    for p in ports:
        try:
            return Server(("127.0.0.1", p), folder)
        except OSError:
            continue
    raise OSError("No free port on 127.0.0.1")
