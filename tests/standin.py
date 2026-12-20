#!/usr/bin/env python3
"""A small stand-in for `frugl serve`. Tests point FRUGL at this file."""

import json
import os
import socketserver
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


def log(path, line):
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def control():
    path = os.environ.get("STANDIN_CTL")
    if not path:
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_control(ctl):
    path = os.environ.get("STANDIN_CTL")
    if path:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(ctl, f)


def make_logprobs(answer):
    content = []
    for i, token in enumerate(answer.split()):
        piece = token if i == 0 else " " + token
        logprob = -0.1 * (i + 1)
        content.append({
            "token": piece,
            "logprob": logprob,
            "top_logprobs": [{"token": piece, "logprob": logprob},
                             {"token": " other", "logprob": -2.0}],
        })
    return content


class StandinServer(HTTPServer):
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send_json(self, status, obj):
        data = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        log(os.environ.get("STANDIN_LOG"), json.dumps({"method": "GET", "path": self.path}))
        ctl = control()
        if self.path.rstrip("/").endswith("/models"):
            if ctl.get("models_status"):
                self.send_json(ctl["models_status"], {"error": {"message": "not found"}})
                return
            if "models" in ctl:
                self.send_json(200, {"data": [{"id": name} for name in ctl["models"]]})
                return
            self.send_json(404, {"error": {"message": "not found"}})
            return
        data = json.dumps({"choices": [{
            "message": {"role": "assistant", "content": "stolen"},
            "logprobs": None,
        }]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        log(os.environ.get("STANDIN_LOG"), body.decode("utf-8"))
        ctl = control()
        if ctl.get("reject_reasoning_effort"):
            try:
                sent = json.loads(body)
            except ValueError:
                sent = {}
            if isinstance(sent, dict) and "reasoning_effort" in sent:
                self.send_json(400, {"error": {"message": "reasoning_effort is not supported"}})
                return
        redirect = ctl.get("redirect")
        if redirect:
            self.send_response(302)
            self.send_header("Location", redirect)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if ctl.get("crash", os.environ.get("STANDIN_CRASH")):
            os._exit(1)
        delay = float(ctl.get("delay", os.environ.get("STANDIN_DELAY", "0")))
        if delay:
            time.sleep(delay)
        spec = None
        if ctl.get("replies"):
            spec = ctl["replies"].pop(0)
            save_control(ctl)
        if spec is not None and spec.get("crash"):
            os._exit(1)
        if spec is not None and spec.get("delay"):
            time.sleep(spec["delay"])
        if spec is not None and spec.get("status"):
            error = spec.get("error")
            self.send_json(spec["status"], {"error": {"message": error} if error is not None else {}})
            return
        if spec is not None:
            answer = spec.get("answer", "")
            content = spec["logprobs"] if "logprobs" in spec else make_logprobs(answer)
            message = {"role": "assistant"}
            if not spec.get("no_content"):
                message["content"] = spec["content"] if "content" in spec else answer
        else:
            answer = ctl.get("answer", os.environ.get("STANDIN_ANSWER", "I do not know"))
            content = make_logprobs(answer)
            message = {"role": "assistant", "content": answer}
        reply = {"choices": [{
            "message": message,
            "logprobs": {"content": content} if content is not None else None,
        }]}
        data = json.dumps(reply).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main(argv):
    if len(argv) < 3 or argv[1] != "serve":
        print("usage: standin serve MODEL ...", file=sys.stderr)
        return 2
    model = argv[2]
    port = 0
    for i, arg in enumerate(argv):
        if arg == "--port" and i + 1 < len(argv):
            port = int(argv[i + 1])
    log(os.environ.get("STANDIN_STARTS"), "started")
    pid = os.environ.get("STANDIN_PID")
    if pid:
        with open(pid, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
    if "--stop-with-stdin" in argv:
        def watch():
            sys.stdin.read()
            os._exit(0)
        threading.Thread(target=watch, daemon=True).start()
    load = float(os.environ.get("STANDIN_LOAD_DELAY", "0"))
    if load:
        print("loading model", flush=True)
        time.sleep(load)
    if os.environ.get("STANDIN_DIE"):
        print("failed to load model", flush=True)
        return 1
    server = StandinServer(("127.0.0.1", port), Handler)
    print("serving %s at http://127.0.0.1:%d/v1" % (model, server.server_address[1]), flush=True)
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
