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

    def test_fifteen_notes(self):
        self.assertEqual(len(self.notes), 15)

    def test_quernby_notes_besides_the_rates(self):
        self.assertEqual(self.notes["quernby-boxes.txt"],
                         "Quernby Bakery wants 320 new cake boxes. They are 24 cm wide and the logo goes on the lid.\n")
        self.assertEqual(self.notes["quernby-contact.md"],
                         "Tom Hale runs Quernby Bakery. Call him before nine because he starts baking early.\n")
        self.assertEqual(self.notes["quernby-van.txt"],
                         "Quernby Bakery wants its name on the delivery van. The van is cream with a green stripe.\n")

    def test_quernby_old_and_new_rate(self):
        old = self.with_word("Quernby Bakery", "320 euros")
        new = self.with_word("Quernby Bakery", "380 euros")
        self.assertEqual(len(old), 1)
        self.assertEqual(len(new), 1)
        self.assertNotEqual(old, new)
        self.assertNotIn("January", self.notes[old[0]])
        self.assertIn("January", self.notes[new[0]])
        self.assertEqual(self.with_word("January"), new)

    def test_two_quernby_notes_hold_320_and_one_holds_320_euros(self):
        self.assertEqual(len(self.with_word("Quernby Bakery", "320")), 2)
        self.assertEqual(len(self.with_word("Quernby Bakery", "320 euros")), 1)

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
