import os
import unittest

from onebadmemory import notes

DEMO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "onebadmemory", "demo")


class DemoNotesTest(unittest.TestCase):
    def setUp(self):
        found, skipped = notes.read_notes(DEMO)
        self.assertEqual(skipped, [])
        self.notes = {n["name"]: n["text"] for n in found}

    def with_word(self, *words):
        return sorted(name for name, text in self.notes.items() if all(w in text for w in words))

    def test_twelve_notes(self):
        self.assertEqual(len(self.notes), 12)

    def test_quernby_old_and_new_rate(self):
        old = self.with_word("Quernby Bakery", "320 euros")
        new = self.with_word("Quernby Bakery", "380 euros")
        self.assertEqual(len(old), 1)
        self.assertEqual(len(new), 1)
        self.assertNotEqual(old, new)
        self.assertNotIn("January", self.notes[old[0]])
        self.assertIn("January", self.notes[new[0]])
        self.assertEqual(self.with_word("January"), new)

    def test_dapplecot_phone_in_two_notes(self):
        self.assertEqual(len(self.with_word("Dapplecot School", "555 0117")), 2)

    def test_tolmie_payment_in_one_note(self):
        self.assertEqual(len(self.with_word("Tolmie Shoes", "30 days after the invoice")), 1)

    def test_other_notes_share_no_word_with_the_clients(self):
        for name, text in self.notes.items():
            if name.startswith(("quernby", "dapplecot", "tolmie")):
                continue
            for word in ("Quernby", "Dapplecot", "Tolmie", "555 0117", "January", "day rate", "phone number"):
                self.assertNotIn(word, text, name)
