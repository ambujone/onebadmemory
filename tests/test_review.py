"""Faults found in review. Each test proves one fault and fails until it is fixed."""

import os
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

from onebadmemory import notes, why

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE_JS = os.path.join(ROOT, "onebadmemory", "page", "page.js")
NODE = shutil.which("node")


def weak(text):
    return {"answer": text, "logprobs": None}


class WhyWeakVerdictTest(unittest.TestCase):
    def test_weak_mode_does_not_mark_a_note_when_only_the_words_changed(self):
        # Spec: "a note is clear when the fact of the answer changed".
        # Here the fact (320 euros) is the same in every answer and only the
        # wording changed, so no note is clear. The code compares the whole
        # answer and marks rate.txt as the note that made it say that.
        cards = [
            {"id": "printer.txt", "name": "printer.txt", "text": "The printer is out of ink."},
            {"id": "rate.txt", "name": "rate.txt", "text": "My day rate at Quernby Bakery is 320 euros."},
        ]
        question = "What is my day rate at Quernby Bakery?"
        first = weak("320 euros")
        replies = [weak("It is 320 euros"), weak("320 euros"), weak("320 euros")]

        def ask(rest):
            return replies.pop(0)

        events = []
        final = why.run(cards, question, first, ask, events.append)
        self.assertIs(events[0]["clear"], False,
                      "rate.txt is marked clear although the fact did not change")
        self.assertEqual(final["verdict"], "not_notes",
                         "the page would say This note made it say that about rate.txt")


class PageTest(unittest.TestCase):
    PREAMBLE = r'''
"use strict";
const fs = require("fs");
const vm = require("vm");

function makeEl(name) {
  const found = {};
  return {
    name: name || "", className: "", textContent: "", hidden: false, title: "",
    disabled: false, value: "", type: "", dataset: {},
    append() {}, replaceChildren() {}, addEventListener() {}, focus() {},
    querySelector(sel) { if (!found[sel]) found[sel] = makeEl(sel); return found[sel]; },
    querySelectorAll() { return []; },
    classList: { add() {}, remove() {} },
  };
}

const elements = {};
const cards = [];
const timers = [];
const fetchLog = [];
let fetchImpl = () => new Promise(() => {});
const failures = [];

function byId(id) { return elements[id] || (elements[id] = makeEl(id)); }
function check(name, ok, detail) { if (!ok) failures.push(name + " | " + detail); }
function makeCard(id) {
  const card = makeEl();
  card.dataset = {id: id, state: "done"};
  cards.push(card);
  return card;
}
function report() {
  if (failures.length) { console.log(failures.join("\n")); process.exit(1); }
  console.log("PASS");
}
function fail(e) { console.log(String((e && e.stack) || e)); process.exit(1); }

const sandbox = {
  document: {
    body: { dataset: { demo: "0" } },
    getElementById: byId,
    createElement: () => makeEl(),
    querySelectorAll(sel) { return sel === "#cards .card" ? cards.slice() : []; },
  },
  window: { matchMedia: () => ({ matches: true }) },
  setTimeout: (fn) => { timers.push(fn); return timers.length; },
  clearTimeout: () => {},
  fetch: (url, opts) => { fetchLog.push(url); return fetchImpl(url, opts); },
  console: console,
};
const source = fs.readFileSync(process.argv[2], "utf8")
  + "\n;globalThis.__page = {showVerdict, showModel, refresh, showResult, showAfterPull, pullNotes, putBack};";
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
'''

    def run_page(self, body):
        if not NODE:
            self.skipTest("node is needed for the page tests")
        with tempfile.TemporaryDirectory() as tmp:
            script = os.path.join(tmp, "page_test.js")
            with open(script, "w", encoding="utf-8") as f:
                f.write(self.PREAMBLE + "(async () => {\n" + body + "\n})().then(report, fail);\n")
            done = subprocess.run([NODE, script, PAGE_JS], capture_output=True, text=True, timeout=30)
        out = (done.stdout + done.stderr).strip()
        self.assertEqual(done.returncode, 0, out)
        self.assertIn("PASS", out)

    def test_several_shows_the_sentence_of_the_spec(self):
        # Spec: several -> "The answer needs more than one note." They are
        # marked. The code hides the verdict line for several and puts
        # "This note made it say that." on every clear card instead.
        self.run_page(r'''
makeCard("a.txt");
makeCard("b.txt");
sandbox.__page.showVerdict({verdict: "several", notes: ["a.txt", "b.txt"], weak: false});
const verdict = byId("verdict");
check("several shows the sentence of the spec",
      verdict.hidden === false && verdict.textContent === "The answer needs more than one note.",
      "the verdict line is " + (verdict.hidden ? "hidden" : "shown")
      + " and says " + JSON.stringify(verdict.textContent));
check("no card of several says the sentence of one",
      cards.every(c => c.querySelector(".card-label").textContent !== "This note made it say that. Is it out of date?"),
      "each clear card says " + JSON.stringify(cards[0].querySelector(".card-label").textContent));
''')

    def test_second_click_on_pull_it_out_sends_no_second_move(self):
        # pullNotes sets asking only after the pull request comes back, so a
        # double click sends two moves. The second one gets 409 "This note
        # changed. Ask again." and that untrue line appears next to the new
        # answer.
        self.run_page(r'''
sandbox.__page.showResult(
    {ask: 1, answer: "320 euros",
     notes: [{id: "a.txt", name: "a.txt", text: "My day rate at Quernby Bakery is 320 euros.", cut: false}]},
    "What is my day rate at Quernby Bakery?");
fetchImpl = (url) => url === "/api/pull"
    ? Promise.resolve({ok: true, json: async () => ({pulled: [{id: "pulled-out/a.txt", name: "a.txt"}]})})
    : new Promise(() => {});
sandbox.__page.pullNotes(["a.txt"]);
sandbox.__page.pullNotes(["a.txt"]);
await Promise.resolve(null);
await Promise.resolve(null);
const count = fetchLog.filter(u => u === "/api/pull").length;
check("a second click on Pull it out sends no second move",
      count === 1,
      "the page sent " + count + " pull requests, so the second one answers "
      + "This note changed. Ask again. next to the new answer");
''')

    def test_second_click_on_put_it_back_sends_no_second_move(self):
        self.run_page(r'''
sandbox.__page.showAfterPull(
    "What is my day rate at Quernby Bakery?", "320 euros",
    {ask: 2, answer: "380 euros",
     notes: [{id: "quernby-new-rate.md", name: "quernby-new-rate.md",
              text: "From January my day rate at Quernby Bakery is 380 euros.", cut: false}]},
    [{id: "pulled-out/quernby-old-rate.txt", name: "quernby-old-rate.txt"}]);
fetchImpl = (url) => url === "/api/back"
    ? Promise.resolve({ok: true, json: async () => ({notes: [{id: "quernby-old-rate.txt", name: "quernby-old-rate.txt"}]})})
    : new Promise(() => {});
sandbox.__page.putBack();
sandbox.__page.putBack();
await Promise.resolve(null);
await Promise.resolve(null);
const count = fetchLog.filter(u => u === "/api/back").length;
check("a second click on Put it back sends no second move",
      count === 1,
      "the page sent " + count + " back requests, so the second one is refused");
''')

    def test_one_failed_state_load_stops_the_page_waiting_for_the_ai(self):
        # refresh clears pollTimer at the top and returns on an error without
        # setting a new wait. While the model is starting the buttons stay
        # off and the status stays frozen until the page is reloaded.
        self.run_page(r'''
sandbox.__page.showModel({state: "starting", line: "loading model"});
if (timers.length !== 1) check("the starting status sets the 1-second wait", false, "timers: " + timers.length);
const poll = timers.pop();
fetchImpl = () => Promise.reject(new Error("one failed load of the state"));
await poll();
check("the page keeps waiting for the AI after one failed load of the state",
      timers.length >= 1,
      "no new wait was set: The AI is starting stays on the page and Ask stays off until reload");
''')


class PullTwiceTest(unittest.TestCase):
    def test_pulling_the_same_note_again_says_it_changed(self):
        # What the second request of a double click gets back. Nothing
        # changed: the note was moved by the first click.
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        path = os.path.join(folder, "rate.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("the old rate")
        original = {"rate.txt": "the old rate"}
        notes.pull_out(folder, ["rate.txt"], original)
        with self.assertRaises(notes.NotesError) as caught:
            notes.pull_out(folder, ["rate.txt"], original)
        self.assertEqual(caught.exception.message, "This note changed. Ask again.")


class PutBackOverwriteTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)

    def test_put_back_writes_over_a_file_saved_in_the_gap(self):
        # Spec: "It never writes over a file." put_back checks that the name
        # is free and later calls os.rename, which writes over a file that
        # lands in that gap.
        path = os.path.join(self.folder, "rate.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("the old rate")
        notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": "the old rate"})
        real_rename = os.rename

        def rename_with_a_late_save(src, dst):
            if os.path.basename(dst) == "rate.txt":
                with open(dst, "w", encoding="utf-8") as f:
                    f.write("the new rate, saved while the page was open")
            real_rename(src, dst)

        with mock.patch("onebadmemory.notes.os.rename", side_effect=rename_with_a_late_save):
            notes.put_back(self.folder, ["pulled-out/rate.txt"])
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "the new rate, saved while the page was open",
                             "put_back wrote the old note over the file that appeared in the gap")
