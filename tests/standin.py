#!/usr/bin/env python3
"""A small stand-in for `frugl serve`. Tests point FRUGL at this file."""

import json
import os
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


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        log(os.environ.get("STANDIN_LOG"), body.decode("utf-8"))
        ctl = control()
        if ctl.get("crash", os.environ.get("STANDIN_CRASH")):
            os._exit(1)
        delay = float(ctl.get("delay", os.environ.get("STANDIN_DELAY", "0")))
        if delay:
            time.sleep(delay)
        answer = ctl.get("answer", os.environ.get("STANDIN_ANSWER", "I do not know"))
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
        reply = {"choices": [{"message": {"role": "assistant", "content": answer},
                              "logprobs": {"content": content}}]}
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
    load = float(os.environ.get("STANDIN_LOAD_DELAY", "0"))
    if load:
        print("loading model", flush=True)
        time.sleep(load)
    if os.environ.get("STANDIN_DIE"):
        print("failed to load model", flush=True)
        return 1
    server = HTTPServer(("127.0.0.1", port), Handler)
    print("serving %s at http://127.0.0.1:%d/v1" % (model, server.server_address[1]), flush=True)
    if "--stop-with-stdin" in argv:
        def watch():
            sys.stdin.read()
            os._exit(0)
        threading.Thread(target=watch, daemon=True).start()
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
