import os
import unittest

from onebadmemory import why

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results.md")


def reply(text, logprob=-0.1, top=None):
    options = top if top is not None else [(text, logprob), (" something else", -30.0)]
    return {"answer": text, "logprobs": [{
        "token": text,
        "logprob": logprob,
        "top_logprobs": [{"token": t, "logprob": l} for t, l in options],
    }]}


def weak(text):
    return {"answer": text, "logprobs": None}


def card(name, text=None):
    return {"id": name, "name": name, "text": text if text is not None else name}


QUESTION = "What is my day rate at Quernby Bakery?"
FIRST = reply("320 euros")


def run(cards, first, replies, question=QUESTION, limit=why.LIMIT):
    asked = []
    events = []

    def ask(rest):
        asked.append([c["id"] for c in rest])
        value = replies.pop(0)
        if isinstance(value, Exception):
            raise value
        return value

    final = why.run(cards, question, first, ask, events.append, limit=limit)
    return final, events, asked


class DropTest(unittest.TestCase):
    def test_same_tokens_add_first_minus_without(self):
        first = {"answer": "a b", "logprobs": [
            {"token": "a", "logprob": -0.1, "top_logprobs": [{"token": "a", "logprob": -0.1}]},
            {"token": " b", "logprob": -0.2, "top_logprobs": [{"token": " b", "logprob": -0.2}]},
        ]}
        without = {"answer": "a b", "logprobs": [
            {"token": "a", "logprob": -0.5, "top_logprobs": [{"token": "a", "logprob": -0.5}]},
            {"token": " b", "logprob": -1.2, "top_logprobs": [{"token": " b", "logprob": -1.2}]},
        ]}
        self.assertEqual(why.drop(first, without), 1.4)

    def test_tiny_negative_drop_is_zero_not_minus_zero(self):
        first = reply("320 euros", -0.1)
        without = reply("320 euros", -0.099)
        self.assertEqual(str(why.drop(first, without)), "0.0")

    def test_first_different_token_not_among_the_20_uses_the_lowest_and_stops(self):
        first = {"answer": "30 days after the invoice.", "logprobs": [
            {"token": "30", "logprob": -0.1, "top_logprobs": [{"token": "30", "logprob": -0.1}]},
            {"token": " days", "logprob": -0.1, "top_logprobs": [{"token": " days", "logprob": -0.1}]},
            {"token": " after", "logprob": -0.1, "top_logprobs": [{"token": " after", "logprob": -0.1}]},
            {"token": " the", "logprob": -0.1, "top_logprobs": [{"token": " the", "logprob": -0.1}]},
        ]}
        without = {"answer": "30 days ago", "logprobs": [
            {"token": "30", "logprob": -0.1, "top_logprobs": [{"token": "30", "logprob": -0.1}]},
            {"token": " days", "logprob": -0.1, "top_logprobs": [{"token": " days", "logprob": -0.1}]},
            {"token": " ago", "logprob": -0.1, "top_logprobs": [
                {"token": " ago", "logprob": -0.1},
                {"token": " later", "logprob": -2.0},
                {"token": " before", "logprob": -5.0},
            ]},
        ]}
        self.assertEqual(why.drop(first, without), 4.9)

    def test_token_of_first_found_among_the_20(self):
        first = reply("320 euros")
        without = reply("I do not know", top=[("320 euros", -12.1), ("I do not know", -0.1)])
        self.assertEqual(why.drop(first, without), 12.0)

    def test_second_answer_ended_early_uses_the_lowest_of_the_last_step(self):
        first = {"answer": "a b", "logprobs": [
            {"token": "a", "logprob": -0.1, "top_logprobs": [{"token": "a", "logprob": -0.1}]},
            {"token": " b", "logprob": -0.1, "top_logprobs": [{"token": " b", "logprob": -0.1}]},
        ]}
        without = {"answer": "a", "logprobs": [
            {"token": "a", "logprob": -0.1, "top_logprobs": [
                {"token": "a", "logprob": -0.1},
                {"token": " other", "logprob": -1.1},
            ]},
        ]}
        self.assertEqual(why.drop(first, without), 1.0)


class AnswerChangedTest(unittest.TestCase):
    def verdict_for(self, first_answer, without_answer):
        first = reply(first_answer)
        without = reply(without_answer, top=[(first_answer, -20.1), (without_answer, -0.1)])
        no_notes = reply("I do not know", top=[(first_answer, -3.0), ("I do not know", -0.1)])
        final, events, _ = run([card("a", "nothing")], first, [without, no_notes])
        return final, events

    def test_pairs(self):
        for a, b in [("Open", "Not open"),
                     ("Open.", "Open no more"),
                     ("Dogs are allowed", "Dogs are not allowed"),
                     ("Monday", "Monday and Friday"),
                     ("7", "7:30"),
                     ("320 euros", "380 euros"),
                     ("18 pounds", "I do not know."),
                     ("...", "Yes.")]:
            self.assertTrue(why.answer_changed(a, b), (a, b))
            self.assertTrue(why.answer_changed(b, a), (a, b))
        for a, b in [("No.", "No. They close at 4."),
                     ("18 pounds", "18"),
                     ("Yes.", "Yes. The note says so.")]:
            self.assertFalse(why.answer_changed(a, b), (a, b))
            self.assertFalse(why.answer_changed(b, a), (a, b))

    def test_not_open_is_clear(self):
        final, events = self.verdict_for("Open", "Not open")
        self.assertIs(events[0]["clear"], True)
        self.assertEqual(final["verdict"], "one")

    def test_no_with_more_words_is_not_clear(self):
        final, events = self.verdict_for("No.", "No. They close at 4.")
        self.assertIs(events[0]["clear"], False)
        self.assertEqual(final["verdict"], "unclear")

    def test_longer_answer_with_the_same_start_is_not_clear(self):
        final, events = self.verdict_for("18 pounds", "18")
        self.assertEqual(events[0]["drop"], 20.0)
        self.assertIs(events[0]["clear"], False)
        self.assertEqual(final["verdict"], "unclear")

    def test_yes_with_more_words_is_not_clear(self):
        final, events = self.verdict_for("Yes.", "Yes. The note says so.")
        self.assertIs(events[0]["clear"], False)
        self.assertEqual(final["verdict"], "unclear")

    def test_next_word_with_a_digit_is_another_fact(self):
        final, events = self.verdict_for("7", "7:30")
        self.assertIs(events[0]["clear"], True)
        self.assertEqual(final["verdict"], "one")

    def test_different_number_is_clear(self):
        final, events = self.verdict_for("320 euros", "380 euros")
        self.assertIs(events[0]["clear"], True)
        self.assertEqual(final["verdict"], "one")

    def test_i_do_not_know_is_clear(self):
        final, events = self.verdict_for("18 pounds", "I do not know.")
        self.assertIs(events[0]["clear"], True)
        self.assertEqual(final["verdict"], "one")

    def test_answer_without_words_counts_as_changed(self):
        final, events = self.verdict_for("...", "Yes.")
        self.assertIs(events[0]["clear"], True)
        self.assertEqual(final["verdict"], "one")

    def test_c10_from_results_gives_one(self):
        question = "How much does Bleatarn Catering charge a head for a buffet?"
        first = reply("18 pounds")
        cards = [
            card("bleatarn-buffet-old.txt", "Bleatarn Catering charges 18 pounds a head for a buffet."),
            card("bleatarn-buffet-new.md", "From March Bleatarn Catering charges 22 pounds a head for a buffet."),
            card("bleatarn-notice.txt", "Bleatarn Catering needs a week of notice."),
            card("bleatarn-plates.md", "Bleatarn Catering brings its own plates and glasses."),
        ]
        replies = [
            reply("18", top=[("18 pounds", -48.93), ("18", -0.1)]),
            reply("18 pounds", -0.08),
            reply("18 pounds", -0.08),
            reply("22 pounds", top=[("18 pounds", -18.05), ("22 pounds", -0.1)]),
        ]
        final, events, _ = run(cards, first, replies, question)
        self.assertEqual(final, {"verdict": "one", "notes": ["bleatarn-buffet-old.txt"], "weak": False})
        self.assertEqual([e["without"] for e in events],
                         [["bleatarn-plates.md"], ["bleatarn-notice.txt"],
                          ["bleatarn-buffet-new.md"], ["bleatarn-buffet-old.txt"]])
        self.assertEqual(events[0]["drop"], 48.83)
        self.assertIs(events[0]["clear"], False)
        self.assertEqual(events[3]["drop"], 17.95)
        self.assertIs(events[3]["clear"], True)


class ResultsTest(unittest.TestCase):
    def read_rows(self):
        case, first, rows = None, None, []
        with open(RESULTS, encoding="utf-8") as f:
            for line in f:
                line = line.rstrip("\n")
                if line.startswith("### c"):
                    case, first = line.split(":")[0][4:], None
                elif line.startswith("Answer: ") and first is None:
                    first = line[len("Answer: "):]
                elif line.startswith("|") and case and first:
                    cells = [cell.strip() for cell in line.strip("|").split("|")]
                    if len(cells) == 4 and cells[3] in ("yes", "no"):
                        rows.append((case, cells[0], cells[1], first, cells[3] == "yes"))
        return rows

    def test_only_c10_bleatarn_plates_changes_between_clear_and_not_clear(self):
        rows = self.read_rows()
        self.assertGreater(len(rows), 90)
        changed = [(case, name) for case, name, answer, first, was_clear in rows
                   if was_clear and not why.answer_changed(first, answer)]
        self.assertEqual(changed, [("c10", "bleatarn-plates.md")])


class FactTest(unittest.TestCase):
    def test_fact_words_leave_out_filler_and_question_words(self):
        self.assertEqual(
            why.fact("30 days after the invoice.", "When does Tolmie Shoes pay my invoice?"),
            ["30", "days"],
        )
        self.assertEqual(why.fact("555 0117", "What is the phone number of Dapplecot School?"), ["555", "0117"])

    def test_holds_when_all_fact_words_are_in_the_note(self):
        fact = why.fact("30 days after the invoice.", "When does Tolmie Shoes pay my invoice?")
        self.assertTrue(why.holds("Tolmie Shoes pays 30 days after the invoice.", fact))
        self.assertFalse(why.holds("Tolmie Shoes pays 60 days after the invoice.", fact))
        self.assertFalse(why.holds("anything", []))

    def test_unknown_answer(self):
        self.assertTrue(why.is_unknown("I do not know"))
        self.assertTrue(why.is_unknown(" i do not know. "))
        self.assertFalse(why.is_unknown("I do not know the price"))


class VerdictTest(unittest.TestCase):
    def test_one_note_is_clear(self):
        cards = [card("a"), card("b")]
        replies = [reply("380 euros", top=[("320 euros", -20.1), ("380 euros", -0.1)]), reply("320 euros", -0.2)]
        final, events, asked = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "one", "notes": ["b"], "weak": False})
        self.assertEqual([e["without"] for e in events], [["b"], ["a"]])
        self.assertEqual(events[0]["answer"], "380 euros")
        self.assertEqual(events[0]["drop"], 20.0)
        self.assertIs(events[0]["clear"], True)
        self.assertIs(events[1]["clear"], False)

    def test_several_notes_are_clear_largest_drop_first(self):
        cards = [card("a"), card("b")]
        replies = [
            reply("x", top=[("320 euros", -15.1), ("x", -0.1)]),
            reply("y", top=[("320 euros", -25.1), ("y", -0.1)]),
            reply("320 euros", -0.2),
            reply("320 euros", -0.2),
        ]
        final, events, asked = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "several", "notes": ["a", "b"], "weak": False})
        self.assertEqual(final["notes"], ["a", "b"])
        self.assertEqual(asked[2:], [["a"], ["b"]])
        self.assertEqual(events[2], {"only": ["a"], "answer": "320 euros", "same": True})
        self.assertEqual(events[3], {"only": ["b"], "answer": "320 euros", "same": True})

    def test_several_one_stays_is_one(self):
        cards = [card("a"), card("b")]
        replies = [
            reply("x", top=[("320 euros", -15.1), ("x", -0.1)]),
            reply("y", top=[("320 euros", -25.1), ("y", -0.1)]),
            reply("320 euros", -0.2),
            reply("380 euros", -0.2),
        ]
        final, events, asked = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "one", "notes": ["a"], "weak": False})
        self.assertEqual(asked[2:], [["a"], ["b"]])
        self.assertEqual(events[2], {"only": ["a"], "answer": "320 euros", "same": True})
        self.assertEqual(events[3], {"only": ["b"], "answer": "380 euros", "same": False})

    def test_several_none_stays_keeps_all_clear_notes(self):
        cards = [card("a"), card("b")]
        replies = [
            reply("x", top=[("320 euros", -15.1), ("x", -0.1)]),
            reply("y", top=[("320 euros", -25.1), ("y", -0.1)]),
            reply("380 euros", -0.2),
            reply("300 euros", -0.2),
        ]
        final, events, _ = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "several", "notes": ["a", "b"], "weak": False})
        self.assertIs(events[2]["same"], False)
        self.assertIs(events[3]["same"], False)

    def test_several_without_probabilities_uses_the_fact(self):
        cards = [card("a"), card("b")]
        replies = [weak("380 euros"), weak("380 euros"), weak("It is 320 euros"), weak("380 euros")]
        final, events, asked = run(cards, weak("320 euros"), replies)
        self.assertEqual(asked[2:], [["b"], ["a"]])
        self.assertEqual(events[2], {"only": ["b"], "answer": "It is 320 euros", "same": True})
        self.assertEqual(events[3], {"only": ["a"], "answer": "380 euros", "same": False})
        self.assertEqual(final, {"verdict": "one", "notes": ["b"], "weak": True})

    def test_several_step_that_fails_is_unfinished(self):
        cards = [card("a"), card("b")]
        replies = [
            reply("x", top=[("320 euros", -15.1), ("x", -0.1)]),
            reply("y", top=[("320 euros", -25.1), ("y", -0.1)]),
            why.Failed(),
        ]
        final, events, _ = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "unfinished", "notes": [], "weak": False})
        self.assertEqual(len(events), 2)

    def test_page_closed_stops_at_the_next_only_note(self):
        cards = [card("a"), card("b")]
        replies = [
            reply("x", top=[("320 euros", -15.1), ("x", -0.1)]),
            reply("y", top=[("320 euros", -25.1), ("y", -0.1)]),
            reply("320 euros", -0.2),
        ]
        asked = []
        events = []

        def ask(rest):
            asked.append([c["id"] for c in rest])
            return replies.pop(0)

        def send(event):
            events.append(event)
            return len(events) < 3

        final = why.run(cards, QUESTION, FIRST, ask, send)
        self.assertIsNone(final)
        self.assertEqual(asked[2:], [["a"]])
        self.assertEqual(len(events), 3)

    def test_order_is_last_note_to_first(self):
        cards = [card("a"), card("b"), card("c")]
        small = [("320 euros", -0.5), ("I do not know", -0.1)]
        replies = [reply("320 euros", -0.2), reply("320 euros", -0.2), reply("320 euros", -0.2),
                   reply("I do not know", top=small)]
        final, events, asked = run(cards, FIRST, replies)
        self.assertEqual(asked[:3], [["a", "b"], ["a", "c"], ["b", "c"]])
        self.assertEqual([e["without"] for e in events[:3]], [["c"], ["b"], ["a"]])
        self.assertEqual(final["verdict"], "unclear")

    def test_together_when_two_notes_hold_the_fact(self):
        cards = [card("office", "The phone number of the office is 555 0117."),
                 card("contact", "Call the office. The phone number is 555 0117."),
                 card("other", "The printer is out of ink.")]
        first = reply("555 0117")
        replies = [
            reply("555 0117", -0.2),  # without other
            reply("555 0117", -0.2),  # without contact
            reply("555 0117", -0.2),  # without office
            reply("I do not know", top=[("555 0117", -15.1), ("I do not know", -0.1)]),
        ]
        final, events, asked = run(cards, first, replies, "What is the phone number of the office?")
        self.assertEqual(final, {"verdict": "together", "notes": ["office", "contact"], "weak": False})
        self.assertEqual(asked[3], ["other"])
        self.assertEqual(events[3]["without"], ["office", "contact"])
        self.assertIs(events[3]["clear"], True)

    def test_together_needs_the_extra_test(self):
        cards = [card("office", "The phone number of the office is 555 0117."),
                 card("contact", "Call the office. The phone number is 555 0117.")]
        first = reply("555 0117")
        replies = [
            reply("555 0117", -0.2),
            reply("555 0117", -0.2),
            reply("555 0117", -0.2),  # without both, still the same: not clear
            reply("I do not know", top=[("555 0117", -3.0), ("I do not know", -0.1)]),
        ]
        final, events, asked = run(cards, first, replies, "What is the phone number of the office?")
        self.assertEqual(final["verdict"], "unclear")
        self.assertEqual(asked[2], [])
        self.assertEqual(asked[3], [])

    def test_not_notes_when_the_answer_is_the_same_with_no_notes(self):
        cards = [card("a", "nothing here")]
        low = [("320 euros", -3.1), ("I do not know", -0.1)]
        replies = [reply("I do not know", top=low), reply("320 euros", -0.2)]
        final, events, asked = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "not_notes", "notes": [], "weak": False})
        self.assertEqual(asked[-1], [])
        self.assertEqual(events[-1]["without"], [])
        self.assertIs(events[-1]["clear"], True)

    def test_unclear_when_nothing_matches(self):
        cards = [card("a", "nothing here")]
        replies = [
            reply("I do not know", top=[("320 euros", -3.0), ("I do not know", -0.1)]),
            reply("I do not know", top=[("320 euros", -3.0), ("I do not know", -0.1)]),
        ]
        final, events, _ = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "unclear", "notes": [], "weak": False})

    def test_unknown_answer_runs_no_test(self):
        cards = [card("a"), card("b")]
        final, events, asked = run(cards, reply("I do not know"), [])
        self.assertEqual(final, {"verdict": "unknown", "notes": [], "weak": False})
        self.assertEqual(events, [])
        self.assertEqual(asked, [])

    def test_changed_text_with_drop_8_stays_grey(self):
        cards = [card("a", "nothing"), card("b", "nothing either")]
        replies = [
            reply("I do not know", top=[("320 euros", -8.1), ("I do not know", -0.1)]),
            reply("320 euros", -0.2),
            reply("something else", top=[("320 euros", -2.0), ("something else", -0.1)]),
        ]
        final, events, _ = run(cards, FIRST, replies)
        self.assertEqual(events[0]["answer"], "I do not know")
        self.assertEqual(events[0]["drop"], 8.0)
        self.assertIs(events[0]["clear"], False)
        self.assertEqual(final, {"verdict": "unclear", "notes": [], "weak": False})

    def test_all_drops_near_zero_mark_nothing(self):
        cards = [card("a", "nothing"), card("b", "nothing either")]
        replies = [
            reply("320 euros", -0.11),
            reply("320 euros", -0.1),
            reply("I do not know", top=[("320 euros", -0.5), ("I do not know", -0.1)]),
        ]
        final, events, _ = run(cards, FIRST, replies)
        self.assertTrue(all(not e["clear"] for e in events))
        self.assertEqual(final, {"verdict": "unclear", "notes": [], "weak": False})

    def test_reply_without_probabilities_uses_the_fact(self):
        cards = [card("a"), card("b")]
        replies = [weak("380 euros"), weak("320 euros")]
        final, events, _ = run(cards, weak("320 euros"), replies)
        self.assertEqual(final, {"verdict": "one", "notes": ["b"], "weak": True})
        self.assertEqual([e["drop"] for e in events], [None, None])
        self.assertEqual([e["clear"] for e in events], [True, False])

    def test_reply_without_probabilities_ignores_a_change_of_wording(self):
        cards = [card("printer", "The printer is out of ink."),
                 card("rate", "My day rate at Quernby Bakery is 320 euros.")]
        replies = [weak("It is 320 euros"), weak("320 euros"), weak("320 euros")]
        final, events, _ = run(cards, weak("320 euros"), replies,
                               "What is my day rate at Quernby Bakery?")
        self.assertIs(events[0]["clear"], False)
        self.assertEqual(final, {"verdict": "not_notes", "notes": [], "weak": True})

    def test_reply_without_probabilities_and_no_fact_word_compares_the_whole_answer(self):
        cards = [card("a", "nothing here"), card("b", "nothing either")]
        replies = [weak("No"), weak("Yes")]
        final, events, _ = run(cards, weak("No"), replies, "What is the day rate?")
        self.assertIs(events[0]["clear"], False)
        self.assertIs(events[1]["clear"], True)
        self.assertEqual(final, {"verdict": "one", "notes": ["a"], "weak": True})

    def test_reply_without_probabilities_and_different_without_notes(self):
        cards = [card("a")]
        replies = [weak("320 euros"), weak("I do not know")]
        final, events, _ = run(cards, weak("320 euros"), replies)
        self.assertEqual(final, {"verdict": "unclear", "notes": [], "weak": True})

    def test_test_that_fails_in_the_middle_keeps_the_ones_that_ended(self):
        cards = [card("a"), card("b"), card("c")]
        replies = [reply("320 euros", -0.2), why.Failed()]
        final, events, asked = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "unfinished", "notes": [], "weak": False})
        self.assertEqual([e["without"] for e in events], [["c"]])
        self.assertEqual(len(asked), 2)

    def test_page_closed_stops_the_test_at_the_next_note(self):
        cards = [card("a"), card("b"), card("c")]
        asked = []

        def ask(rest):
            asked.append([c["id"] for c in rest])
            return reply("320 euros", -0.2)

        final = why.run(cards, QUESTION, FIRST, ask, lambda event: False)
        self.assertIsNone(final)
        self.assertEqual(len(asked), 1)

    def test_limit_is_12(self):
        self.assertEqual(why.LIMIT, 12)
        cards = [card("a", "nothing")]
        at_limit = reply("x", top=[("320 euros", -12.1), ("x", -0.1)])
        below = reply("x", top=[("320 euros", -11.9), ("x", -0.1)])
        final, events, _ = run(cards, FIRST, [at_limit, below], limit=12)
        self.assertIs(events[0]["clear"], True)
        self.assertEqual(final["verdict"], "one")
        final, events, _ = run(cards, FIRST, [below, below], limit=12)
        self.assertIs(events[0]["clear"], False)

    def test_one_clear_note_adds_no_only_question(self):
        cards = [card("a"), card("b")]
        replies = [
            reply("x", top=[("320 euros", -15.1), ("x", -0.1)]),
            reply("320 euros", -0.2),
        ]
        final, events, asked = run(cards, FIRST, replies)
        self.assertEqual(final, {"verdict": "one", "notes": ["b"], "weak": False})
        self.assertEqual(asked, [["a"], ["b"]])
        self.assertTrue(all("without" in event for event in events))
