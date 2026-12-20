"""The local web server."""

import collections
import json
import os
import socketserver
import threading
import time
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from . import model as model_mod
from . import notes as notes_mod
from . import why as why_mod

MAX_BODY = 64 * 1024
NOTE_CHARS = notes_mod.NOTE_CHARS
KEEP_ASKS = 20
NO_NOTE = "No note is about this."
NO_NOTES = [{"text": "(no notes)"}]
PAGE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "page")

DEMO_QUESTIONS = [
    "What is my day rate at Quernby Bakery?",
    "What is the phone number of Dapplecot School?",
    "When does Tolmie Shoes pay my invoice?",
]

FILES = {
    "/page.js": ("page.js", "text/javascript; charset=utf-8"),
    "/look.css": ("look.css", "text/css; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}


def display_path(folder):
    home = os.path.expanduser("~")
    if folder == home:
        return "~"
    if folder.startswith(home + os.sep):
        return "~" + folder[len(home):]
    return folder


def page_html(demo):
    with open(os.path.join(PAGE_DIR, "index.html"), encoding="utf-8") as f:
        html = f.read()
    buttons = ""
    if demo:
        html = html.replace("<body>", '<body data-demo="1">')
        buttons = '<div class="demo-questions">\n' + "\n".join(
            f'<button type="button" class="demo-question" disabled>{escape(q)}</button>'
            for q in DEMO_QUESTIONS
        ) + "\n</div>"
    return html.replace("<!-- demo-questions -->", buttons)


def state(server):
    found, skipped = notes_mod.read_notes(server.folder)
    return {
        "folder": display_path(server.folder),
        "notes": [{"id": n["id"], "name": n["name"], "size": n["size"]} for n in found],
        "pulled": notes_mod.read_pulled(server.folder),
        "skipped": skipped,
        "model": server.model.status(),
    }


def ask(server, question):
    started = time.monotonic()

    def seconds():
        return round(time.monotonic() - started, 2)

    with server.ask_lock:
        found, _ = notes_mod.read_notes(server.folder)
        picked = notes_mod.pick(found, question)
        if not picked:
            return {"ask": 0, "answer": NO_NOTE, "notes": [], "seconds": seconds()}
        cards = []
        original = {}
        for note in picked:
            text = note["text"].strip()
            shown, before, after = notes_mod.part_for(text, question)
            cards.append({
                "id": note["id"],
                "name": note["name"],
                "text": shown,
                "cut": len(text) > NOTE_CHARS,
                "before": before,
                "after": after,
            })
            original[note["id"]] = note["text"]
        try:
            reply = server.model.complete(model_mod.prompt(cards, question))
        except model_mod.ModelError as e:
            return {"ask": 0, "answer": str(e), "notes": [], "seconds": seconds()}
        number = server.next_ask
        server.next_ask += 1
        server.asks[number] = {
            "question": question,
            "notes": cards,
            "original": original,
            "first": {"answer": reply["answer"], "logprobs": reply["logprobs"]},
        }
        while len(server.asks) > KEEP_ASKS:
            server.asks.popitem(last=False)
        return {"ask": number, "answer": reply["answer"], "notes": cards, "seconds": seconds()}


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
        if path == "/":
            return self._send(200, page_html(self.server.demo), "text/html; charset=utf-8")
        if path == "/api/state":
            return self._json(200, state(self.server))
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
        try:
            body = json.loads(self.rfile.read(length))
        except ValueError:
            return self._json(400, {"error": "Bad request."})
        if not isinstance(body, dict):
            return self._json(400, {"error": "Bad request."})
        path = urlsplit(self.path).path
        if path == "/api/ask":
            question = body.get("question")
            if not isinstance(question, str) or not question.strip():
                return self._json(400, {"error": "Ask a question."})
            return self._json(200, ask(self.server, question.strip()))
        if path == "/api/why":
            number = body.get("ask")
            record = None
            if isinstance(number, int) and not isinstance(number, bool):
                record = self.server.asks.get(number)
            if record is None:
                return self._json(404, {"error": "Ask again."})
            return self._why(record)
        if path == "/api/pull":
            return self._pull(body)
        if path == "/api/back":
            return self._back(body)
        return self._send(404, "Not found")

    def _pull(self, body):
        number = body.get("ask")
        ids = body.get("notes")
        record = None
        if isinstance(number, int) and not isinstance(number, bool):
            record = self.server.asks.get(number)
        if record is None:
            return self._json(404, {"error": "Ask again."})
        if (not isinstance(ids, list) or not ids or len(set(ids)) != len(ids)
                or not all(isinstance(i, str) for i in ids)):
            return self._json(400, {"error": "Bad request."})
        known = {card["id"] for card in record["notes"]}
        if any(note_id not in known for note_id in ids):
            return self._json(400, {"error": "That note is not one of the notes it read."})
        try:
            pulled = notes_mod.pull_out(self.server.folder, ids, record["original"])
        except notes_mod.NotesError as e:
            return self._json(e.status, {"error": e.message})
        return self._json(200, {"pulled": pulled})

    def _back(self, body):
        ids = body.get("notes")
        if (not isinstance(ids, list) or not ids or len(set(ids)) != len(ids)
                or not all(isinstance(i, str) for i in ids)):
            return self._json(400, {"error": "Bad request."})
        listed = {p["id"] for p in notes_mod.read_pulled(self.server.folder)}
        if any(note_id not in listed for note_id in ids):
            return self._json(400, {"error": "That note is not in the pulled out notes."})
        try:
            back = notes_mod.put_back(self.server.folder, ids)
        except notes_mod.NotesError as e:
            return self._json(e.status, {"error": e.message})
        return self._json(200, {"notes": back})

    def _why(self, record):
        started = time.monotonic()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Security-Policy", "default-src 'self'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

        def send(event):
            try:
                self.wfile.write((json.dumps(event) + "\n").encode("utf-8"))
                self.wfile.flush()
                return True
            except OSError:
                return False

        def ask_cards(cards):
            try:
                return self.server.model.complete(
                    model_mod.prompt(cards or NO_NOTES, record["question"]))
            except model_mod.ModelError:
                raise why_mod.Failed()

        with self.server.ask_lock:
            final = why_mod.run(record["notes"], record["question"], record["first"],
                                ask_cards, send)
            if final is None:
                return
            final["seconds"] = round(time.monotonic() - started, 2)
            send(final)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def __init__(self, address, folder, model, demo):
        super().__init__(address, Handler)
        self.folder = folder
        self.model = model
        self.demo = demo
        self.ask_lock = threading.Lock()
        self.asks = collections.OrderedDict()
        self.next_ask = 1


def make_server(folder, model, port=8500, demo=False):
    ports = [0] if port == 0 else range(port, port + 100)
    for p in ports:
        try:
            return Server(("127.0.0.1", p), folder, model, demo)
        except OSError:
            continue
    raise OSError("No free port on 127.0.0.1")
