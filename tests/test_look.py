"""Checks on the page files that need no browser."""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "onebadmemory", "page")


def read(name):
    with open(os.path.join(PAGE, name), encoding="utf-8") as f:
        return f.read()


class LookTest(unittest.TestCase):
    def test_thread_hint_sentence_is_under_the_cards(self):
        html = read("index.html")
        sentence = "The brighter the thread the more the answer hangs on that note."
        self.assertEqual(html.count(sentence), 1)
        self.assertLess(html.index('id="cards"'), html.index(sentence))

    def test_canvas_is_behind_the_content_and_hidden_from_screen_readers(self):
        html = read("index.html")
        self.assertIn('<canvas id="threads" aria-hidden="true"></canvas>', html)
        css = read("look.css")
        block = css[css.index("#threads {"):css.index("}", css.index("#threads {"))]
        self.assertIn("pointer-events: none", block)
        self.assertIn("z-index: 0", block)
        main = css[css.index("\nmain {"):css.index("}", css.index("\nmain {"))]
        self.assertIn("z-index: 1", main)

    def test_page_asks_nothing_from_the_network(self):
        for name in ("index.html", "look.css", "page.js"):
            text = read(name)
            self.assertNotIn("http://", text, name)
            self.assertNotIn("https://", text, name)
            self.assertNotIn("@import", text, name)
        html = read("index.html")
        for url in re.findall(r'(?:href|src)="([^"]+)"', html):
            self.assertTrue(url.startswith("/"), url)
        js = read("page.js")
        urls = re.findall(r'fetch\("([^"]+)"', js)
        self.assertTrue(urls)
        for url in urls:
            self.assertTrue(url.startswith("/api/"), url)

    def test_answer_has_at_most_four_other_text_sizes(self):
        css = read("look.css")
        rest = re.sub(r"(?m)^\s*\.answer[^{]*\{[^}]*\}", "", css)
        sizes = set(re.findall(r"font-size:\s*([\d.]+)rem", rest))
        self.assertLessEqual(len(sizes), 4, sorted(sizes))

    def test_ask_something_else_buttons_sit_at_the_heading_on_a_wide_window(self):
        css = read("look.css")
        wide = css[css.index("@media (min-width: 900px)"):]
        self.assertIn("justify-items: center", wide, "the first view lost its centered questions")
        start = wide.index("#ask-else:not([hidden]) + .demo-questions")
        block = wide[start:wide.index("}", start)]
        self.assertIn("display: flex", block)
        self.assertIn("flex-wrap: wrap", block)
        html = read("index.html")
        self.assertLess(html.index('id="ask-else"'), html.index("demo-questions"),
                        "the buttons do not follow Ask something else in the page")

    def test_wide_cards_use_three_columns_for_three_or_more(self):
        css = read("look.css")
        wide = css[css.index("@media (min-width: 900px)"):]
        block = wide[wide.index("#cards {"):wide.index("}", wide.index("#cards {"))]
        self.assertIn("grid-template-columns: repeat(3, minmax(0, 1fr))", block)
        self.assertIn('#cards[data-count="1"]', wide)
        self.assertIn('#cards[data-count="2"]', wide)
        self.assertNotIn('#cards[data-count="5"]', css)

    def test_no_timer_drives_movement(self):
        js = read("page.js")
        self.assertNotIn("setInterval", js)


if __name__ == "__main__":
    unittest.main()
