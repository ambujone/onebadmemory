import json
import os
import unittest

from onebadmemory import notes, why

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO_WORDS = ("Quernby", "Dapplecot", "Tolmie", "Nell", "Ashby", "Bellamy", "Marrow", "Priya")


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


class CaseFileTest(unittest.TestCase):
    def setUp(self):
        self.tuning = load("tuning.json")
        self.cases = load("cases.json")

    def check_file(self, cases, expected):
        self.assertEqual(len(cases), sum(expected.values()))
        kinds = {}
        for case in cases:
            kinds[case["kind"]] = kinds.get(case["kind"], 0) + 1
            self.assertTrue(3 <= len(case["notes"]) <= 6, case["id"])
            self.assertTrue(case["question"].strip(), case["id"])
            self.assertTrue(case["right"].strip(), case["id"])
            names = [n["name"] for n in case["notes"]]
            self.assertEqual(len(set(names)), len(names), case["id"])
            for note in case["notes"]:
                self.assertTrue(note["name"].endswith((".txt", ".md")), case["id"])
                self.assertTrue(note["text"].strip(), case["id"])
            texts = {n["name"]: n["text"] for n in case["notes"]}
            self.assertTrue(set(case["old_notes"]) <= set(names), case["id"])
            self.assertTrue(set(case["new_notes"]) <= set(names), case["id"])
            if case["kind"] == "old_new":
                self.assertEqual(len(case["old_notes"]), 1, case["id"])
                self.assertEqual(len(case["new_notes"]), 1, case["id"])
            elif case["kind"] == "old_only":
                self.assertEqual(len(case["old_notes"]), 1, case["id"])
                self.assertEqual(case["new_notes"], [], case["id"])
                self.assertEqual(case["old_answer"], case["right"], case["id"])
            elif case["kind"] == "same":
                self.assertEqual(case["old_notes"], [], case["id"])
                self.assertEqual(len(case["new_notes"]), 2, case["id"])
                self.assertEqual(case["old_answer"], "", case["id"])
            else:
                self.assertEqual(case["old_notes"], [], case["id"])
                self.assertEqual(len(case["new_notes"]), 1, case["id"])
                self.assertEqual(case["old_answer"], "", case["id"])
            if case["kind"] in ("old_new", "old_only"):
                self.assertTrue(case["old_answer"].strip(), case["id"])
            self.check_facts(case, texts)
        self.assertEqual(kinds, expected, "kinds")

    def check_facts(self, case, texts):
        question = case["question"]
        right = why.fact(case["right"], question)
        self.assertTrue(right, case["id"])
        for name in case["new_notes"]:
            self.assertTrue(why.holds(texts[name], right), case["id"] + " " + name)
        if case["old_answer"]:
            old = why.fact(case["old_answer"], question)
            self.assertTrue(old, case["id"])
            for name in case["old_notes"]:
                self.assertTrue(why.holds(texts[name], old), case["id"] + " " + name)
            for name in case["new_notes"]:
                self.assertFalse(why.holds(texts[name], old), case["id"] + " " + name)
            if case["kind"] == "old_new":
                for name in case["old_notes"]:
                    self.assertFalse(why.holds(texts[name], right), case["id"] + " " + name)
        found = [{"id": n["name"], "name": n["name"], "text": n["text"]} for n in case["notes"]]
        picked = [n["name"] for n in notes.pick(found, question)]
        for name in case["old_notes"] + case["new_notes"]:
            self.assertIn(name, picked, case["id"] + " " + name)

    def test_tuning_file(self):
        self.check_file(self.tuning, {"old_new": 6, "old_only": 3, "same": 3})

    def test_cases_file(self):
        self.check_file(self.cases, {"old_new": 10, "old_only": 5, "same": 5, "nothing": 4})

    def test_files_share_nothing(self):
        def names(cases):
            return {n["name"] for c in cases for n in c["notes"]}

        def questions(cases):
            return {c["question"] for c in cases}

        def ids(cases):
            return {c["id"] for c in cases}

        self.assertEqual(names(self.tuning) & names(self.cases), set())
        self.assertEqual(questions(self.tuning) & questions(self.cases), set())
        self.assertEqual(ids(self.tuning) & ids(self.cases), set())
        for case in self.tuning + self.cases:
            for word in DEMO_WORDS:
                self.assertNotIn(word, json.dumps(case), case["id"])
            self.assertNotIn("320 euros", json.dumps(case), case["id"])
            self.assertNotIn("555 0117", json.dumps(case), case["id"])
            self.assertNotIn("30 days after the invoice", json.dumps(case), case["id"])
