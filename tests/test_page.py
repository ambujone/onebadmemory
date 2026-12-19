"""The page script, run in node with a small stand-in for the document."""

import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE_JS = os.path.join(ROOT, "onebadmemory", "page", "page.js")
NODE = shutil.which("node")
SKIP = "node is needed to run the page script in tests/test_page.py"

HARNESS = r'''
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
let fetchImpl = (url) => url === "/api/state"
  ? Promise.resolve({ok: true, json: async () => ({
      folder: "/notes", notes: [], pulled: [], skipped: [],
      model: {name: "Qwen/Qwen3-1.7B", state: "ready", line: ""}})})
  : new Promise(() => {});
const failures = [];

function byId(id) { return elements[id] || (elements[id] = makeEl(id)); }
function check(name, ok, detail) { if (!ok) failures.push(name + " | " + detail); }
function parked() { return new Promise(() => {}); }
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
  setTimeout: (fn, ms) => { timers.push({fn: fn, ms: ms}); return timers.length; },
  clearTimeout: () => {},
  fetch: (url, opts) => { fetchLog.push(url); return fetchImpl(url, opts); },
  console: console,
};
const source = fs.readFileSync(process.argv[2], "utf8")
  + "\n;globalThis.__page = {showVerdict, showModel, refresh, showResult, showAfterPull, pullNotes, putBack, putBackOne, runWhy};";
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
'''

QUESTION = "What is my day rate at Quernby Bakery?"

SHOW_RESULT = r'''
await sandbox.__page.refresh();
sandbox.__page.showResult(
    {ask: 1, answer: "320 euros",
     notes: [{id: "a.txt", name: "a.txt", text: "My day rate at Quernby Bakery is 320 euros.", cut: false}]},
    "What is my day rate at Quernby Bakery?");
'''

SHOW_AFTER_PULL = r'''
await sandbox.__page.refresh();
sandbox.__page.showAfterPull(
    "What is my day rate at Quernby Bakery?", "320 euros",
    {ask: 2, answer: "380 euros",
     notes: [{id: "quernby-new-rate.md", name: "quernby-new-rate.md",
              text: "From January my day rate at Quernby Bakery is 380 euros.", cut: false}]},
    [{id: "pulled-out/quernby-old-rate.txt", name: "quernby-old-rate.txt"}]);
'''


@unittest.skipUnless(NODE, SKIP)
class PageTest(unittest.TestCase):
    def run_page(self, body):
        with tempfile.TemporaryDirectory() as tmp:
            script = os.path.join(tmp, "page_test.js")
            with open(script, "w", encoding="utf-8") as f:
                f.write(HARNESS + "(async () => {\n" + body + "\n})().then(report, fail);\n")
            done = subprocess.run([NODE, script, PAGE_JS], capture_output=True, text=True, timeout=30)
        out = (done.stdout + done.stderr).strip()
        self.assertEqual(done.returncode, 0, out)
        self.assertIn("PASS", out)

    def test_second_click_on_pull_it_out_sends_no_second_move(self):
        self.run_page(SHOW_RESULT + r'''
fetchImpl = (url) => url === "/api/pull"
    ? Promise.resolve({ok: true, json: async () => ({pulled: [{id: "pulled-out/a.txt", name: "a.txt"}]})})
    : parked();
sandbox.__page.pullNotes(["a.txt"]);
sandbox.__page.pullNotes(["a.txt"]);
await Promise.resolve(null);
await Promise.resolve(null);
const count = fetchLog.filter(u => u === "/api/pull").length;
check("a second click on Pull it out sends no second move", count === 1,
      "the page sent " + count + " pull requests, so the second one answers This note changed. Ask again.");
''')

    def test_second_click_on_put_it_back_sends_no_second_move(self):
        self.run_page(SHOW_AFTER_PULL + r'''
fetchImpl = (url) => url === "/api/back"
    ? Promise.resolve({ok: true, json: async () => ({notes: [{id: "quernby-old-rate.txt", name: "quernby-old-rate.txt"}]})})
    : parked();
sandbox.__page.putBack();
sandbox.__page.putBack();
await Promise.resolve(null);
await Promise.resolve(null);
const count = fetchLog.filter(u => u === "/api/back").length;
check("a second click on Put it back sends no second move", count === 1,
      "the page sent " + count + " back requests, so the second one is refused");
''')

    def test_second_click_on_a_pulled_out_note_sends_no_second_move(self):
        self.run_page(SHOW_AFTER_PULL + r'''
fetchImpl = (url) => url === "/api/back"
    ? Promise.resolve({ok: true, json: async () => ({notes: [{id: "quernby-old-rate.txt", name: "quernby-old-rate.txt"}]})})
    : parked();
sandbox.__page.putBackOne("pulled-out/quernby-old-rate.txt");
sandbox.__page.putBackOne("pulled-out/quernby-old-rate.txt");
await Promise.resolve(null);
await Promise.resolve(null);
const count = fetchLog.filter(u => u === "/api/back").length;
check("a second click on a pulled out note sends no second move", count === 1,
      "the page sent " + count + " back requests, so the second one is refused");
''')

    def test_why_is_off_while_a_pull_is_out(self):
        self.run_page(SHOW_RESULT + r'''
fetchImpl = () => parked();
sandbox.__page.pullNotes(["a.txt"]);
await Promise.resolve(null);
check("Why did it say that? is off while the pull is out",
      byId("why").disabled === true, "the button is still on");
sandbox.__page.runWhy();
await Promise.resolve(null);
check("no test starts while the pull is out",
      fetchLog.filter(u => u === "/api/why").length === 0, "a test started");
''')

    def test_failed_pull_shows_the_error_and_clears_the_busy_flag(self):
        self.run_page(SHOW_RESULT + r'''
fetchImpl = (url) => url === "/api/pull"
    ? Promise.resolve({ok: false, json: async () => ({error: "This note changed. Ask again."})})
    : parked();
await sandbox.__page.pullNotes(["a.txt"]);
check("the error is shown",
      byId("error").hidden === false && byId("error").textContent === "This note changed. Ask again.",
      "the error line says " + JSON.stringify(byId("error").textContent));
check("the busy flag is cleared after a failed pull",
      byId("why").disabled === false, "Why did it say that? stays off after the error");
''')

    def test_failed_put_back_shows_the_error_and_clears_the_busy_flag(self):
        self.run_page(SHOW_AFTER_PULL + r'''
fetchImpl = (url) => url === "/api/back"
    ? Promise.resolve({ok: false, json: async () => ({error: "A note with that name is already in the folder."})})
    : parked();
await sandbox.__page.putBack();
check("the error is shown",
      byId("error").hidden === false && byId("error").textContent === "A note with that name is already in the folder.",
      "the error line says " + JSON.stringify(byId("error").textContent));
check("the busy flag is cleared after a failed put back",
      byId("why").disabled === false, "the page stays busy after the error");
''')

    def test_why_clears_its_busy_flag_when_the_test_errors(self):
        self.run_page(SHOW_RESULT + r'''
fetchImpl = () => Promise.reject(new Error("no connection"));
await sandbox.__page.runWhy();
check("the error is shown",
      byId("error").hidden === false && byId("error").textContent === "The test did not go through. Ask again.",
      "the error line says " + JSON.stringify(byId("error").textContent));
check("the busy flag is cleared after a failed test",
      byId("why").disabled === false, "Why did it say that? stays off after the error");
''')
