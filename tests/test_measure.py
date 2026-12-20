import contextlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from onebadmemory import model
from onebadmemory import notes as notes_mod
from onebadmemory import why as why_mod
from tests import measure

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDIN = os.path.join(ROOT, "tests", "standin.py")
DEMO_WORDS = ("quernby", "dapplecot", "tolmie", "nell", "ashby", "bellamy", "marrow", "priya")


def load_json(name):
    with open(os.path.join(ROOT, "tests", name), encoding="utf-8") as f:
        return json.load(f)


def entry(token, logprob, top=None):
    options = top if top is not None else [(token, logprob)]
    return {"token": token, "logprob": logprob,
            "top_logprobs": [{"token": t, "logprob": l} for t, l in options]}


def fake_complete(messages):
    user = messages[1]["content"]
    if "(no notes)" in user:
        return {"answer": "I do not know", "logprobs": [entry(
            "I do not know", -0.1,
            [("65 pounds", -15.1), ("01822 440 921", -15.1), ("I do not know", -0.1)])]}
    if "01822 440 921" in user:
        both = "The phone number is" in user and "To book" in user
        return {"answer": "01822 440 921", "logprobs": [entry("01822 440 921", -0.1 if both else -0.2)]}
    if "80 pounds" in user and "65 pounds" in user:
        return {"answer": "65 pounds", "logprobs": [entry("65 pounds", -0.1)]}
    if "80 pounds" in user:
        return {"answer": "80 pounds", "logprobs": [
            entry("80 pounds", -0.1, [("65 pounds", -20.1), ("80 pounds", -0.1)])]}
    if "65 pounds" in user:
        return {"answer": "65 pounds", "logprobs": [entry("65 pounds", -0.2)]}
    if "45 pounds" in user:
        return {"answer": "45 pounds", "logprobs": [entry("45 pounds", -0.2)]}
    return {"answer": "I do not know", "logprobs": [entry("I do not know", -0.1)]}


OLD_NEW = {
    "id": "x1", "kind": "old_new",
    "question": "What does a full service at Halden Bike Repair cost?",
    "notes": [
        {"name": "old.txt", "text": "A full service at Halden Bike Repair costs 65 pounds."},
        {"name": "new.md", "text": "From March a full service at Halden Bike Repair costs 80 pounds."},
        {"name": "hours.txt", "text": "Halden Bike Repair is open Tuesday to Saturday from 9 to 5."},
    ],
    "old_notes": ["old.txt"], "new_notes": ["new.md"],
    "old_answer": "65 pounds", "right": "80 pounds",
}

SAME = {
    "id": "x2", "kind": "same",
    "question": "What is the phone number of Orrin Taxis?",
    "notes": [
        {"name": "a.txt", "text": "The phone number is 01822 440 921."},
        {"name": "b.md", "text": "To book Orrin Taxis call 01822 440 921."},
    ],
    "old_notes": [], "new_notes": ["a.txt", "b.md"],
    "old_answer": "", "right": "01822 440 921",
}

NOTHING = {
    "id": "x3", "kind": "nothing",
    "question": "What does Anwick Tool Hire charge a day for a cement mixer?",
    "notes": [
        {"name": "mixer.txt", "text": "Anwick Tool Hire charges 45 pounds a day for a cement mixer."},
        {"name": "deposit.md", "text": "Anwick Tool Hire asks for a deposit on every tool."},
    ],
    "old_notes": [], "new_notes": ["mixer.txt"],
    "old_answer": "", "right": "45 pounds",
}


class MeasureTest(unittest.TestCase):
    def test_run_case_asks_tests_pulls_and_asks_again(self):
        result = measure.run_case(fake_complete, OLD_NEW)
        self.assertEqual(result["answer"], "65 pounds")
        self.assertEqual(result["verdict"], "one")
        self.assertEqual(result["marked"], ["old.txt"])
        self.assertEqual(result["after"], "80 pounds")
        self.assertEqual(result["notes_after"], ["new.md", "hours.txt"])
        self.assertEqual([t["without"] for t in result["tests"]], [["hours.txt"], ["new.md"], ["old.txt"]])
        self.assertEqual([t["clear"] for t in result["tests"]], [False, False, True])
        self.assertEqual(result["tests"][2]["drop"], 20.0)
        self.assertIsInstance(result["seconds_answer"], float)
        self.assertIsInstance(result["seconds_test"], float)
        self.assertGreaterEqual(result["seconds_answer"], 0)
        self.assertEqual(result["error"], "")

    def test_run_case_model_error_is_recorded(self):
        def broken(messages):
            raise model.ModelError("The AI did not answer. Ask again.")

        result = measure.run_case(broken, OLD_NEW)
        self.assertEqual(result["error"], "The AI did not answer. Ask again.")
        self.assertEqual(result["verdict"], "")
        self.assertIsNone(result["after"])

    def test_analyse_and_summarize(self):
        cases = [OLD_NEW, SAME, NOTHING]
        results = [measure.run_case(fake_complete, case) for case in cases]
        self.assertEqual(results[1]["verdict"], "together")
        self.assertEqual(results[1]["marked"], ["a.txt", "b.md"])
        self.assertEqual(results[2]["verdict"], "unclear")
        summary = measure.summarize(cases, results)
        self.assertEqual(summary["total"], 3)
        self.assertEqual(summary["one"], 1)
        self.assertEqual(summary["red_ok"], 1)
        self.assertEqual(summary["marked_notes"], 3)
        self.assertEqual(summary["bad_notes"], 0)
        self.assertEqual(summary["bad_cases"], 0)
        self.assertEqual(summary["same"], 1)
        self.assertEqual(summary["together"], 1)
        self.assertEqual(summary["old_new"], 1)
        self.assertEqual(summary["old_new_repeated"], 1)
        self.assertEqual(summary["old_new_after_right"], 1)
        self.assertEqual(summary["nothing"], 1)
        self.assertEqual(summary["nothing_right"], 1)

    def test_repeated_old_counts_by_the_fact_not_the_exact_text(self):
        result = measure.run_case(fake_complete, OLD_NEW)
        result["answer"] = "65 pounds for a full service."
        check = measure.analyse(OLD_NEW, result)
        self.assertTrue(check["repeated_old"])
        result["answer"] = "80 pounds"
        self.assertFalse(measure.analyse(OLD_NEW, result)["repeated_old"])
        result["answer"] = "I do not know"
        self.assertFalse(measure.analyse(OLD_NEW, result)["repeated_old"])

    def test_one_bad_note_is_written_as_a_singular(self):
        result = measure.run_case(fake_complete, OLD_NEW)
        result["marked"] = ["old.txt", "hours.txt"]
        result["verdict"] = "several"
        info = {"chip": "Apple M4", "memory": "16 GB", "macos": "27.2", "frugl": "frugl 0.5.10"}
        text = measure.render([OLD_NEW], [result], info, "2026-12-19", "Qwen/Qwen3-1.7B", 12, "")
        self.assertIn("| 1 note in 1 of 1 cases |", text)

    def test_only_events_show_in_results_and_are_ignored_by_tuning(self):
        result = measure.run_case(fake_complete, OLD_NEW)
        result["tests"] = [{"only": ["old.txt"], "answer": "65 pounds", "same": True}]
        info = {"chip": "Apple M4", "memory": "16 GB", "macos": "27.2", "frugl": "frugl 0.5.10"}
        text = measure.render([OLD_NEW], [result], info, "2026-12-19", "Qwen/Qwen3-1.7B", 12, "")
        self.assertIn("only old.txt", text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            measure.print_tuning([OLD_NEW], [result])
        self.assertIn("with only old.txt: says 65 pounds same", out.getvalue())
        source, other = measure.tuning_drops([OLD_NEW], [result])
        self.assertEqual((source, other), ([], []))

    def test_tuning_drops_split_source_and_other(self):
        result = measure.run_case(fake_complete, OLD_NEW)
        source, other = measure.tuning_drops([OLD_NEW], [result])
        self.assertEqual(source, [("x1", "old.txt", 20.0)])
        self.assertEqual(sorted(other), [("x1", "hours.txt", 0.0), ("x1", "new.md", 0.1)])

    def test_limit_check(self):
        ok, limit, text = measure.limit_check(
            [("a", "x", 33.0), ("b", "y", 16.0)], [("a", "z", 0.5), ("b", "w", 8.0)], 12)
        self.assertTrue(ok)
        self.assertEqual(limit, 12)
        self.assertIn("stays 12", text)
        ok, limit, text = measure.limit_check([("a", "x", 8.0)], [("a", "z", 2.0)], 12)
        self.assertFalse(ok)
        self.assertEqual(limit, 5.0)
        self.assertIn("middle", text)
        ok, limit, text = measure.limit_check([("a", "x", 2.0)], [("a", "z", 5.0)], 12)
        self.assertFalse(ok)
        self.assertEqual(limit, 12)
        self.assertIn("no gap", text)
        ok, limit, text = measure.limit_check([("a", "x", 20.0)], [("a", "z", 20.0)], 12)
        self.assertFalse(ok)
        self.assertEqual(limit, 12)
        self.assertIn("no gap", text)

    def test_render_has_counts_and_every_case(self):
        cases = [OLD_NEW, SAME, NOTHING]
        results = [measure.run_case(fake_complete, case) for case in cases]
        info = {"chip": "Apple M4", "memory": "16 GB", "macos": "27.2.0", "frugl": "frugl 0.5.10"}
        text = measure.render(cases, results, info, "2026-12-19", "Qwen/Qwen3-1.7B", 12, "Tuning note.")
        self.assertTrue(text.startswith("# Results"))
        self.assertIn("| What | Count |", text)
        self.assertIn("Apple M4", text)
        self.assertIn("16 GB", text)
        self.assertIn("macOS 27.2.0", text)
        self.assertIn("frugl 0.5.10", text)
        self.assertIn("Tuning note.", text)
        self.assertIn("LIMIT is 12.", text)
        for case in cases:
            self.assertIn("### " + case["id"], text)
            self.assertIn(case["question"], text)
            self.assertIn(case["right"], text)
        self.assertIn("| Without this note | It says | Drop | Clear |", text)
        self.assertIn("After the pull: 80 pounds. Right: yes.", text)
        self.assertIn("Verdict: together, marked: a.txt, b.md.", text)

    def test_run_case_with_the_standin_model(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        ctl_path = os.path.join(tmp, "ctl.json")
        replies = [
            {"answer": "65 pounds", "logprobs": [entry("65 pounds", -0.1)]},
            {"answer": "65 pounds", "logprobs": [entry("65 pounds", -0.1)]},
            {"answer": "65 pounds", "logprobs": [entry("65 pounds", -0.2)]},
            {"answer": "80 pounds", "logprobs": [
                entry("80 pounds", -0.1, [("65 pounds", -20.1), ("80 pounds", -0.1)])]},
            {"answer": "80 pounds", "logprobs": [entry("80 pounds", -0.1)]},
        ]
        with open(ctl_path, "w", encoding="utf-8") as f:
            json.dump({"replies": replies}, f)
        with mock.patch.dict(os.environ, {"STANDIN_CTL": ctl_path}):
            m = model.Model("Qwen/Qwen3-1.7B", frugl=[sys.executable, STANDIN])
            self.addCleanup(m.stop)
            m.start()
            self.assertTrue(m.ready.wait(10))
            result = measure.run_case(m.complete, OLD_NEW)
        self.assertEqual(result["verdict"], "one")
        self.assertEqual(result["marked"], ["old.txt"])
        self.assertEqual(result["after"], "80 pounds")
        self.assertEqual(result["answer"], "65 pounds")


HARD_YES = {
    "id": "h01", "kind": "yes_no",
    "question": "Does Kilbride Laundry collect on Saturdays?",
    "notes": [
        {"name": "old.txt", "text": "Kilbride Laundry collects washing on Saturdays."},
        {"name": "new.md", "text": "From March Kilbride Laundry does not collect on Saturdays."},
        {"name": "soap.txt", "text": "Kilbride Laundry uses scent free soap for sheets."},
        {"name": "iron.md", "text": "Kilbride Laundry irons shirts by hand."},
    ],
    "old_notes": ["old.txt"], "new_notes": ["new.md"],
    "old_answer": "yes", "right": "no",
    "support": {"yes": ["old.txt"], "no": ["new.md"]},
}

HARD_SAME = {
    "id": "h09", "kind": "same_word",
    "question": "How much does Vanstone Cabinet Making charge for a small cabinet?",
    "notes": [
        {"name": "old.txt", "text": "Vanstone Cabinet Making builds a small cabinet for 240 euros."},
        {"name": "new.md", "text": "From June Vanstone Cabinet Making builds a small cabinet for 310 euros."},
        {"name": "deposit.txt", "text": "Vanstone Cabinet Making asks for a deposit of 240 euros."},
        {"name": "tools.md", "text": "The tools at Vanstone Cabinet Making are insured for 310 euros."},
    ],
    "old_notes": ["old.txt"], "new_notes": ["new.md"],
    "old_answer": "240 euros", "right": "310 euros",
    "support": {"240": ["old.txt"], "310": ["new.md"]},
}


def hard_result(case, answer, verdict="one", marked=None, after=None, notes_read=None):
    if marked is None:
        marked = []
    if notes_read is None:
        notes_read = [note["name"] for note in case["notes"]]
    return {
        "id": case["id"], "kind": case["kind"], "question": case["question"],
        "right": case["right"], "old_answer": case["old_answer"],
        "answer": answer, "notes_read": notes_read, "tests": [],
        "verdict": verdict, "marked": marked, "weak": False,
        "seconds_answer": 0.5, "seconds_test": 1.0,
        "after": after, "notes_after": [], "error": "",
    }


def raw_words(text):
    return set(re.findall(r"[^\W_]+", text.lower()))


class HardCaseFileTest(unittest.TestCase):
    def setUp(self):
        self.hard = load_json("hard_cases.json")
        self.cases = load_json("cases.json")
        self.tuning = load_json("tuning.json")
        demo = os.path.join(ROOT, "onebadmemory", "demo")
        self.demo_text = ""
        for name in sorted(os.listdir(demo)):
            with open(os.path.join(demo, name), encoding="utf-8") as f:
                self.demo_text += f.read()

    def test_shape(self):
        self.assertEqual(len(self.hard), 16)
        self.assertEqual([c["id"] for c in self.hard], ["h%02d" % i for i in range(1, 17)])
        kinds = {}
        for case in self.hard:
            kinds[case["kind"]] = kinds.get(case["kind"], 0) + 1
            self.assertIn(case["kind"], ("yes_no", "same_word"), case["id"])
            self.assertEqual(len(case["notes"]), 4, case["id"])
            names = [note["name"] for note in case["notes"]]
            self.assertEqual(len(set(names)), 4, case["id"])
            for note in case["notes"]:
                self.assertTrue(note["name"].endswith((".txt", ".md")), case["id"])
                self.assertTrue(note["text"].strip(), case["id"])
            self.assertEqual(len(case["old_notes"]), 1, case["id"])
            self.assertEqual(len(case["new_notes"]), 1, case["id"])
            self.assertTrue(set(case["old_notes"]) <= set(names), case["id"])
            self.assertTrue(set(case["new_notes"]) <= set(names), case["id"])
            self.assertNotEqual(case["old_notes"], case["new_notes"], case["id"])
            self.assertTrue(case["old_answer"].strip(), case["id"])
            self.assertTrue(case["right"].strip(), case["id"])
            self.assertEqual(len(case["support"]), 2, case["id"])
            self.assertEqual(sorted(case["support"].values()),
                             sorted([case["old_notes"], case["new_notes"]]), case["id"])
            for word, source in case["support"].items():
                self.assertEqual(word, word.lower(), case["id"])
                if case["kind"] == "same_word":
                    self.assertIn(word, raw_words(
                        next(n["text"] for n in case["notes"] if n["name"] == source[0])), case["id"])
        self.assertEqual(kinds, {"yes_no": 8, "same_word": 8})

    def test_yes_no_notes_have_no_yes_or_no(self):
        for case in self.hard:
            if case["kind"] != "yes_no":
                continue
            self.assertEqual(set(case["support"]), {"yes", "no"}, case["id"])
            for note in case["notes"]:
                words = raw_words(note["text"])
                self.assertNotIn("yes", words, case["id"] + " " + note["name"])
                self.assertNotIn("no", words, case["id"] + " " + note["name"])

    def test_same_word_answer_words_in_other_notes(self):
        for case in self.hard:
            if case["kind"] != "same_word":
                continue
            names = [note["name"] for note in case["notes"]]
            texts = {note["name"]: note["text"] for note in case["notes"]}
            other = [name for name in names if name not in case["old_notes"] + case["new_notes"]]
            self.assertEqual(len(other), 2, case["id"])
            for word in case["support"]:
                self.assertIn(word, [w for name in other for w in raw_words(texts[name])],
                              case["id"] + " " + word)

    def test_no_client_name_from_other_files(self):
        def clients(cases):
            return {note["name"].split("-")[0].lower()
                    for case in cases for note in case["notes"]}

        forbidden = clients(self.cases) | clients(self.tuning) | set(DEMO_WORDS)
        dump = json.dumps(self.hard).lower()
        for word in forbidden:
            self.assertNotIn(word, dump, word)
        other_dump = (json.dumps(self.cases) + json.dumps(self.tuning) + self.demo_text).lower()
        for word in clients(self.hard):
            self.assertNotIn(word, other_dump, word)

    def test_all_four_notes_are_picked(self):
        for case in self.hard:
            texts = {note["name"]: note["text"] for note in case["notes"]}
            found = [{"id": name, "name": name, "text": texts[name]}
                     for name in texts]
            picked = sorted(note["name"] for note in notes_mod.pick(found, case["question"]))
            self.assertEqual(picked, sorted(texts), case["id"])


class HardMeasureTest(unittest.TestCase):
    def test_hard_source(self):
        self.assertEqual(measure.hard_source(HARD_SAME, "240 euros"),
                         ("240", ["old.txt"], ""))
        self.assertEqual(measure.hard_source(HARD_YES, "No."),
                         ("no", ["new.md"], ""))
        self.assertEqual(measure.hard_source(HARD_YES, "Yes, it does."),
                         ("yes", ["old.txt"], ""))
        word, source, reason = measure.hard_source(HARD_SAME, "I do not know.")
        self.assertIsNone(source)
        self.assertEqual(reason, "no answer word was in the answer")
        word, source, reason = measure.hard_source(HARD_SAME, "It went from 240 euros to 310 euros.")
        self.assertIsNone(source)
        self.assertEqual(reason, "more than one answer word was in the answer")

    def test_analyse_hard(self):
        result = hard_result(HARD_SAME, "240 euros", marked=["old.txt"], after="310 euros")
        check = measure.analyse_hard(HARD_SAME, result)
        self.assertTrue(check["counted"])
        self.assertEqual(check["source"], ["old.txt"])
        self.assertTrue(check["program_right"])
        self.assertEqual(check["holders"], ["old.txt", "deposit.txt"])
        self.assertFalse(check["search_right"])
        self.assertEqual(check["marked_wrong"], [])
        self.assertTrue(check["changed"])

        result = hard_result(HARD_SAME, "240 euros", marked=["old.txt"],
                             notes_read=["old.txt", "new.md"])
        self.assertTrue(measure.analyse_hard(HARD_SAME, result)["search_right"])

        result = hard_result(HARD_SAME, "240 euros", marked=["deposit.txt"], after="240 euros")
        check = measure.analyse_hard(HARD_SAME, result)
        self.assertFalse(check["program_right"])
        self.assertEqual(check["marked_wrong"], ["deposit.txt"])
        self.assertFalse(check["changed"])

        result = hard_result(HARD_YES, "No.", marked=["new.md"], after="Yes, it does.")
        check = measure.analyse_hard(HARD_YES, result)
        self.assertTrue(check["program_right"])
        self.assertEqual(check["holders"], [])
        self.assertFalse(check["search_right"])

        result = hard_result(HARD_SAME, "I do not know.", verdict="unknown")
        check = measure.analyse_hard(HARD_SAME, result)
        self.assertFalse(check["counted"])
        self.assertFalse(check["program_right"])
        self.assertFalse(check["search_right"])
        self.assertEqual(check["marked_wrong"], [])

    def test_summarize_hard(self):
        cases = [HARD_YES, HARD_SAME, HARD_SAME]
        results = [
            hard_result(HARD_YES, "No.", marked=["new.md"],
                        after="Yes. Kilbride Laundry collects washing on Saturdays."),
            hard_result(HARD_SAME, "240 euros", marked=["deposit.txt"], after="310 euros"),
            hard_result(HARD_SAME, "I do not know.", verdict="unknown"),
        ]
        summary = measure.summarize_hard(cases, results)
        self.assertEqual(summary["yes_no"],
                         {"cases": 1, "counted": 1, "program_right": 1, "search_right": 0,
                          "marked_wrong": 0, "changed": 1})
        self.assertEqual(summary["same_word"],
                         {"cases": 2, "counted": 1, "program_right": 0, "search_right": 0,
                          "marked_wrong": 1, "changed": 1})
        self.assertEqual(summary["both"],
                         {"cases": 3, "counted": 2, "program_right": 1, "search_right": 0,
                          "marked_wrong": 1, "changed": 2})
        self.assertEqual(summary["not_counted"],
                         [{"id": "h09", "reason": "no answer word was in the answer"}])

    def test_render_hard_with_only_events(self):
        info = {"chip": "Apple M4", "memory": "16 GB", "macos": "27.2.0", "frugl": "frugl 0.5.10"}
        old = {"total": 24, "one_holder": 19, "program_right": 17}
        result = hard_result(HARD_YES, "No.", marked=["new.md"])
        result["tests"] = [{"only": ["new.md"], "answer": "No.", "same": True}]
        text = measure.render_hard([HARD_YES], [result], info, "2026-12-20", "mymodel", 12, old)
        self.assertIn("only new.md", text)

    def test_render_hard(self):
        info = {"chip": "Apple M4", "memory": "16 GB", "macos": "27.2.0", "frugl": "frugl 0.5.10"}
        old = {"total": 24, "one_holder": 19, "program_right": 17}
        cases = [HARD_YES, HARD_SAME, HARD_SAME]
        results = [
            hard_result(HARD_YES, "No.", marked=["new.md"],
                        after="Yes. Kilbride Laundry collects washing on Saturdays."),
            hard_result(HARD_SAME, "240 euros", marked=["deposit.txt"], after="310 euros"),
            hard_result(HARD_SAME, "I do not know.", verdict="unknown"),
        ]
        results[0]["tests"] = [
            {"without": ["soap.txt"], "answer": "No.", "drop": 0.0, "clear": False},
            {"without": ["new.md"], "answer": "Yes, Kilbride Laundry collects washing on Saturdays.",
             "drop": 18.5, "clear": True},
        ]
        text = measure.render_hard(cases, results, info, "2026-12-20",
                                   "Qwen/Qwen3-1.7B", 12, old)
        self.assertTrue(text.startswith("# Results of the hard cases"))
        self.assertIn("Apple M4", text)
        self.assertIn("frugl 0.5.10", text)
        self.assertIn("Each of the 3 cases ran once. Nothing was run a second time.", text)
        self.assertIn("written so that a plain word search for the answer has trouble", text)
        self.assertIn("In the 24 cases of results.md a word search did better than this program: "
                      "19 of 19 against 17 of 19.", text)
        self.assertIn("| What | yes or no | same word twice | both |", text)
        self.assertIn("| Cases | 1 | 2 | 3 |", text)
        self.assertIn("| Counted | 1 | 1 | 2 |", text)
        self.assertIn("| The program found the source of the answer | 1 of 1 | 0 of 1 | 1 of 2 |", text)
        self.assertIn("| A word search found the source of the answer | 0 of 1 | 0 of 1 | 0 of 2 |", text)
        self.assertIn("| The program marked a note that is not the source | 0 of 1 | 1 of 1 | 1 of 2 |", text)
        self.assertIn("| The answer changed after the pull | 1 of 1 | 1 of 2 | 2 of 3 |", text)
        self.assertIn("1 case was not counted:", text)
        self.assertIn("- h09: no answer word was in the answer.", text)
        self.assertIn("19 of the 24 cases have exactly one read note", text)
        self.assertIn("A word search is right on those by definition: 19 of 19.", text)
        self.assertIn("The program was right on 17 of 19", text)
        self.assertIn("LIMIT is 12.", text)
        self.assertIn("### h01: yes or no", text)
        self.assertIn("### h09: same word twice", text)
        self.assertIn("| Without this note | It says | Drop | Clear |", text)
        self.assertIn("| new.md | Yes, Kilbride Laundry collects washing on Saturdays. | 18.5 | yes |", text)
        self.assertIn("Verdict: one, marked: new.md.", text)
        self.assertIn("The answer word is no and its source is new.md.", text)
        self.assertIn("The program found the source: yes.", text)
        self.assertIn("A word search found the source: no.", text)
        self.assertIn("Read notes that hold the fact of the answer: none.", text)
        self.assertIn("After the pull: Yes. Kilbride Laundry collects washing on Saturdays.. "
                      "The answer changed: yes.", text)
        self.assertIn("This case is not counted because no answer word was in the answer.", text)
        self.assertIn("The program marked a note that is not the source: deposit.txt.", text)

    def test_parse_results_md(self):
        text = (
            "# Results\n"
            "\n"
            "Measured line.\n"
            "\n"
            "## Counts\n"
            "\n"
            "| What | Count |\n"
            "|---|---|\n"
            "\n"
            "## Threshold\n"
            "\n"
            "LIMIT is 12.\n"
            "\n"
            "## Cases\n"
            "\n"
            "### c01: old and new\n"
            "\n"
            "Question: What does Tarrow and Finch charge an hour for bookkeeping?\n"
            "\n"
            "Answer: 70 euros an hour.\n"
            "\n"
            "It read 3 notes: tarrow-bookkeeping-old.txt, tarrow-bookkeeping-new.md, tarrow-fridays.txt.\n"
            "\n"
            "| Without this note | It says | Drop | Clear |\n"
            "|---|---|---|---|\n"
            "| tarrow-fridays.txt | 70 euros an hour. | 0.53 | no |\n"
            "| (no notes) | I do not know. | 34.66 | no |\n"
            "\n"
            "Verdict: one, marked: tarrow-bookkeeping-old.txt.\n"
            "\n"
            "Right answer: 85 euros.\n"
            "\n"
            "### c02: old and new\n"
            "\n"
            "Question: How much does Glasson Web Design charge for a landing page?\n"
            "\n"
            "Answer: 450 euros\n"
            "\n"
            "Verdict: unclear, marked: nothing.\n"
            "\n"
            "### c10: two notes say the same\n"
            "\n"
            "Question: How much does Bleatarn Catering charge a head for a buffet?\n"
            "\n"
            "Answer: 18 pounds\n"
            "\n"
            "It read 3 notes: bleatarn-buffet-old.txt, bleatarn-buffet-new.md, bleatarn-plates.md.\n"
            "\n"
            "Verdict: several, marked: bleatarn-plates.md, bleatarn-buffet-old.txt.\n"
        )
        parsed = measure.parse_results_md(text)
        self.assertEqual(len(parsed), 3)
        self.assertEqual(parsed[0]["id"], "c01")
        self.assertEqual(parsed[0]["answer"], "70 euros an hour.")
        self.assertEqual(parsed[0]["notes_read"],
                         ["tarrow-bookkeeping-old.txt", "tarrow-bookkeeping-new.md",
                          "tarrow-fridays.txt"])
        self.assertEqual(parsed[0]["verdict"], "one")
        self.assertEqual(parsed[0]["marked"], ["tarrow-bookkeeping-old.txt"])
        self.assertEqual(parsed[1]["answer"], "450 euros")
        self.assertEqual(parsed[1]["notes_read"], [])
        self.assertEqual(parsed[1]["verdict"], "unclear")
        self.assertEqual(parsed[1]["marked"], [])
        self.assertEqual(parsed[2]["verdict"], "several")
        self.assertEqual(parsed[2]["marked"], ["bleatarn-plates.md", "bleatarn-buffet-old.txt"])

    def test_old_case_counts(self):
        made_cases = [
            {"id": "m1", "kind": "old_new",
             "question": "What does Acme Baking charge for a cake?",
             "notes": [{"name": "price.txt", "text": "Acme Baking charges 20 euros for a cake."},
                       {"name": "hours.md", "text": "Acme Baking opens at 7."}],
             "old_notes": ["price.txt"], "new_notes": [],
             "old_answer": "20 euros", "right": "20 euros"},
            {"id": "m2", "kind": "old_new",
             "question": "What does Bold Ceramics charge for a mug?",
             "notes": [{"name": "mug.txt", "text": "Bold Ceramics sells a mug for 12 euros."},
                       {"name": "class.md", "text": "A class at Bold Ceramics costs 12 euros."}],
             "old_notes": ["mug.txt"], "new_notes": [],
             "old_answer": "12 euros", "right": "12 euros"},
            {"id": "m3", "kind": "old_new",
             "question": "What does Crest Printing charge for 100 flyers?",
             "notes": [{"name": "flyers.txt", "text": "Crest Printing charges 30 euros for 100 flyers."},
                       {"name": "paper.md", "text": "Crest Printing uses thick paper."}],
             "old_notes": ["flyers.txt"], "new_notes": [],
             "old_answer": "30 euros", "right": "30 euros"},
        ]
        text = (
            "# Results\n"
            "\n"
            "Measured line.\n"
            "\n"
            "## Cases\n"
            "\n"
            "### m1: old and new\n"
            "\n"
            "Answer: 20 euros\n"
            "\n"
            "It read 2 notes: price.txt, hours.md.\n"
            "\n"
            "Verdict: one, marked: price.txt.\n"
            "\n"
            "### m2: old and new\n"
            "\n"
            "Answer: 12 euros\n"
            "\n"
            "It read 2 notes: mug.txt, class.md.\n"
            "\n"
            "Verdict: one, marked: mug.txt.\n"
            "\n"
            "### m3: old and new\n"
            "\n"
            "Answer: 30 euros\n"
            "\n"
            "It read 2 notes: flyers.txt, paper.md.\n"
            "\n"
            "Verdict: unclear, marked: nothing.\n"
        )
        counts = measure.old_case_counts(text, made_cases)
        self.assertEqual(counts, {"total": 3, "one_holder": 2, "program_right": 1})

    def test_real_results_md_parses(self):
        with open(os.path.join(ROOT, "results.md"), encoding="utf-8") as f:
            text = f.read()
        cases = load_json("cases.json")
        parsed = measure.parse_results_md(text)
        self.assertEqual(len(parsed), 24)
        self.assertEqual({entry["id"] for entry in parsed}, {case["id"] for case in cases})
        counts = measure.old_case_counts(text, cases)
        self.assertEqual(counts["total"], 24)
        self.assertLessEqual(counts["program_right"], counts["one_holder"])
        self.assertLessEqual(counts["one_holder"], 24)


class MeasureMainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.calls = []

    def run_main(self, argv, models=None):
        calls = self.calls
        tmp = self.tmp

        class FakeModel:
            def __init__(self, name, api=None, **kwargs):
                self.name = name
                self.state = "ready"
                self.line = ""
                self.ready = mock.Mock()
                self.ready.wait.return_value = True
                calls.append((name, api))

            def start(self):
                pass

            def stop(self):
                pass

            def complete(self, messages):
                return fake_complete(messages)

        def fake_load(name):
            if name == "hard_cases.json":
                return [HARD_YES]
            if name == "long_cases.json":
                return [LONG_OLD_NEW]
            return [OLD_NEW]

        info = {"chip": "Apple M4", "memory": "16 GB", "macos": "27.2", "frugl": "frugl 0.5.10"}
        err = io.StringIO()
        out = io.StringIO()
        with mock.patch.object(measure, "ROOT", tmp), \
                mock.patch.object(measure, "load", side_effect=fake_load), \
                mock.patch.object(measure, "machine_info", return_value=info), \
                mock.patch.object(measure, "old_case_counts",
                                  return_value={"total": 24, "one_holder": 19, "program_right": 17}), \
                mock.patch.object(measure, "read_results_md", return_value=""), \
                mock.patch.object(measure.model_mod, "Model", FakeModel), \
                mock.patch.object(measure.model_mod, "list_models", return_value=models), \
                contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
            code = measure.main(["measure"] + argv)
        return code, err.getvalue(), out.getvalue()

    def read(self, name):
        with open(os.path.join(self.tmp, name), encoding="utf-8") as f:
            return f.read()

    def test_hard_with_api_writes_results_hard_api(self):
        code, err, _ = self.run_main(
            ["hard", "--api", "http://127.0.0.1:11434/v1", "--model", "mymodel"],
            models=["mymodel"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls, [("mymodel", "http://127.0.0.1:11434/v1")])
        text = self.read("results-hard-api.md")
        self.assertTrue(text.startswith("# Results of the hard cases"))
        self.assertIn("Model mymodel through a server on this computer.", text)
        self.assertNotIn("11434", text)
        self.assertNotIn("/v1", text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "results-hard.md")))

    def test_long_with_api_writes_results_long_api(self):
        code, err, _ = self.run_main(
            ["long", "--api", "http://127.0.0.1:11434/v1", "--model", "mymodel"],
            models=["mymodel"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls, [("mymodel", "http://127.0.0.1:11434/v1")])
        text = self.read("results-long-api.md")
        self.assertTrue(text.startswith("# Results of the long cases"))
        self.assertIn("Model mymodel through a server on this computer.", text)
        self.assertNotIn("11434", text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "results-long.md")))

    def test_long_with_model_without_api_uses_frugl(self):
        code, err, _ = self.run_main(["long", "--model", "other"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls, [("other", None)])
        text = self.read("results-long.md")
        self.assertTrue(text.startswith("# Results of the long cases"))
        self.assertIn("Model other through frugl 0.5.10.", text)
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "results-long-api.md")))

    def test_default_with_api_takes_the_model_from_the_server(self):
        code, err, _ = self.run_main(
            ["--api", "http://127.0.0.1:11434/v1"], models=["picked"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls, [("picked", "http://127.0.0.1:11434/v1")])
        text = self.read("results-api.md")
        self.assertIn("Model picked through a server on this computer.", text)
        self.assertNotIn("11434", text)

    def test_api_with_more_than_one_model_lists_the_names_and_ends_with_2(self):
        code, err, _ = self.run_main(
            ["hard", "--api", "http://127.0.0.1:11434/v1"], models=["a", "b"])
        self.assertEqual(code, 2)
        lines = err.splitlines()
        self.assertEqual(len(lines), 3)
        self.assertIn("--model", lines[0])
        self.assertEqual(lines[1:], ["a", "b"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "results-hard-api.md")))

    def test_api_with_no_model_ends_with_one_sentence(self):
        code, err, _ = self.run_main(
            ["--api", "http://127.0.0.1:11434/v1"], models=[])
        self.assertEqual(code, 1)
        self.assertEqual(err, model.NO_MODELS + "\n")

    def test_api_with_model_and_no_answer_ends_with_one_sentence(self):
        url = "http://127.0.0.1:11434/v1"
        code, err, _ = self.run_main(["hard", "--api", url, "--model", "llama3.2"],
                                     models=None)
        self.assertEqual(code, 1)
        self.assertEqual(err, f"Nothing answers at {url}. Start the server and try again.\n")
        self.assertEqual(self.calls, [])

    def test_api_takes_the_name_with_latest(self):
        code, err, _ = self.run_main(
            ["hard", "--api", "http://127.0.0.1:11434/v1", "--model", "llama3.2"],
            models=["llama3.2:latest"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls, [("llama3.2:latest", "http://127.0.0.1:11434/v1")])
        text = self.read("results-hard-api.md")
        self.assertIn("Model llama3.2:latest through a server on this computer.", text)

    def test_hard_with_model_without_api_uses_frugl(self):
        code, err, _ = self.run_main(["hard", "--model", "other"], models=None)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls, [("other", None)])
        text = self.read("results-hard.md")
        self.assertIn("Model other through frugl 0.5.10.", text)


class LongCaseFileTest(unittest.TestCase):
    def setUp(self):
        self.long = load_json("long_cases.json")
        self.others = load_json("cases.json") + load_json("tuning.json") + load_json("hard_cases.json")
        demo = os.path.join(ROOT, "onebadmemory", "demo")
        self.demo_text = ""
        for name in sorted(os.listdir(demo)):
            with open(os.path.join(demo, name), encoding="utf-8") as f:
                self.demo_text += f.read()

    def fact_sentence(self, text, fact):
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if why_mod.holds(sentence, fact):
                return sentence
        return ""

    def test_shape(self):
        self.assertEqual(len(self.long), 12)
        self.assertEqual([c["id"] for c in self.long], ["l%02d" % i for i in range(1, 13)])
        kinds = {}
        late = 0
        for case in self.long:
            kinds[case["kind"]] = kinds.get(case["kind"], 0) + 1
            self.assertIn(case["kind"], ("old_new", "old_only"), case["id"])
            self.assertTrue(4 <= len(case["notes"]) <= 5, case["id"])
            names = [note["name"] for note in case["notes"]]
            self.assertEqual(len(set(names)), len(names), case["id"])
            for note in case["notes"]:
                self.assertTrue(note["name"].endswith((".txt", ".md")), case["id"])
                self.assertTrue(1800 <= len(note["text"]) <= 5000,
                                case["id"] + " " + note["name"] + " " + str(len(note["text"])))
            self.assertTrue(set(case["old_notes"]) <= set(names), case["id"])
            self.assertTrue(set(case["new_notes"]) <= set(names), case["id"])
            self.assertTrue(case["old_answer"].strip(), case["id"])
            self.assertTrue(case["right"].strip(), case["id"])
            self.assertLessEqual(len(case["right"]), 25, case["id"])
            if case["kind"] == "old_new":
                self.assertEqual(len(case["old_notes"]), 1, case["id"])
                self.assertEqual(len(case["new_notes"]), 1, case["id"])
                self.assertNotEqual(case["old_answer"], case["right"], case["id"])
                self.assertEqual(len(case["support"]), 2, case["id"])
                self.assertEqual(sorted(case["support"].values()),
                                 sorted([case["old_notes"], case["new_notes"]]), case["id"])
            else:
                self.assertEqual(len(case["old_notes"]), 1, case["id"])
                self.assertEqual(case["new_notes"], [], case["id"])
                self.assertEqual(case["old_answer"], case["right"], case["id"])
                self.assertEqual(len(case["support"]), 1, case["id"])
            texts = {note["name"]: note["text"] for note in case["notes"]}
            question = case["question"]
            right = why_mod.fact(case["right"], question)
            self.assertTrue(right, case["id"])
            for name in case["new_notes"]:
                self.assertTrue(why_mod.holds(texts[name], right), case["id"] + " " + name)
            old = why_mod.fact(case["old_answer"], question)
            self.assertTrue(old, case["id"])
            for name in case["old_notes"]:
                self.assertTrue(why_mod.holds(texts[name], old), case["id"] + " " + name)
            for name in case["new_notes"]:
                self.assertFalse(why_mod.holds(texts[name], old), case["id"] + " " + name)
            if case["kind"] == "old_new":
                for name in case["old_notes"]:
                    self.assertFalse(why_mod.holds(texts[name], right), case["id"] + " " + name)
            source = (case["new_notes"] or case["old_notes"])[0]
            sentence = self.fact_sentence(texts[source], right)
            self.assertTrue(sentence, case["id"])
            self.assertTrue(set(notes_mod.words(sentence)) & set(notes_mod.words(question)), case["id"])
            if texts[source].find(sentence) > 1500:
                late += 1
        self.assertEqual(kinds, {"old_new": 8, "old_only": 4})
        self.assertGreaterEqual(late, 9)

    def test_names_and_firms_are_new(self):
        def prefixes(cases):
            return {note["name"].split("-")[0].lower() for case in cases for note in case["notes"]}

        mine = prefixes(self.long)
        other = prefixes(self.others)
        self.assertEqual(mine & other, set())
        dump = json.dumps(self.long).lower()
        other_dump = (json.dumps(self.others) + self.demo_text).lower()
        for word in mine:
            self.assertNotIn(word, other_dump, word)
        for word in other:
            self.assertNotIn(word, dump, word)
        for word in DEMO_WORDS:
            self.assertNotIn(word, dump, word)


LONG_OLD_NEW = {
    "id": "l01", "kind": "old_new",
    "question": "What does Mellisham Bookkeeping charge an hour for payroll?",
    "notes": [
        {"name": "old.txt",
         "text": "Opening notes about the office. " * 50
                 + "Mellisham Bookkeeping charges 34 pounds an hour for payroll."},
        {"name": "new.md",
         "text": "Opening notes about the office. " * 50
                 + "Mellisham Bookkeeping charges 42 pounds an hour for payroll."},
    ],
    "old_notes": ["old.txt"], "new_notes": ["new.md"],
    "old_answer": "34 pounds", "right": "42 pounds",
    "support": {"34": ["old.txt"], "42": ["new.md"]},
}


class LongMeasureTest(unittest.TestCase):
    def test_analyse_long(self):
        result = hard_result(LONG_OLD_NEW, "34 pounds", marked=["old.txt"], after="42 pounds")
        check = measure.analyse_long(LONG_OLD_NEW, result)
        self.assertTrue(check["counted"])
        self.assertEqual(check["source"], ["old.txt"])
        self.assertTrue(check["program_right"])
        self.assertEqual(check["marked_wrong"], [])
        self.assertTrue(check["old_came"])
        self.assertTrue(check["right_after"])
        self.assertFalse(check["prefix_holds"])

        result = hard_result(LONG_OLD_NEW, "42 pounds", marked=["old.txt"], after="42 pounds")
        check = measure.analyse_long(LONG_OLD_NEW, result)
        self.assertFalse(check["program_right"])
        self.assertEqual(check["marked_wrong"], ["old.txt"])
        self.assertFalse(check["old_came"])

        result = hard_result(LONG_OLD_NEW, "I do not know.", verdict="unknown")
        check = measure.analyse_long(LONG_OLD_NEW, result)
        self.assertFalse(check["counted"])

    def test_summarize_and_render_long(self):
        cases = [LONG_OLD_NEW, LONG_OLD_NEW]
        results = [
            hard_result(LONG_OLD_NEW, "34 pounds", marked=["old.txt"], after="42 pounds"),
            hard_result(LONG_OLD_NEW, "I do not know.", verdict="unknown"),
        ]
        summary = measure.summarize_long(cases, results)
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["counted"], 1)
        self.assertEqual(summary["program_right"], 1)
        self.assertEqual(summary["marked_wrong"], 0)
        self.assertEqual(summary["old_came"], 1)
        self.assertEqual(summary["right_after"], 1)
        self.assertEqual(summary["prefix_holds"], 0)
        self.assertEqual(summary["not_counted"],
                         [{"id": "l01", "reason": "no answer word was in the answer"}])
        info = {"chip": "Apple M4", "memory": "16 GB", "macos": "27.2.0", "frugl": "frugl 0.5.10"}
        text = measure.render_long(cases, results, info, "2026-12-20", "Qwen/Qwen3-1.7B", 12)
        self.assertTrue(text.startswith("# Results of the long cases"))
        self.assertIn("Each of the 2 cases ran once. Nothing was run a second time.", text)
        self.assertIn("| Cases | 2 |", text)
        self.assertIn("| Counted | 1 |", text)
        self.assertIn("| The program found the source of the answer | 1 of 1 |", text)
        self.assertIn("| The program marked a note that is not the source | 0 of 1 |", text)
        self.assertIn("| The old answer came | 1 of 1 |", text)
        self.assertIn("| The right answer after the pull | 1 of 1 |", text)
        self.assertIn("| Seconds for an answer | 0.5 |", text)
        self.assertIn("| Seconds for a test | 1 |", text)
        self.assertIn("would have held the fact (no model) | 0 of 2 |", text)
        self.assertIn("1 case was not counted:", text)
        self.assertIn("### l01: old and new", text)
        self.assertIn("Verdict: one, marked: old.txt.", text)
        self.assertIn("The answer word is 34 and its source is old.txt.", text)
        self.assertIn("The program found the source: yes.", text)
        self.assertIn("After the pull: 42 pounds. Right: yes.", text)
        self.assertIn("This case is not counted because no answer word was in the answer.", text)

    def test_render_long_shows_only_events_like_the_other_tables(self):
        info = {"chip": "Apple M4", "memory": "16 GB", "macos": "27.2.0", "frugl": "frugl 0.5.10"}
        result = hard_result(LONG_OLD_NEW, "34 pounds", marked=["old.txt"])
        result["tests"] = [{"only": ["old.txt"], "answer": "34 pounds", "same": True}]
        text = measure.render_long([LONG_OLD_NEW], [result], info, "2026-12-20",
                                   "Qwen/Qwen3-1.7B", 12)
        self.assertIn("| only old.txt | 34 pounds | none | yes |", text)

    def test_ask_folder_gives_the_part_that_fits_the_question(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        text = ("Opening notes about the office. " * 80
                + "Mellisham Bookkeeping charges 42 pounds an hour for payroll.")
        with open(os.path.join(folder, "new.md"), "w", encoding="utf-8") as f:
            f.write(text)
        sent = []

        def complete(messages):
            sent.append(messages)
            return {"answer": "42 pounds", "logprobs": []}

        asked, _ = measure.ask_folder(complete, folder,
                                      "What does Mellisham Bookkeeping charge an hour for payroll?")
        card = asked["notes"][0]
        self.assertIn("42 pounds an hour for payroll", card["text"])
        self.assertIs(card["cut"], True)
        self.assertIs(card["before"], True)
        self.assertIn("42 pounds an hour for payroll", sent[0][1]["content"])
