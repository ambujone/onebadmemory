"""The recording of the demo and the page that plays it back."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from html import escape
from unittest import mock

from onebadmemory import model, server
from tests import replay

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDIN = os.path.join(ROOT, "tests", "standin.py")
DOCS = os.path.join(ROOT, "docs")
RECORDING = os.path.join(DOCS, "recording.json")
NODE = shutil.which("node")
SKIP_NODE = "node is needed to run docs/replay.js in tests/test_replay.py"
SKIP_RECORDING = "docs/recording.json has not been recorded yet"
UNKNOWN_QUESTION = "This page is a recording. It knows only the questions below."
NO_RECORDING = "This page could not load its recording. Reload the page."

Q1 = "What is my day rate?"
Q2 = "Where is my note filed?"
QUESTIONS = [Q1, Q2]


def entry(token, logprob, top=None):
    options = top if top is not None else [(token, logprob)]
    return {"token": token, "logprob": logprob,
            "top_logprobs": [{"token": t, "logprob": l} for t, l in options]}


def sure(answer):
    """Logprobs of an answer the model stands behind."""
    return [entry(token, -0.1 * (i + 1), [(token, -0.1 * (i + 1)), (" other", -30)])
            for i, token in enumerate(answer.split())]


def shaky(answer):
    """Logprobs that push a asked-for token far down, so the drop is clear."""
    return [entry(token, -0.1 * (i + 1), [(token, -0.1 * (i + 1)), (" other", -25)])
            for i, token in enumerate(answer.split())]


REPLIES = [
    {"answer": "320 euros", "logprobs": sure("320 euros")},
    {"answer": "I do not know", "logprobs": shaky("I do not know")},
    {"answer": "It is filed.", "logprobs": sure("It is filed.")},
    {"answer": "I do not know", "logprobs": shaky("I do not know")},
]

HARNESS = r'''
"use strict";
const fs = require("fs");
const vm = require("vm");
const failures = [];

function check(name, ok, detail) {
  if (!ok) failures.push(name + " | " + detail);
}
function report() {
  if (failures.length) { console.log(failures.join("\n")); process.exit(1); }
  console.log("PASS");
}
function fail(e) { console.log(String((e && e.stack) || e)); process.exit(1); }

const recording = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const elements = {};
function byId(id) {
  return elements[id] || (elements[id] = {textContent: "", hidden: false});
}
const sandbox = {
  fetch: (url) => {
    if (String(url) !== "recording.json") {
      return Promise.reject(new Error("unexpected fetch " + url));
    }
    return Promise.resolve({ok: true, json: async () => recording});
  },
  setTimeout: setTimeout,
  clearTimeout: clearTimeout,
  TextEncoder: TextEncoder,
  ReadableStream: ReadableStream,
  document: {getElementById: byId},
  console: console,
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), sandbox);

async function post(path, body) {
  return sandbox.fetch(path, {method: "POST", body: JSON.stringify(body)});
}
async function ask(question) {
  const res = await post("/api/ask", {question: question});
  return {ok: res.ok, status: res.status, data: await res.json()};
}
async function readWhy(number) {
  const res = await post("/api/why", {ask: number});
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  const lines = [];
  while (true) {
    const chunk = await reader.read();
    if (chunk.done) break;
    buffer += decoder.decode(chunk.value, {stream: true});
    let at;
    while ((at = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, at).trim();
      buffer = buffer.slice(at + 1);
      if (line) lines.push(JSON.parse(line));
    }
  }
  return lines;
}
'''

FLOW = r'''
(async () => {
  const state = await (await sandbox.fetch("/api/state")).json();
  check("state folder", state.folder === recording.state.folder, state.folder);
  check("state ready", state.model.state === "ready", state.model.state);
  check("state notes", state.notes.length === recording.state.notes.length, "");

  const questions = [];
  for (const step of recording.steps) {
    if (!questions.includes(step.question)) questions.push(step.question);
  }
  for (const question of questions) {
    const first = recording.steps.find((s) => s.question === question && s.pulled.length === 0);
    const after = recording.steps.find((s) => s.question === question && s.pulled.length > 0);
    const one = await ask(question);
    check("ask ok " + question, one.ok, "");
    check("ask answer " + question, one.data.answer === first.ask.answer, one.data.answer);
    check("ask notes " + question,
          JSON.stringify(one.data.notes) === JSON.stringify(first.ask.notes), "");
    check("ask number " + question, one.data.ask > 0, one.data.ask);

    const why = await readWhy(one.data.ask);
    const want = first.why.map((line) => line.event);
    check("why lines " + question, JSON.stringify(why) === JSON.stringify(want),
          why.length + " of " + want.length);
    const verdict = why[why.length - 1];

    const pull = await post("/api/pull", {ask: one.data.ask, notes: verdict.notes});
    const pulled = await pull.json();
    check("pull ok " + question, pull.ok, JSON.stringify(pulled));
    const now = await (await sandbox.fetch("/api/state")).json();
    check("state pulled " + question,
          JSON.stringify(now.pulled) === JSON.stringify(pulled.pulled), JSON.stringify(now.pulled));
    check("state hides the pulled note " + question,
          !now.notes.some((n) => n.id === verdict.notes[0]), "");

    const twice = await ask(question);
    check("ask again answer " + question, twice.data.answer === after.ask.answer, twice.data.answer);

    const back = await post("/api/back", {notes: pulled.pulled.map((p) => p.id)});
    check("back ok " + question, back.ok, "");
    const fresh = await (await sandbox.fetch("/api/state")).json();
    check("state clean " + question, fresh.pulled.length === 0, JSON.stringify(fresh.pulled));

    const anew = await ask(question);
    check("ask anew answer " + question, anew.data.answer === first.ask.answer, anew.data.answer);

    const again = await post("/api/pull", {ask: anew.data.ask, notes: verdict.notes});
    const againPulled = await again.json();
    check("second pull ok " + question, again.ok, JSON.stringify(againPulled));
    const twiceSame = await post("/api/pull", {ask: anew.data.ask, notes: verdict.notes});
    check("pull of a pulled note fails " + question, twiceSame.status === 409, twiceSame.status);
    const backAgain = await post("/api/back", {notes: againPulled.pulled.map((p) => p.id)});
    check("second back ok " + question, backAgain.ok, "");
  }

  const stranger = await ask("What is the weather tomorrow?");
  check("unknown question answer", stranger.data.answer === "UNKNOWN", stranger.data.answer);
  check("unknown question ask", stranger.data.ask === 0, stranger.data.ask);
  const unknownBack = await post("/api/back", {notes: ["pulled-out/rate.txt"]});
  check("back of a note that is not out", unknownBack.status === 400, unknownBack.status);
})().then(report, fail);
'''.replace("UNKNOWN", UNKNOWN_QUESTION)

NORMALIZE = r'''
(async () => {
  for (const question of ["what is my day rate", "  What   IS my day rate?? ",
                          "WHAT IS MY DAY RATE.", "What is my day rate!"]) {
    const got = await ask(question);
    check("question match " + JSON.stringify(question),
          got.data.ask > 0 && got.data.answer === "320 euros", got.data.answer);
  }
  const other = await ask("Is my day rate 320 euros?");
  check("another question is not a match", other.data.answer === "UNKNOWN", other.data.answer);
  const longer = await ask("What is my day rate at Quernby Bakery?");
  check("a longer question is not a match", longer.data.answer === "UNKNOWN", longer.data.answer);
})().then(report, fail);
'''.replace("UNKNOWN", UNKNOWN_QUESTION)

BROKEN_HARNESS = r'''
"use strict";
const fs = require("fs");
const vm = require("vm");
const failures = [];

function check(name, ok, detail) {
  if (!ok) failures.push(name + " | " + detail);
}
function report() {
  if (failures.length) { console.log(failures.join("\n")); process.exit(1); }
  console.log("PASS");
}
function fail(e) { console.log(String((e && e.stack) || e)); process.exit(1); }

const elements = {};
function byId(id) {
  return elements[id] || (elements[id] = {textContent: "", hidden: false});
}
const sandbox = {
  fetch: () => Promise.resolve({ok: false}),
  setTimeout: setTimeout,
  clearTimeout: clearTimeout,
  TextEncoder: TextEncoder,
  ReadableStream: ReadableStream,
  document: {getElementById: byId},
  console: console,
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), sandbox);
'''

BROKEN = r'''
(async () => {
  await new Promise((done) => setTimeout(done, 20));
  check("one sentence", byId("count").textContent === "BROKEN", byId("count").textContent);
  let threw = false;
  try {
    await sandbox.fetch("/api/state");
  } catch (e) {
    threw = true;
  }
  check("state fails", threw, "");
})().then(report, fail);
'''.replace("BROKEN", NO_RECORDING)


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.ctl = os.path.join(cls.tmp, "ctl.json")
        cls.env = mock.patch.dict(os.environ, {"STANDIN_CTL": cls.ctl})
        cls.env.start()
        cls.model = model.Model("Qwen/Qwen3-1.7B", frugl=[sys.executable, STANDIN])
        cls.model.start()
        assert cls.model.ready.wait(10)

    @classmethod
    def tearDownClass(cls):
        cls.model.stop()
        cls.env.stop()
        shutil.rmtree(cls.tmp, True)

    def record(self):
        """A two note folder in which each question hangs on one note."""
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        for name, text in (("rate.txt", "My day rate is 320 euros."),
                           ("other.txt", "My note from 2024 is filed.")):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                f.write(text)
        with open(self.ctl, "w", encoding="utf-8") as f:
            json.dump({"replies": REPLIES}, f)
        return folder, replay.record_steps(folder, self.model, QUESTIONS)

    def test_record_follows_every_pull(self):
        _, data = self.record()
        steps = data["steps"]
        self.assertEqual([step["question"] for step in steps], [Q1, Q1, Q2, Q2])
        first, again, other, other_again = steps
        self.assertEqual(first["pulled"], [])
        self.assertEqual(first["ask"]["answer"], "320 euros")
        self.assertEqual([note["id"] for note in first["ask"]["notes"]], ["rate.txt"])
        self.assertEqual(first["pulledOut"],
                         [{"id": "pulled-out/rate.txt", "name": "rate.txt"}])
        without, verdict = (line["event"] for line in first["why"])
        self.assertEqual(without["without"], ["rate.txt"])
        self.assertEqual(without["answer"], "I do not know")
        self.assertEqual(verdict["verdict"], "one")
        self.assertEqual(verdict["notes"], ["rate.txt"])
        times = [line["time"] for line in first["why"]]
        self.assertEqual(times, sorted(times))
        self.assertEqual(again["pulled"], ["rate.txt"])
        self.assertEqual(again["ask"]["answer"], server.NO_NOTE)
        self.assertEqual(again["ask"]["notes"], [])
        self.assertEqual(again["why"], [])
        self.assertEqual(other["pulled"], [])
        self.assertEqual(other["ask"]["answer"], "It is filed.")
        self.assertEqual(other["pulledOut"],
                         [{"id": "pulled-out/other.txt", "name": "other.txt"}])
        self.assertEqual(other_again["pulled"], ["other.txt"])
        self.assertEqual(data["state"]["folder"], "demo")
        self.assertEqual([note["id"] for note in data["state"]["notes"]],
                         ["other.txt", "rate.txt"])

    def test_the_recording_names_no_path_or_user(self):
        folder, data = self.record()
        text = json.dumps(data)
        self.assertNotIn(folder, text)
        self.assertNotIn("/Users/", text)
        self.assertEqual(replay.privacy_problems(text), [])

    @unittest.skipUnless(NODE, SKIP_NODE)
    def test_replay_js_answers_like_the_recording(self):
        _, data = self.record()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "recording.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            self.run_node(HARNESS + FLOW, path)

    @unittest.skipUnless(NODE, SKIP_NODE)
    def test_replay_js_knows_a_question_typed_in_other_case_or_spacing(self):
        _, data = self.record()
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "recording.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
            self.run_node(HARNESS + NORMALIZE, path)

    @unittest.skipUnless(NODE, SKIP_NODE)
    def test_replay_js_says_when_the_recording_did_not_load(self):
        self.run_node(BROKEN_HARNESS + BROKEN, None)

    def run_node(self, script, recording_path):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "run.js")
            with open(path, "w", encoding="utf-8") as f:
                f.write(script)
            command = [NODE, path, os.path.join(DOCS, "replay.js")]
            if recording_path:
                command.append(recording_path)
            done = subprocess.run(command, capture_output=True, text=True, timeout=60)
        out = (done.stdout + done.stderr).strip()
        self.assertEqual(done.returncode, 0, out)
        self.assertIn("PASS", out)


class BuildTest(unittest.TestCase):
    @staticmethod
    def read(path):
        with open(path, "rb") as f:
            return f.read()

    def test_build_makes_the_page_from_the_sources(self):
        with tempfile.TemporaryDirectory() as out:
            replay.build(out)
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                html = f.read()
            self.assertNotIn('href="/', html)
            self.assertNotIn('src="/', html)
            self.assertNotIn("style=", html)
            self.assertIn('href="favicon.svg"', html)
            self.assertIn('href="look.css"', html)
            self.assertIn('href="try.css"', html)
            self.assertIn('<meta http-equiv="Content-Security-Policy" content="default-src \'self\'">',
                          html)
            self.assertIn("<title>onebadmemory: which note made the AI say that?</title>", html)
            self.assertIn(
                '<meta name="description" content="One old note made an AI quote the wrong price.'
                ' See which note it was, pull it out and ask again. Real recorded answers.">',
                html)
            self.assertIn("<h1>One old note made this AI quote the wrong price."
                          " Which note was it?</h1>", html)
            self.assertIn('<p class="try-hint">A bakery asks Nell for her price. Her AI reads her'
                          " notes and gives last year's. On a ten day job she loses 600 euros."
                          ' Click the first question. Then click why.</p>', html)
            self.assertIn("The answers are a recording of the real AI on a Mac."
                          " Nothing you type is sent.", html)
            self.assertIn('href="https://github.com/ambujone/onebadmemory#start-it"', html)
            self.assertIn('class="demo-question try-first"', html)
            self.assertEqual(html.count('class="demo-question try-first"'), 1)
            self.assertEqual(html.count('class="demo-question"'), len(server.DEMO_QUESTIONS) - 1)
            self.assertLess(html.index('class="demo-questions"'),
                            html.index("recording-note"),
                            "the recording line no longer sits under the question buttons")
            self.assertIn('data-demo="1"', html)
            for question in server.DEMO_QUESTIONS:
                self.assertIn(escape(question), html)
            self.assertLess(html.index('src="replay.js"'), html.index('src="page.js"'))
            page = os.path.join(ROOT, "onebadmemory", "page")
            for name in ("page.js", "look.css", "favicon.svg"):
                self.assertEqual(self.read(os.path.join(out, name)),
                                 self.read(os.path.join(page, name)), name)
            self.assertTrue(os.path.isfile(os.path.join(out, "try.css")))
            self.assertTrue(os.path.isfile(os.path.join(out, ".nojekyll")))

    def test_the_cost_section_stands_after_the_recording_note(self):
        with tempfile.TemporaryDirectory() as out:
            replay.build(out)
            with open(os.path.join(out, "index.html"), encoding="utf-8") as f:
                html = f.read()
        note_at = html.index('<p class="recording-note">')
        note_end = html.index("</p>", note_at) + len("</p>")
        cost_at = html.index('<section class="cost">')
        self.assertEqual(html[note_end:cost_at], "\n")
        self.assertNotIn("Use it with your own notes", html)
        self.assertIn('<a href="https://www.cbc.ca/amp/1.7116416">Air Canada had to pay a'
                      " customer</a>", html)
        self.assertIn('<a href="https://github.com/ambujone/frugl">frugl</a>', html)
        self.assertIn('<a href="https://github.com/ambujone/onebadmemory#start-it">Try it with'
                      " your own notes</a>", html)
        self.assertIn("<h2>What does your AI tell your customers?</h2>", html)
        self.assertIn("In 2024 <a href=\"https://www.cbc.ca/amp/1.7116416\">Air Canada had to pay"
                      " a customer</a> because its chatbot gave him the wrong refund rule. The"
                      " tribunal said the airline is responsible for what its chatbot says.", html)
        self.assertIn("Your AI may read price lists, policies and offers. When one of them is out"
                      " of date you can find the one behind a wrong answer, pull it out and ask"
                      " again before the offer goes out.", html)
        self.assertIn("Free and open source. Today it reads a folder of text notes and does not"
                      " connect to a chatbot. It runs on your own computer with", html)

    def test_the_extra_look_stays_out_of_the_program_page(self):
        with open(os.path.join(ROOT, "onebadmemory", "page", "look.css"),
                  encoding="utf-8") as f:
            css = f.read()
        self.assertNotIn("recording-note", css)
        self.assertNotIn("try-first", css)
        self.assertNotIn("try-hint", css)

    def test_docs_are_built_from_the_current_page(self):
        with tempfile.TemporaryDirectory() as out:
            replay.build(out)
            built = self.read(os.path.join(out, "index.html"))
            try_css = self.read(os.path.join(out, "try.css"))
        self.assertEqual(self.read(os.path.join(DOCS, "index.html")), built)
        self.assertEqual(self.read(os.path.join(DOCS, "try.css")), try_css)
        page = os.path.join(ROOT, "onebadmemory", "page")
        for name in ("page.js", "look.css", "favicon.svg"):
            self.assertEqual(self.read(os.path.join(DOCS, name)),
                             self.read(os.path.join(page, name)), name)
        self.assertTrue(os.path.isfile(os.path.join(DOCS, ".nojekyll")))
        self.assertTrue(os.path.isfile(os.path.join(DOCS, "replay.js")))


@unittest.skipUnless(os.path.isfile(RECORDING), SKIP_RECORDING)
class DocsRecordingTest(unittest.TestCase):
    def test_the_recording_is_clean(self):
        with open(RECORDING, encoding="utf-8") as f:
            text = f.read()
        data = json.loads(text)
        for key in ("date", "model", "frugl", "chip"):
            self.assertTrue(data[key], key)
        self.assertEqual(data["state"]["folder"], "demo")
        asked = {step["question"] for step in data["steps"]}
        for question in server.DEMO_QUESTIONS:
            self.assertIn(question, asked)
        for step in data["steps"]:
            times = [line["time"] for line in step["why"]]
            self.assertEqual(times, sorted(times))
        self.assertEqual(replay.privacy_problems(text), [])
        self.assertNotIn("/var/folders/", text)
        self.assertNotIn("/tmp/", text)
