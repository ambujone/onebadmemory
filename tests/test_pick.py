import os
import unittest

from onebadmemory import notes

DEMO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "onebadmemory", "demo")


def note(name, text):
    return {"id": name, "name": name, "text": text}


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
