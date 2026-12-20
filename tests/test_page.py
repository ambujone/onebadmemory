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
    disabled: false, value: "", type: "", dataset: {}, children: [], style: {},
    append(...items) { this.children.push(...items); },
    replaceChildren(...items) { this.children = items.slice(); },
    addEventListener() {}, focus() {},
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
  card.querySelector(".card-label").hidden = true;
  card.querySelector(".card-pull").hidden = true;
  card.querySelector(".only").hidden = true;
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
  TextEncoder: TextEncoder,
  TextDecoder: TextDecoder,
  fetch: (url, opts) => { fetchLog.push(url); return fetchImpl(url, opts); },
  console: console,
};
const source = fs.readFileSync(process.argv[2], "utf8")
  + "\n;globalThis.__page = {showVerdict, showModel, refresh, showResult, showAfterPull, pullNotes, putBack, putBackOne, runWhy, threadStrength, threadPoints, strokeThread, threadLanes};";
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
'''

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

    def test_server_error_text_is_shown_as_text(self):
        self.run_page(SHOW_RESULT + r'''
sandbox.__page.showResult(
    {ask: 0, answer: "The AI did not answer: <b>bad</b> & more", notes: []}, "q");
const answer = byId("answer");
check("the server error text is shown as text",
      answer.textContent === "The AI did not answer: <b>bad</b> & more",
      "the answer line says " + JSON.stringify(answer.textContent));
check("the server error text is shown as a message",
      answer.className === "answer message", "the answer class is " + answer.className);
''')

    def test_only_lines_show_on_their_cards_and_the_verdict_marks_the_red_one(self):
        self.run_page(r'''
await sandbox.__page.refresh();
const a = makeCard("a.txt");
const b = makeCard("b.txt");
sandbox.__page.showResult(
    {ask: 1, answer: "320 euros",
     notes: [{id: "a.txt", name: "a.txt", text: "old rate", cut: false},
             {id: "b.txt", name: "b.txt", text: "cake boxes", cut: false}]},
    "What is my day rate at Quernby Bakery?");
const lines = [
  JSON.stringify({without: ["b.txt"], answer: "320 euros", drop: 0.1, clear: false}),
  JSON.stringify({without: ["a.txt"], answer: "380 euros", drop: 20, clear: true}),
  JSON.stringify({only: ["a.txt"], answer: "320 euros", same: true}),
];
let release;
const gate = new Promise(r => { release = r; });
let index = 0;
let verdictSent = false;
const encoder = new TextEncoder();
const reader = {
  read: async () => {
    if (index < lines.length) {
      return {done: false, value: encoder.encode(lines[index++] + "\n")};
    }
    if (!verdictSent) {
      await gate;
      verdictSent = true;
      return {done: false, value: encoder.encode(
          JSON.stringify({verdict: "one", notes: ["a.txt"], weak: false}) + "\n")};
    }
    return {done: true};
  },
};
fetchImpl = (url) => url === "/api/why"
    ? Promise.resolve({ok: true, body: {getReader: () => reader}})
    : parked();
const running = sandbox.__page.runWhy();
await new Promise(done => setTimeout(done, 20));
const onlyA = a.querySelector(".only");
check("the card says what it says with only this note",
      onlyA.hidden === false
      && onlyA.children.some(child => child.textContent === "320 euros"),
      "the only line is hidden or has no answer");
const onlyB = b.querySelector(".only");
check("the other card has no only line yet", onlyB.hidden === true, "it is shown early");
check("no card looks like the final answer while the test runs",
      a.querySelector(".card-label").hidden === true
      && b.querySelector(".card-label").hidden === true
      && a.querySelector(".card-pull").hidden === true
      && b.querySelector(".card-pull").hidden === true,
      "a card is marked before the verdict");
release();
await running;
check("the verdict marks the red card",
      a.querySelector(".card-label").hidden === false
      && a.querySelector(".card-label").textContent === "This note made it say that. Is it out of date?",
      "the red label says " + JSON.stringify(a.querySelector(".card-label").textContent));
check("the other card stays unmarked", b.querySelector(".card-label").hidden === true,
      "the other card is marked");
''')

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

    def test_long_note_card_shows_the_part_with_marks_and_a_sentence(self):
        self.run_page(r'''
await sandbox.__page.refresh();
sandbox.__page.showResult(
    {ask: 1, answer: "720 euros",
     notes: [{id: "a.txt", name: "a.txt", text: "Rates and billing\nThe oak table costs 720 euros.",
              cut: true, before: true, after: true}]},
    "How much does an oak table cost?");
const card = byId("cards").children[0];
const text = card.children.find(c => c.className === "card-text");
const cut = card.children.find(c => c.className === "card-cut");
check("the card text has ... before and after",
      text.textContent === "...\nRates and billing\nThe oak table costs 720 euros.\n...",
      "the card text is " + JSON.stringify(text.textContent));
check("the card says the AI read only this part",
      cut.textContent === "The AI read only this part of the note.",
      "the card cut line is " + JSON.stringify(cut.textContent));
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

    def test_several_shows_the_sentence_of_the_spec_and_marks_each_card(self):
        self.run_page(r'''
await sandbox.__page.refresh();
makeCard("a.txt");
makeCard("b.txt");
sandbox.__page.showVerdict({verdict: "several", notes: ["b.txt", "a.txt"], weak: false});
const verdict = byId("verdict");
check("several shows the sentence of the spec",
      verdict.hidden === false && verdict.textContent === "The answer needs more than one note.",
      "the verdict line is " + (verdict.hidden ? "hidden" : "shown")
      + " and says " + JSON.stringify(verdict.textContent));
for (const card of cards) {
  const label = card.querySelector(".card-label");
  check("the card says the answer needs this note",
        label.hidden === false && label.textContent === "The answer needs this note.",
        "the label says " + JSON.stringify(label.textContent));
  check("the card has its own Pull it out",
        card.querySelector(".card-pull").hidden === false, "the button is hidden");
}
check("the marked cards come first in the order of the largest drop",
      byId("cards").children.map(c => c.dataset.id).join(",") === "b.txt,a.txt",
      "the cards are in the order " + byId("cards").children.map(c => c.dataset.id).join(","));
''')

    def test_one_keeps_the_question_about_out_of_date(self):
        self.run_page(r'''
await sandbox.__page.refresh();
makeCard("a.txt");
makeCard("b.txt");
sandbox.__page.showVerdict({verdict: "one", notes: ["b.txt"], weak: false});
const verdict = byId("verdict");
check("one keeps the verdict line hidden", verdict.hidden === true,
      "the verdict line is shown and says " + JSON.stringify(verdict.textContent));
const label = cards[1].querySelector(".card-label");
check("the one card asks if it is out of date",
      label.hidden === false && label.textContent === "This note made it say that. Is it out of date?",
      "the label says " + JSON.stringify(label.textContent));
''')

    def test_a_drop_becomes_a_brightness(self):
        self.run_page(r'''
const s = sandbox.__page.threadStrength;
check("a drop of zero or less is almost dark",
      s(0, false, false) > 0 && s(0, false, false) <= 0.15
      && s(-5, false, false) === s(0, false, false),
      "drop 0 gives " + s(0, false, false) + " and drop -5 gives " + s(-5, false, false));
check("LIMIT and above is full",
      s(12, false, false) === 1 && s(40, false, false) === 1,
      "drop 12 gives " + s(12, false, false) + " and drop 40 gives " + s(40, false, false));
check("a bigger drop below LIMIT is brighter",
      s(0, false, false) < s(6, false, false) && s(6, false, false) < s(11, false, false)
      && s(11, false, false) < 1,
      "drops 0, 6 and 11 give " + [0, 6, 11].map(d => s(d, false, false)).join(", "));
check("without numbers every unmarked thread stays the same",
      s(null, true, false) === s(0, true, false) && s(null, true, false) === s(40, true, false),
      "weak mode gives different brightness");
check("a marked note is full",
      s(0, false, true) === 1 && s(null, true, true) === 1,
      "a marked note is not full");
''')

    def test_a_torn_thread_keeps_to_its_own_path(self):
        self.run_page(r'''
const points = sandbox.__page.threadPoints(16, 100, 48, 300, true, 8, 0);
check("the narrow thread stays left of all text above the card",
      points.every(p => p.y < 300 - 8 ? p.x <= 16 : true),
      "a point sits over text: " + JSON.stringify(points.filter(p => p.y < 292 && p.x > 16)));
const wide = sandbox.__page.threadPoints(560, 100, 700, 400, false, 0, 520);
const drawn = [];
const ctx = {moveTo: (x, y) => drawn.push({x: x, y: y}),
             lineTo: (x, y) => drawn.push({x: x, y: y})};
sandbox.__page.strokeThread(ctx, wide, 1);
check("the tear starts as nothing at the card",
      drawn.length === 1 && drawn[0].x === wide[wide.length - 1].x,
      "the first frame draws " + drawn.length + " points");
drawn.length = 0;
sandbox.__page.strokeThread(ctx, wide, 0.5);
const start = Math.round(0.5 * (wide.length - 1));
check("the torn thread follows its normal path",
      drawn.length === wide.length - start
      && drawn[0].x === wide[start].x && drawn[0].y === wide[start].y
      && drawn[drawn.length - 1].x === wide[wide.length - 1].x,
      "the torn thread leaves its own path");
drawn.length = 0;
sandbox.__page.strokeThread(ctx, wide, 0);
check("with the note back the whole path is drawn",
      drawn.length === wide.length && drawn[0].x === wide[0].x,
      "the full path is " + drawn.length + " points of " + wide.length);
''')

    def test_each_wide_thread_gets_its_own_lane(self):
        self.run_page(r'''
const lanes = sandbox.__page.threadLanes(504, 936, 3, 2, 1440);
const all = lanes.left.concat(lanes.right);
check("five threads have five different lanes",
      new Set(all).size === 5, "lanes: " + JSON.stringify(all));
check("the lanes stay outside the middle text",
      lanes.left.every(x => x < 504) && lanes.right.every(x => x > 936),
      "lanes: " + JSON.stringify(lanes));
check("the lanes spread outward",
      lanes.left[0] > lanes.left[1] && lanes.left[1] > lanes.left[2]
      && lanes.right[0] < lanes.right[1],
      "lanes: " + JSON.stringify(lanes));
''')

    def test_the_thread_hint_comes_only_after_the_test(self):
        self.run_page(r'''
await sandbox.__page.refresh();
makeCard("a.txt");
makeCard("b.txt");
sandbox.__page.showResult(
    {ask: 1, answer: "320 euros",
     notes: [{id: "a.txt", name: "a.txt", text: "one", cut: false},
             {id: "b.txt", name: "b.txt", text: "two", cut: false}]},
    "q");
check("the hint is hidden before the test",
      byId("thread-hint").hidden === true, "shown before the test");
check("the card count is on the list for the wide columns",
      byId("cards").dataset.count === "2", "count is " + byId("cards").dataset.count);
sandbox.__page.showVerdict({verdict: "unclear", notes: [], weak: false});
check("the hint comes after the test",
      byId("thread-hint").hidden === false, "hidden after the test");
sandbox.__page.showVerdict({verdict: "unknown", notes: [], weak: false});
check("the hint stays hidden when no test ran",
      byId("thread-hint").hidden === true, "shown without a test");
''')

    def test_the_page_keeps_asking_for_the_state_after_a_failed_load(self):
        self.run_page(r'''
await sandbox.__page.refresh();
sandbox.__page.showModel({state: "starting", line: "loading model"});
check("the starting status sets the 1-second wait",
      timers.length === 1 && timers[0].ms === 1000,
      "timers: " + JSON.stringify(timers.map(t => t.ms)));
fetchImpl = () => Promise.reject(new Error("one failed load of the state"));
await timers.pop().fn();
check("the error is shown", byId("error").hidden === false, "the error line is hidden");
const retry = timers.pop();
check("the page asks for the state again after 2 seconds",
      retry !== undefined && retry.ms === 2000,
      "no new wait was set, timers: " + JSON.stringify(timers.map(t => t.ms)));
if (retry) {
  fetchImpl = (url) => url === "/api/state"
      ? Promise.resolve({ok: true, json: async () => ({
          folder: "/notes", notes: [], pulled: [], skipped: [],
          model: {name: "Qwen/Qwen3-1.7B", state: "ready", line: ""}})})
      : parked();
  await retry.fn();
  check("the error goes away when the state loads", byId("error").hidden === true,
        "the error line still says " + JSON.stringify(byId("error").textContent));
  check("the AI status goes away when the model is ready", byId("ai-status").hidden === true,
        "the AI status is still on the page");
  check("no wait is set when the model is ready", timers.length === 0,
        "timers: " + JSON.stringify(timers.map(t => t.ms)));
}
''')
