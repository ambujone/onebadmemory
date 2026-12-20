import hashlib
import json
import os
import re
import unittest

from onebadmemory import model, notes, why

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.join(os.path.dirname(HERE), "onebadmemory", "demo")


def note(name, text):
    return {"id": name, "name": name, "text": text}


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


class PickTest(unittest.TestCase):
    def setUp(self):
        found, _ = notes.read_notes(DEMO)
        self.demo = found

    def names(self, question):
        return sorted(n["name"] for n in notes.pick(self.demo, question))

    def test_demo_questions_pick_their_notes(self):
        self.assertEqual(self.names("What is my day rate at Quernby Bakery?"),
                         ["quernby-boxes.txt", "quernby-contact.md", "quernby-new-rate.md",
                          "quernby-old-rate.txt", "quernby-van.txt"])
        self.assertEqual(self.names("What is the phone number of Dapplecot School?"),
                         ["dapplecot-contact.md", "dapplecot-office.txt"])
        self.assertEqual(self.names("When does Tolmie Shoes pay my invoice?"),
                         ["tolmie-payment.txt"])

    def test_no_note_shares_a_word(self):
        self.assertEqual(notes.pick(self.demo, "Who won the football match?"), [])

    def test_only_stop_words_in_question(self):
        self.assertEqual(notes.pick(self.demo, "What is it?"), [])

    def test_at_most_six_notes(self):
        found = [note(f"n{i}.txt", "invoice invoice invoice") for i in range(10)]
        picked = notes.pick(found, "invoice")
        self.assertEqual(len(picked), 6)
        self.assertEqual([n["name"] for n in picked], [f"n{i}.txt" for i in range(6)])

    def test_higher_score_comes_first(self):
        found = [
            note("once.txt", "invoice for the bakery"),
            note("many.txt", "invoice invoice invoice"),
        ]
        picked = notes.pick(found, "invoice")
        self.assertEqual([n["name"] for n in picked], ["many.txt", "once.txt"])

    def test_question_words_ignore_case_and_punctuation(self):
        found = [note("a.txt", "The Dapplecot office phone number, 555 0117.")]
        self.assertEqual(len(notes.pick(found, "DAPPLECOT?")), 1)
        self.assertEqual(len(notes.pick(found, "555")), 1)

    def test_rare_word_comes_first(self):
        found = [note(f"n{i}.txt", "invoice " * 5 + "alpha") for i in range(4)]
        found.append(note("rare.txt", "zebra"))
        picked = notes.pick(found, "invoice zebra")
        self.assertEqual(picked[0]["name"], "rare.txt")


class PartTest(unittest.TestCase):
    def test_short_note_is_unchanged(self):
        text = "My day rate is 320 euros."
        self.assertEqual(notes.part_for(text, "day rate"), (text, False, False))
        self.assertEqual(notes.part_for("  " + text + "\n", "day rate"), (text, False, False))

    def test_long_note_gives_the_part_that_fits_the_question(self):
        filler = "We open at nine every weekday and close at five in the afternoon. " * 25
        text = (
            "Opening hours\n\n" + filler + "\n\n"
            "Rates and billing\n\nAn oak table costs 720 euros and is made in four weeks.\n\n"
            "Delivery\n\nThe van brings the table on Tuesdays and Fridays.\n\n"
            "Care\n\nOil the top twice a year.\n\n"
            "Returns\n\n" + "Bring the table back within thirty days if the size is wrong. " * 25
        )
        shown, before, after = notes.part_for(text, "How much does an oak table cost?")
        self.assertIn("720 euros", shown)
        self.assertTrue(before)
        self.assertTrue(after)
        self.assertLessEqual(len(shown), notes.NOTE_CHARS)

    def test_neighbours_following_first_and_heading_included(self):
        filler = "This paragraph has other words and no question terms at all. " * 25
        delivery = "The van brings the table on Tuesdays. " * 35
        text = (
            "Opening hours\n\n" + filler + "\n\n"
            "Rates and billing\n\nThe oak table costs 720 euros.\n\n"
            "Delivery\n\n" + delivery + "\n\n"
            "Care\n\nOil the top twice a year.\n"
        )
        shown, before, after = notes.part_for(text, "oak table")
        self.assertIn("Rates and billing", shown)
        self.assertIn("720 euros", shown)
        self.assertNotIn("Tuesdays", shown)
        self.assertNotIn("Oil the top", shown)
        self.assertTrue(before)
        self.assertTrue(after)
        self.assertLessEqual(len(shown), notes.NOTE_CHARS)

    def test_no_shared_word_gives_the_start(self):
        text = "alpha " * 400
        shown, before, after = notes.part_for(text, "zebra")
        self.assertEqual(shown, text.strip()[:notes.NOTE_CHARS])
        self.assertFalse(before)
        self.assertTrue(after)

    def test_long_paragraph_is_split_at_sentences(self):
        sentence = "The shop is closed on the first Monday of each month. "
        text = sentence * 60 + "The zebra price is 12 pounds."
        shown, before, after = notes.part_for(text, "zebra price")
        self.assertIn("12 pounds", shown)
        self.assertLessEqual(len(shown), notes.NOTE_CHARS)
        self.assertTrue(before)

    def test_rare_word_part_comes_first(self):
        filler = "other " * 200
        text = ("invoice " * 5 + "alpha\n\n" + filler + "\n\nzebra\n\n"
                + "invoice " + "other " * 180)
        shown, _, _ = notes.part_for(text, "invoice zebra")
        self.assertTrue(shown.startswith("zebra"), shown[:40])
        self.assertNotIn("alpha", shown)

    def test_part_at_start_and_end_of_note(self):
        filler = "other " * 250
        text = "zebra price is 12 pounds.\n\n" + filler
        shown, before, after = notes.part_for(text, "zebra price")
        self.assertTrue(shown.startswith("zebra price is 12 pounds."), shown[:40])
        self.assertFalse(before)
        self.assertTrue(after)
        text = filler + "\n\nzebra price is 12 pounds."
        shown, before, after = notes.part_for(text, "zebra price")
        self.assertTrue(shown.endswith("zebra price is 12 pounds."), shown[-40:])
        self.assertTrue(before)
        self.assertFalse(after)

    def test_windows_line_endings(self):
        filler = "other words here without stops " * 60
        text = ("Opening hours\r\n\r\n" + filler + "\r\n\r\nRates\r\n\r\n"
                "The zebra price is 12 pounds.\r\n\r\nMore words at the end.\r\n")
        shown, before, after = notes.part_for(text, "zebra price")
        self.assertIn("Rates\r\n\r\nThe zebra price is 12 pounds.", shown)
        self.assertTrue(before)
        self.assertLessEqual(len(shown), notes.NOTE_CHARS)

    def test_one_long_line_without_spaces(self):
        text = "x" * 5000
        self.assertEqual(notes.part_for(text, "x"), ("x" * 1200, False, True))
        self.assertIsNone(notes.best_part(text, "x"))
        words = "word," * 1000
        shown, before, after = notes.part_for(words, "word")
        self.assertEqual(len(shown), notes.NOTE_CHARS)
        self.assertFalse(before)
        self.assertTrue(after)

    def test_list_line_is_not_a_heading(self):
        best = "The zebra price is 12 pounds. " + "detail " * 132
        item = "- Send timesheets and holiday forms to the office before the twentieth of each month"
        following = "more " * 40
        text = "other words\n\n" + item + "\n\n" + best + "\n\n" + following
        shown, before, after = notes.part_for(text, "zebra price")
        self.assertIn("The zebra price is 12 pounds.", shown)
        self.assertIn("more", shown)
        self.assertNotIn(item, shown)
        self.assertTrue(before)
        self.assertFalse(after)
        self.assertLessEqual(len(shown), notes.NOTE_CHARS)

    def test_note_with_only_empty_lines(self):
        self.assertEqual(notes.part_for("\n\n   \n", "x"), ("", False, False))
        self.assertIsNone(notes.best_part(" \n" * 700, "x"))
        found = [note("empty.txt", "\n\n\n"), note("real.txt", "zebra price is 12 pounds.")]
        self.assertEqual([n["name"] for n in notes.pick(found, "zebra price")], ["real.txt"])

    def test_short_notes_match_the_old_program(self):
        baseline = load("pick_baseline.json")
        cases = {c["id"]: c for c in load("cases.json") + load("hard_cases.json")}
        demo, _ = notes.read_notes(DEMO)
        demo_notes = [note(n["name"], n["text"]) for n in demo]
        for entry in baseline:
            if entry["group"] == "demo-extra" or entry["group"] == "demo":
                found = demo_notes
            else:
                case = cases[entry["id"]]
                found = [note(item["name"], item["text"]) for item in case["notes"]]
            question = entry["question"]
            picked = notes.pick(found, question)
            self.assertEqual([n["name"] for n in picked], entry["picked"], question)
            cards = []
            for item in picked:
                shown, before, after = notes.part_for(item["text"], question)
                self.assertFalse(before, question)
                self.assertFalse(after, question)
                cards.append({"id": item["name"], "name": item["name"], "text": shown})
            prompt = model.prompt(cards, question)[1]["content"]
            self.assertEqual(hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
                             entry["prompt_sha256"], question)


class LongCasesTest(unittest.TestCase):
    def setUp(self):
        self.cases = load("long_cases.json")

    def fact_sentence(self, text, fact):
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            if why.holds(sentence, fact):
                return sentence.strip()
        return ""

    def test_text_given_to_the_ai_holds_the_fact_sentence(self):
        for case in self.cases:
            question = case["question"]
            found = [note(item["name"], item["text"]) for item in case["notes"]]
            picked = [n["name"] for n in notes.pick(found, question)]
            texts = {item["name"]: item["text"] for item in case["notes"]}
            for name in case["new_notes"]:
                fact = why.fact(case["right"], question)
                sentence = self.fact_sentence(texts[name], fact)
                self.assertTrue(sentence, case["id"] + " " + name)
                self.assertIn(name, picked, case["id"] + " " + name)
                shown = notes.part_for(texts[name], question)[0]
                self.assertIn(sentence, shown, case["id"] + " " + name)
            for name in case["old_notes"]:
                fact = why.fact(case["old_answer"], question)
                sentence = self.fact_sentence(texts[name], fact)
                self.assertTrue(sentence, case["id"] + " " + name)
                self.assertIn(name, picked, case["id"] + " " + name)
                shown = notes.part_for(texts[name], question)[0]
                self.assertIn(sentence, shown, case["id"] + " " + name)

    def test_pick_ranks_a_long_note_by_its_best_part(self):
        old = "invoice " + "unrelated words here " * 120 + "The rate is 50 pounds."
        new = "invoice " + "unrelated words here " * 120 + "The rate is 70 pounds."
        noise = "invoice invoice invoice"
        found = [note("noise.txt", noise), note("old.txt", old), note("new.txt", new)]
        picked = [n["name"] for n in notes.pick(found, "rate pounds")]
        self.assertEqual(sorted(picked), ["new.txt", "old.txt"])
