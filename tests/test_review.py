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


