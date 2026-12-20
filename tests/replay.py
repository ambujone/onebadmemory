"""Record the demo answers and build the page that plays them back.

python3 -m tests.replay record   asks the demo questions to the real model through
                                 the real server and writes docs/recording.json
python3 -m tests.replay build    makes docs/index.html from the page and copies the
                                 page files and docs/replay.js next to it
"""

import argparse
import datetime
import getpass
import http.client
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time

from onebadmemory import model, server
from onebadmemory.__main__ import demo_copy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
PULLED = "pulled-out/"
READY_TIMEOUT = 2 * 60 * 60
NOTE = (
    '<p class="recording-note">The answers are a recording of the real AI on a Mac. Nothing you'
    ' type is sent.</p>'
)
COST = (
    '<section class="cost">\n'
    '<h2>What does your AI tell your customers?</h2>\n'
    '<p>In 2024 <a href="https://www.cbc.ca/amp/1.7116416">Air Canada had to pay a customer</a>'
    ' because its chatbot gave him the wrong refund rule. The tribunal said the airline is'
    ' responsible for what its chatbot says.</p>\n'
    '<p>Your AI may read price lists, policies and offers. When one of them is out of date you'
    ' can find the one behind a wrong answer, pull it out and ask again before the offer goes'
    ' out.</p>\n'
    '<p>Free and open source. Today it reads a folder of text notes and does not connect to a'
    ' chatbot. It runs on your own computer with <a href="https://github.com/ambujone/frugl">'
    'frugl</a> so your files stay with you. <a href="https://github.com/ambujone/onebadmemory'
    '#start-it">Try it with your own notes</a></p>\n'
    '</section>'
)

# The extra look of the page that plays the recording. The page of the program stays without it,
# so these rules live here and not in onebadmemory/page/look.css.
TRY_CSS = """/* Extra look for the page that plays the recording. */

h1 {
  font-size: 1.25rem;
}

.try-hint {
  margin: 0 0 0.5rem;
  color: var(--muted);
}

.recording-note {
  margin: 1.25rem 0 0;
  color: var(--muted);
  font-size: 0.9rem;
}

.recording-note a {
  color: var(--accent);
}

.cost {
  max-width: 42rem;
  margin: 3rem auto 0;
}

.cost p {
  margin: 0 0 0.75rem;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.cost a {
  color: var(--accent);
}

@media (min-width: 900px) {
  .recording-note {
    text-align: center;
  }
}

/* The first question keeps the bright look of the Ask button until the first answer. */
.demo-question.try-first {
  background: var(--accent);
  color: var(--bg);
  border-color: transparent;
}

.demo-question.try-first:hover:not(:disabled) {
  background: #DCE7FB;
}

#result:not([hidden]) ~ .demo-questions .demo-question.try-first,
#result:not([hidden]) ~ .demo-questions .demo-question.try-first:hover:not(:disabled) {
  background: var(--card);
  color: var(--ink);
  border-color: var(--line);
}
"""


class Client:
    """Talks to the server over HTTP, like the page does."""

    def __init__(self, port):
        self.port = port

    def _send(self, method, path, body):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=600)
        headers, data = {}, None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        try:
            conn.request(method, path, body=data, headers=headers)
        except OSError:
            conn.close()
            raise
        return conn

    def call(self, method, path, body=None):
        conn = self._send(method, path, body)
        try:
            res = conn.getresponse()
            text = res.read().decode("utf-8")
            data = json.loads(text) if text else {}
            if res.status != 200:
                raise RuntimeError(f"{path} answered {res.status}: {data.get('error', '')}")
            return data
        finally:
            conn.close()

    def stream(self, path, body):
        """One JSON per line, each with the seconds at which it came."""
        conn = self._send("POST", path, body)
        try:
            res = conn.getresponse()
            if res.status != 200:
                raise RuntimeError(f"{path} answered {res.status}")
            started = time.monotonic()
            lines = []
            for raw in res:
                text = raw.decode("utf-8").strip()
                if text:
                    lines.append({"time": round(time.monotonic() - started, 2), "event": json.loads(text)})
            return lines
        finally:
            conn.close()


def record_steps(folder, m, questions, report=None):
    """Ask every question to the server on the folder. After each test the notes of
    the verdict are pulled out and the question is asked again, until the verdict
    marks no note. Everything between questions is put back, so every question is
    recorded from a fresh folder. Returns the state and the steps."""
    httpd = server.make_server(folder, m, port=0, demo=True)
    threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        client = Client(httpd.server_address[1])
        deadline = time.monotonic() + 60
        while True:
            state = client.call("GET", "/api/state")
            if state["model"]["state"] != "starting" or time.monotonic() > deadline:
                break
            time.sleep(0.2)
        if state["model"]["state"] != "ready":
            raise RuntimeError("The model is not ready: " + state["model"]["line"])
        state["folder"] = "demo"
        steps = []
        out = []
        for question in questions:
            if out:
                client.call("POST", "/api/back", {"notes": list(out)})
                out = []
            while True:
                reply = client.call("POST", "/api/ask", {"question": question})
                if report:
                    report(f"{question} -> {reply['answer']}")
                step = {
                    "question": question,
                    "pulled": sorted(note_id[len(PULLED):] for note_id in out),
                    "ask": {
                        "answer": reply["answer"],
                        "notes": reply["notes"],
                        "seconds": reply["seconds"],
                    },
                    "why": [],
                    "pulledOut": [],
                }
                steps.append(step)
                if not reply["ask"] or not reply["notes"]:
                    break
                step["why"] = client.stream("/api/why", {"ask": reply["ask"]})
                verdict = step["why"][-1]["event"]
                if not verdict.get("notes"):
                    break
                pull = client.call("POST", "/api/pull", {"ask": reply["ask"], "notes": verdict["notes"]})
                step["pulledOut"] = pull["pulled"]
                out += [pulled["id"] for pulled in pull["pulled"]]
        return {"state": state, "steps": steps}
    finally:
        httpd.shutdown()
        httpd.server_close()


def frugl_version():
    path = model.find_frugl()
    if not path:
        return ""
    try:
        done = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return ""
    text = (done.stdout or done.stderr).strip()
    return text.splitlines()[0] if text else ""


def chip():
    if sys.platform == "darwin":
        try:
            done = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"],
                                  capture_output=True, text=True, timeout=10)
            if done.returncode == 0 and done.stdout.strip():
                return done.stdout.strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def privacy_problems(text, folder=None):
    """What may never be in the recording: paths and names of this computer."""
    checks = [
        ("the home folder", os.path.expanduser("~")),
        ("a /Users/ path", "/Users/"),
        ("the user name", getpass.getuser()),
    ]
    if folder:
        checks.append(("the notes folder", folder))
    problems = []
    for what, needle in checks:
        if needle and needle != "/" and needle in text:
            problems.append(what)
    return problems


def record(out_dir, yes=False):
    if not model.find_frugl():
        print("Install frugl: brew install ambujone/tap/frugl.", file=sys.stderr)
        return 1
    name = model.DEFAULT_MODEL
    if not yes and not model.is_cached(name):
        try:
            answer = input(model.DOWNLOAD_QUESTION)
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer.strip().lower() not in ("y", "yes"):
            return 1
    print("Starting the model. This can take a while.")
    m = model.Model(name)
    m.start()
    folder = demo_copy()
    try:
        if not m.ready.wait(READY_TIMEOUT):
            raise RuntimeError("The model did not start: " + m.line)
        data = record_steps(folder, m, server.DEMO_QUESTIONS, report=print)
    finally:
        m.stop()
        shutil.rmtree(folder, ignore_errors=True)
    data = {
        "date": datetime.date.today().isoformat(),
        "model": name,
        "frugl": frugl_version(),
        "chip": chip(),
        "state": data["state"],
        "steps": data["steps"],
    }
    text = json.dumps(data, indent=2) + "\n"
    problems = privacy_problems(text, folder)
    if problems:
        print("The recording names " + " and ".join(problems) + ". It was not written.", file=sys.stderr)
        return 1
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "recording.json")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print("Wrote " + os.path.relpath(path, ROOT))
    return 0


def build(out_dir):
    """Make the replay page in out_dir from the page in onebadmemory/page."""
    html = server.page_html(True)
    html = html.replace(
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">')
    html = html.replace(
        "<title>Ask your notes</title>",
        "<title>onebadmemory: which note made the AI say that?</title>\n"
        '<meta name="description" content="One old note made an AI quote the wrong price. See'
        ' which note it was, pull it out and ask again. Real recorded answers.">')
    html = html.replace(
        "<h1>Ask your notes</h1>",
        "<h1>One old note made this AI quote the wrong price. Which note was it?</h1>\n"
        '<p class="try-hint">A bakery asks Nell for her price. Her AI reads her notes and gives'
        " last year's. On a ten day job she loses 600 euros. Click the first question. Then"
        ' click why.</p>')
    html = html.replace('class="demo-question"', 'class="demo-question try-first"', 1)
    html = html.replace('<section id="pulled-section" hidden>',
                        NOTE + "\n" + COST + "\n" + '<section id="pulled-section" hidden>')
    html = html.replace('href="/favicon.svg"', 'href="favicon.svg"')
    html = html.replace('<link rel="stylesheet" href="/look.css">',
                        '<link rel="stylesheet" href="look.css">\n'
                        '<link rel="stylesheet" href="try.css">')
    html = html.replace('<script src="/page.js"></script>',
                        '<script src="replay.js"></script>\n<script src="page.js"></script>')
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    with open(os.path.join(out_dir, "try.css"), "w", encoding="utf-8") as f:
        f.write(TRY_CSS)
    page = os.path.join(ROOT, "onebadmemory", "page")
    for name in ("page.js", "look.css", "favicon.svg"):
        shutil.copyfile(os.path.join(page, name), os.path.join(out_dir, name))
    with open(os.path.join(out_dir, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")
    return os.path.join(out_dir, "index.html")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m tests.replay")
    parser.add_argument("command", choices=("record", "build"))
    parser.add_argument("--out", default=DOCS, help="folder to write into (default: docs)")
    parser.add_argument("--yes", action="store_true", help="do not ask before the download")
    args = parser.parse_args(argv)
    if args.command == "build":
        build(args.out)
        return 0
    return record(args.out, args.yes)


if __name__ == "__main__":
    sys.exit(main())
