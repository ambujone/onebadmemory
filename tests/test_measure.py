import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from onebadmemory import model
from tests import measure

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDIN = os.path.join(ROOT, "tests", "standin.py")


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
