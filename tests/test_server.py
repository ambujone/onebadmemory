import http.client
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from onebadmemory import model, server

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDIN = os.path.join(ROOT, "tests", "standin.py")


def entry(token, logprob, top=None):
    options = top if top is not None else [(token, logprob)]
    return {"token": token, "logprob": logprob,
            "top_logprobs": [{"token": t, "logprob": l} for t, l in options]}


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.log = os.path.join(cls.tmp, "log")
        cls.ctl_path = os.path.join(cls.tmp, "ctl.json")
        cls.env = mock.patch.dict(os.environ, {"STANDIN_LOG": cls.log, "STANDIN_CTL": cls.ctl_path})
        cls.env.start()
        cls.model = model.Model("Qwen/Qwen3-1.7B", frugl=[sys.executable, STANDIN])
        cls.model.start()
        assert cls.model.ready.wait(10)

    @classmethod
    def tearDownClass(cls):
        cls.model.stop()
        cls.env.stop()
        shutil.rmtree(cls.tmp, True)

    def setUp(self):
        with open(self.log, "w", encoding="utf-8"):
            pass
        self.ctl()
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.write("a.txt", "hello")
        self.write("sub/b.md", "world")
        self.write("<img src=x onerror=alert(1)>.txt", "boom")
        self.httpd = server.make_server(self.folder, self.model, port=0)
        self.port = self.httpd.server_address[1]
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()

    def test_start_does_not_look_up_the_computer_name(self):
        with mock.patch("socket.getfqdn", side_effect=OSError("no name lookup")):
            httpd = server.make_server(self.folder, self.model, port=0)
        self.addCleanup(httpd.server_close)
        self.assertGreater(httpd.server_address[1], 0)
        self.assertEqual(httpd.server_port, httpd.server_address[1])

    def write(self, rel, text):
        path = os.path.join(self.folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def request(self, method, path, body=None, headers=None, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest(method, path, skip_host=True)
        conn.putheader("Host", host if host is not None else f"127.0.0.1:{self.port}")
        for key, value in (headers or {}).items():
            conn.putheader(key, value)
        if body is not None:
            conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        res = conn.getresponse()
        data = res.read()
        conn.close()
        return res.status, {k.lower(): v for k, v in res.getheaders()}, data

    def post(self, path, body, headers=None):
        merged = {"Content-Type": "application/json"}
        merged.update(headers or {})
        return self.request("POST", path, body, merged)

    def ctl(self, **values):
        with open(self.ctl_path, "w", encoding="utf-8") as f:
            json.dump(values, f)

    def ask(self, question):
        status, _, data = self.post("/api/ask", json.dumps({"question": question}).encode())
        self.assertEqual(status, 200)
        return json.loads(data)

    def requests(self):
        with open(self.log, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def test_state(self):
        status, headers, data = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "application/json; charset=utf-8")
        state = json.loads(data)
        self.assertEqual(state["folder"], self.folder)
        names = [n["name"] for n in state["notes"]]
        self.assertEqual(names, ["<img src=x onerror=alert(1)>.txt", "a.txt", "sub/b.md"])
        self.assertEqual([n["id"] for n in state["notes"]], names)
        self.assertEqual(state["notes"][1]["size"], 5)
        self.assertEqual(state["pulled"], [])
        self.assertEqual(state["skipped"], [])
        self.assertEqual(state["model"]["name"], "Qwen/Qwen3-1.7B")
        self.assertEqual(state["model"]["state"], "ready")
        self.assertIn("serving", state["model"]["line"])

    def test_state_lists_unreadable_note_as_skipped(self):
        if os.geteuid() == 0:
            self.skipTest("root can read any file")
        path = os.path.join(self.folder, "secret.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("hidden")
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o644)
        status, _, data = self.request("GET", "/api/state")
        self.assertEqual(status, 200)
        state = json.loads(data)
        names = [n["name"] for n in state["notes"]]
        self.assertNotIn("secret.txt", names)
        self.assertEqual([s["name"] for s in state["skipped"]], ["secret.txt"])
        self.assertIn("Permission denied", state["skipped"][0]["why"])

    def test_localhost_host_is_allowed(self):
        status, _, _ = self.request("GET", "/api/state", host=f"localhost:{self.port}")
        self.assertEqual(status, 200)

    def test_wrong_host_is_refused(self):
        for host in (f"evil.example:{self.port}", "127.0.0.1:1", "127.0.0.1", ""):
            status, _, _ = self.request("GET", "/api/state", host=host)
            self.assertEqual(status, 403, host)

    def test_post_with_foreign_origin_is_refused(self):
        status, _, _ = self.post("/api/ask", b"{}", {"Origin": "http://evil.example"})
        self.assertEqual(status, 403)

    def test_post_as_text_plain_is_refused(self):
        status, _, _ = self.post("/api/ask", b"{}", {
            "Origin": f"http://127.0.0.1:{self.port}",
            "Content-Type": "text/plain",
        })
        self.assertEqual(status, 403)

    def test_post_with_own_origin_and_json_passes_refusals(self):
        status, _, _ = self.post("/nowhere", b"{}", {
            "Origin": f"http://127.0.0.1:{self.port}",
        })
        self.assertEqual(status, 404)

    def test_post_without_origin_is_allowed_past_refusals(self):
        status, _, _ = self.post("/nowhere", b"{}")
        self.assertEqual(status, 404)

    def test_big_body_gets_413(self):
        body = b"{" + b" " * (64 * 1024) + b"}"
        status, _, _ = self.post("/api/ask", body, {
            "Origin": f"http://127.0.0.1:{self.port}",
        })
        self.assertEqual(status, 413)

    def test_page_headers_and_no_inline_script(self):
        for path, ctype in (
            ("/", "text/html; charset=utf-8"),
            ("/page.js", "text/javascript; charset=utf-8"),
            ("/look.css", "text/css; charset=utf-8"),
            ("/favicon.svg", "image/svg+xml"),
        ):
            status, headers, data = self.request("GET", path)
            self.assertEqual(status, 200, path)
            self.assertEqual(headers["content-type"], ctype)
            self.assertEqual(headers["content-security-policy"], "default-src 'self'")
            self.assertEqual(headers["x-content-type-options"], "nosniff")
            if path == "/":
                self.assertNotIn(b"<script>", data)
                self.assertNotIn(b"<style", data)
                self.assertNotIn(b" onerror=", data)

    def test_page_script_writes_text_only(self):
        _, _, data = self.request("GET", "/page.js")
        text = data.decode("utf-8")
        for bad in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(bad, text)
        self.assertIn("Thinking...", text)

    def test_notes_list_is_closed_by_default(self):
        _, _, data = self.request("GET", "/")
        self.assertIn(b'<details id="notes-box">', data)
        self.assertNotIn(b"<details open", data)

    def test_favicon_is_a_red_circle_on_nothing(self):
        status, headers, data = self.request("GET", "/favicon.svg")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "image/svg+xml")
        text = data.decode("utf-8")
        self.assertIn("<circle", text)
        self.assertIn("#b91c26", text)
        self.assertNotIn("<rect", text)
        _, _, page = self.request("GET", "/")
        self.assertIn(b'<link rel="icon" href="/favicon.svg" type="image/svg+xml">', page)

    def test_red_is_defined_once_and_used_only_on_the_culprit_card(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        self.assertEqual(css.count("b91c26"), 1)
        self.assertEqual(css.count("var(--red)"), 1)
        block = css[css.index(".card.culprit {"):css.index("}", css.index(".card.culprit {"))]
        self.assertIn("background: var(--red)", block)

    def test_page_has_the_why_button_and_the_weak_sentence(self):
        _, _, data = self.request("GET", "/")
        text = data.decode("utf-8")
        self.assertIn('<button id="why" type="button" disabled>Why did it say that?</button>', text)
        self.assertIn("This AI does not say how sure it is, so this can point to the wrong note.", text)

    def test_page_script_has_the_verdict_words_and_test_text(self):
        _, _, data = self.request("GET", "/page.js")
        js = data.decode("utf-8")
        for phrase in (
            "The answer needs more than one note.",
            "More than one note says this.",
            "It says this even without your notes.",
            "I could not find out which note it was.",
            "It found no answer in these notes.",
            "The test did not finish",
            "This note made it say that. Is it out of date?",
            "Asking without this note...",
            "Without this note it says: ",
        ):
            self.assertIn(phrase, js)

    def test_proof_line_is_large_bold_and_white_on_the_red_card(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        block = re.search(r"(?m)^\.without \{[^}]*\}", css).group(0)
        self.assertIn("font-size: 1.1rem", block)
        culprit = css[css.index(".card.culprit .without {"):css.index("}", css.index(".card.culprit .without {"))]
        self.assertIn("color: #ffffff", culprit)

    def test_page_has_pull_and_put_back_controls(self):
        _, _, data = self.request("GET", "/")
        html = data.decode("utf-8")
        self.assertIn('<button id="pull-together" type="button" hidden>Pull them out together</button>', html)
        self.assertIn('<button id="back" type="button" hidden>Put it back</button>', html)
        self.assertIn("Was the first answer right? Put the note back.", html)
        self.assertIn('<p id="before" class="before" hidden></p>', html)

    def test_page_script_has_pull_words_and_no_forbidden_words(self):
        _, _, data = self.request("GET", "/page.js")
        js = data.decode("utf-8")
        for phrase in (
            "Pull it out",
            "Asking again without it",
            "Asking again with it",
            "Before: ",
            "Now it says ",
            "Put it back",
            "prefers-reduced-motion",
            "leaving",
        ):
            self.assertIn(phrase, js)
        _, _, html = self.request("GET", "/")
        html_text = html.decode("utf-8")
        self.assertIn("Pull them out together", html_text)
        for bad in ("wrong note", "fixed", "corrected"):
            self.assertIsNone(re.search(r"\b" + bad + r"\b", js.lower()), bad)
        for bad in ("fixed", "corrected"):
            self.assertIsNone(re.search(r"\b" + bad + r"\b", html_text.lower()), bad)
        self.assertEqual(html_text.lower().count("wrong note"), 1)
        self.assertIn("point to the wrong note", html_text)

    def test_pull_animation_is_half_a_second_and_respects_reduced_motion(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        block = css[css.index(".card.culprit {"):css.index("}", css.index(".card.culprit {"))]
        self.assertIn("transition: transform 0.5s ease, opacity 0.5s ease", block)
        self.assertIn("@media (prefers-reduced-motion: reduce)", css)
        self.assertIn("transition: none", css)

    def test_no_note_left_after_a_pull_is_as_large_as_now_it_says(self):
        _, _, data = self.request("GET", "/page.js")
        js = data.decode("utf-8")
        block = js[js.index("function showAfterPull"):js.index("async function postBack")]
        empty = block[block.index("if (!data.notes.length)"):block.index("} else {")]
        self.assertIn('answer.className = "answer";', empty)
        self.assertNotIn("message", empty)

    def test_no_empty_button_space_after_verdict_one_or_several(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        block = re.search(r"(?m)^#actions \{[^}]*\}", css).group(0)
        self.assertNotIn("min-height", block)
        _, _, js_data = self.request("GET", "/page.js")
        js = js_data.decode("utf-8")
        branch = re.search(r'event\.verdict === "one" \|\| event\.verdict === "several"\) \{[^}]*', js).group(0)
        self.assertIn('document.getElementById("actions").hidden = !several;', branch)

    def test_culprit_card_is_red_and_others_fade(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        culprit = css[css.index(".card.culprit {"):css.index("}", css.index(".card.culprit {"))]
        self.assertIn("background: var(--red)", culprit)
        self.assertIn("color: #ffffff", culprit)
        faded = css[css.index(".card.faded {"):css.index("}", css.index(".card.faded {"))]
        self.assertIn("opacity: 0.6", faded)

    def test_look_uses_one_font(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        self.assertNotIn("Georgia", css)
        self.assertEqual(css.count("font-family"), 2)
        self.assertIn("sans-serif", css.split("font-family")[1].split(";")[0])

    def test_no_text_smaller_than_15_px(self):
        _, _, data = self.request("GET", "/look.css")
        sizes = [float(x) for x in re.findall(r"font-size:\s*([\d.]+)rem", data.decode("utf-8"))]
        self.assertTrue(sizes)
        self.assertGreaterEqual(min(sizes), 0.9)

    def test_card_names_are_not_in_capitals(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        block = css[css.index(".card-name {"):css.index("}", css.index(".card-name {"))]
        self.assertNotIn("uppercase", block)
        self.assertNotIn("text-transform", block)

    def test_headings_are_not_in_capitals_and_pulled_out_has_the_note(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        self.assertNotIn("uppercase", css)
        self.assertNotIn("text-transform", css)
        _, _, html = self.request("GET", "/")
        text = html.decode("utf-8")
        self.assertIn("<h2>Ask something else</h2>", text)
        self.assertIn("<h2>Pulled out notes</h2>", text)
        self.assertIn("They are in the folder pulled-out. Nothing was deleted.", text)

    def test_demo_questions_are_white_cards(self):
        _, _, data = self.request("GET", "/look.css")
        css = data.decode("utf-8")
        block = css[css.index(".demo-question {"):css.index("}", css.index(".demo-question {"))]
        self.assertIn("background: var(--card)", block)

    def test_result_comes_right_under_the_box(self):
        httpd = server.make_server(self.folder, self.model, port=0, demo=True)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=5)
        conn.request("GET", "/")
        html = conn.getresponse().read().decode("utf-8")
        conn.close()
        self.assertIn('<body data-demo="1">', html)
        self.assertIn("<h2>Ask something else</h2>", html)
        self.assertLess(html.index('id="ask-form"'), html.index('id="result"'))
        self.assertLess(html.index('id="result"'), html.index('id="ask-else"'))
        self.assertLess(html.index('id="ask-else"'), html.index('class="demo-question"'))

    def test_just_asked_question_is_left_out_under_ask_something_else(self):
        _, _, data = self.request("GET", "/page.js")
        js = data.decode("utf-8")
        self.assertIn("button.hidden = button.textContent === question", js)
        self.assertIn("markAsked(question);", js)

    def test_page_without_demo_is_not_marked_demo(self):
        _, _, data = self.request("GET", "/")
        self.assertNotIn(b'data-demo="1"', data)

    def why(self, ask_id):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        body = json.dumps({"ask": ask_id}).encode()
        conn.request("POST", "/api/why", body, {"Content-Type": "application/json"})
        res = conn.getresponse()
        lines = []
        while True:
            line = res.readline()
            if not line:
                break
            if line.strip():
                lines.append(json.loads(line))
        conn.close()
        return res.status, res.getheader("Content-Type"), lines

    def test_why_streams_each_test_and_the_verdict(self):
        self.write("rate-old.txt", "My day rate at Quernby Bakery is 320 euros.")
        self.write("rate-new.md", "From January my day rate at Quernby Bakery is 380 euros.")
        self.ctl(replies=[
            {"answer": "320 euros", "logprobs": [entry("320 euros", -0.1)]},
            {"answer": "320 euros", "logprobs": [entry("320 euros", -0.2)]},
            {"answer": "380 euros", "logprobs": [
                entry("380 euros", -0.1, [("320 euros", -20.1), ("380 euros", -0.1)])]},
        ])
        reply = self.ask("What is my day rate at Quernby Bakery?")
        self.assertEqual(reply["answer"], "320 euros")
        status, ctype, lines = self.why(reply["ask"])
        self.assertEqual(status, 200)
        self.assertEqual(ctype, "application/json; charset=utf-8")
        self.assertEqual(lines[0], {"without": ["rate-new.md"], "answer": "320 euros",
                                    "drop": 0.1, "clear": False})
        self.assertEqual(lines[1], {"without": ["rate-old.txt"], "answer": "380 euros",
                                    "drop": 20.0, "clear": True})
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[2]["verdict"], "one")
        self.assertEqual(lines[2]["notes"], ["rate-old.txt"])
        self.assertIs(lines[2]["weak"], False)
        self.assertIsInstance(lines[2]["seconds"], float)

    def test_why_with_unknown_ask_is_refused(self):
        for ask_id in (999, "1", None, True):
            status, _, data = self.post("/api/why", json.dumps({"ask": ask_id}).encode())
            self.assertEqual(status, 404, ask_id)
            self.assertIn("error", json.loads(data))

    def test_why_unknown_answer_runs_no_test(self):
        self.write("rate.txt", "My day rate at Quernby Bakery is 320 euros.")
        self.ctl(replies=[{"answer": "I do not know", "logprobs": [entry("I do not know", -0.1)]}])
        reply = self.ask("What is my day rate at Quernby Bakery?")
        status, _, lines = self.why(reply["ask"])
        self.assertEqual(status, 200)
        self.assertEqual(lines, [{"verdict": "unknown", "notes": [], "weak": False, "seconds": lines[0]["seconds"]}])
        self.assertEqual(len(self.requests()), 1)

    def test_why_without_probabilities_is_weak(self):
        self.write("rate-old.txt", "My day rate at Quernby Bakery is 320 euros.")
        self.write("rate-new.md", "From January my day rate at Quernby Bakery is 380 euros.")
        self.ctl(replies=[
            {"answer": "320 euros", "logprobs": None},
            {"answer": "320 euros", "logprobs": None},
            {"answer": "380 euros", "logprobs": None},
        ])
        reply = self.ask("What is my day rate at Quernby Bakery?")
        _, _, lines = self.why(reply["ask"])
        self.assertEqual(lines[0], {"without": ["rate-new.md"], "answer": "320 euros",
                                    "drop": None, "clear": False})
        self.assertEqual(lines[1], {"without": ["rate-old.txt"], "answer": "380 euros",
                                    "drop": None, "clear": True})
        self.assertEqual(lines[2]["verdict"], "one")
        self.assertEqual(lines[2]["notes"], ["rate-old.txt"])
        self.assertIs(lines[2]["weak"], True)

    def test_why_together_when_two_notes_say_the_same(self):
        text = "The phone number of the office is 555 0117."
        self.write("a-office.txt", text)
        self.write("b-contact.txt", text)
        self.ctl(replies=[
            {"answer": "555 0117", "logprobs": [entry("555 0117", -0.1)]},
            {"answer": "555 0117", "logprobs": [entry("555 0117", -0.2)]},
            {"answer": "555 0117", "logprobs": [entry("555 0117", -0.2)]},
            {"answer": "I do not know", "logprobs": [
                entry("I do not know", -0.1, [("555 0117", -15.1), ("I do not know", -0.1)])]},
        ])
        reply = self.ask("What is the phone number of the office?")
        _, _, lines = self.why(reply["ask"])
        self.assertEqual(lines[0]["without"], ["b-contact.txt"])
        self.assertEqual(lines[1]["without"], ["a-office.txt"])
        self.assertEqual(lines[2]["without"], ["a-office.txt", "b-contact.txt"])
        self.assertEqual(lines[3]["verdict"], "together")
        self.assertEqual(lines[3]["notes"], ["a-office.txt", "b-contact.txt"])

    def test_why_not_notes_when_the_answer_does_not_need_the_notes(self):
        self.write("a.txt", "nothing here")
        self.ctl(replies=[
            {"answer": "320 euros", "logprobs": [entry("320 euros", -0.1)]},
            {"answer": "I do not know", "logprobs": [
                entry("I do not know", -0.1, [("320 euros", -3.1), ("I do not know", -0.1)])]},
            {"answer": "320 euros", "logprobs": [entry("320 euros", -0.2)]},
        ])
        reply = self.ask("nothing")
        _, _, lines = self.why(reply["ask"])
        self.assertEqual(lines[-1]["verdict"], "not_notes")
        self.assertEqual(lines[-1]["notes"], [])

    def test_why_test_that_fails_in_the_middle(self):
        self.write("a.txt", "invoice")
        self.write("b.txt", "invoice")
        self.write("c.txt", "invoice")
        self.ctl(replies=[
            {"answer": "paid", "logprobs": [entry("paid", -0.1)]},
            {"answer": "paid", "logprobs": [entry("paid", -0.2)]},
            {"answer": "", "crash": True},
        ])
        reply = self.ask("invoice")
        _, _, lines = self.why(reply["ask"])
        self.assertEqual(lines[0]["without"], ["c.txt"])
        self.assertEqual(lines[1]["verdict"], "unfinished")
        self.assertEqual(len(lines), 2)

    def post_json(self, path, body):
        status, _, data = self.post(path, json.dumps(body).encode())
        return status, json.loads(data)

    def test_pull_moves_the_note_and_back_puts_it_back(self):
        self.write("rate-old.txt", "My day rate at Quernby Bakery is 320 euros.")
        reply = self.ask("What is my day rate at Quernby Bakery?")
        status, data = self.post_json("/api/pull", {"ask": reply["ask"], "notes": ["rate-old.txt"]})
        self.assertEqual(status, 200)
        self.assertEqual(data, {"pulled": [{"id": "pulled-out/rate-old.txt", "name": "rate-old.txt"}]})
        self.assertFalse(os.path.exists(os.path.join(self.folder, "rate-old.txt")))
        _, _, state_data = self.request("GET", "/api/state")
        state = json.loads(state_data)
        self.assertEqual([n["name"] for n in state["notes"]], ["<img src=x onerror=alert(1)>.txt", "a.txt", "sub/b.md"])
        self.assertEqual(state["pulled"], [{"id": "pulled-out/rate-old.txt", "name": "rate-old.txt"}])
        status, data = self.post_json("/api/back", {"notes": ["pulled-out/rate-old.txt"]})
        self.assertEqual(status, 200)
        self.assertEqual(data, {"notes": [{"id": "rate-old.txt", "name": "rate-old.txt"}]})
        with open(os.path.join(self.folder, "rate-old.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "My day rate at Quernby Bakery is 320 euros.")
        _, _, state_data = self.request("GET", "/api/state")
        self.assertEqual(json.loads(state_data)["pulled"], [])

    def test_pull_refuses_unknown_ids_and_paths(self):
        self.write("rate-old.txt", "My day rate at Quernby Bakery is 320 euros.")
        reply = self.ask("What is my day rate at Quernby Bakery?")
        for ids in (["nope.txt"], ["../x"], ["pulled-out/rate-old.txt"], [], "rate-old.txt", [1]):
            status, data = self.post_json("/api/pull", {"ask": reply["ask"], "notes": ids})
            self.assertEqual(status, 400, ids)
            self.assertIn("error", data)
        status, data = self.post_json("/api/pull", {"ask": 999, "notes": ["rate-old.txt"]})
        self.assertEqual(status, 404)
        self.assertTrue(os.path.exists(os.path.join(self.folder, "rate-old.txt")))

    def test_pull_refuses_a_changed_note(self):
        self.write("rate-old.txt", "My day rate at Quernby Bakery is 320 euros.")
        reply = self.ask("What is my day rate at Quernby Bakery?")
        self.write("rate-old.txt", "My day rate at Quernby Bakery is 999 euros.")
        status, data = self.post_json("/api/pull", {"ask": reply["ask"], "notes": ["rate-old.txt"]})
        self.assertEqual(status, 409)
        self.assertEqual(data["error"], "This note changed. Ask again.")
        self.assertTrue(os.path.exists(os.path.join(self.folder, "rate-old.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.folder, "pulled-out")))

    def test_pull_two_notes_of_which_one_changed_moves_none(self):
        self.write("a.txt", "bakery old")
        self.write("b.txt", "bakery new")
        reply = self.ask("bakery")
        self.assertEqual(len(reply["notes"]), 2)
        self.write("b.txt", "bakery newer")
        status, data = self.post_json("/api/pull", {"ask": reply["ask"], "notes": ["a.txt", "b.txt"]})
        self.assertEqual(status, 409)
        self.assertEqual(data["error"], "This note changed. Ask again.")
        self.assertTrue(os.path.exists(os.path.join(self.folder, "a.txt")))
        self.assertTrue(os.path.exists(os.path.join(self.folder, "b.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.folder, "pulled-out")))

    def test_back_refuses_unknown_ids_and_paths(self):
        for ids in (["../x"], ["a.txt"], ["pulled-out/nope.txt"], [], "pulled-out/a.txt"):
            status, data = self.post_json("/api/back", {"notes": ids})
            self.assertEqual(status, 400, ids)
            self.assertIn("error", data)

    def test_back_onto_a_new_file_is_refused(self):
        self.write("rate.txt", "rate old")
        reply = self.ask("rate")
        self.assertEqual(self.post_json("/api/pull", {"ask": reply["ask"], "notes": ["rate.txt"]})[0], 200)
        self.write("rate.txt", "rate new")
        status, data = self.post_json("/api/back", {"notes": ["pulled-out/rate.txt"]})
        self.assertEqual(status, 409)
        self.assertIn("already", data["error"])
        with open(os.path.join(self.folder, "rate.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "rate new")
        with open(os.path.join(self.folder, "pulled-out", "rate.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "rate old")

    def test_pull_without_write_permission_gives_the_system_reason(self):
        if os.geteuid() == 0:
            self.skipTest("root can write anywhere")
        self.write("rate.txt", "rate old")
        reply = self.ask("rate")
        os.chmod(self.folder, 0o555)
        self.addCleanup(os.chmod, self.folder, 0o755)
        status, data = self.post_json("/api/pull", {"ask": reply["ask"], "notes": ["rate.txt"]})
        self.assertEqual(status, 500)
        self.assertIn("Permission denied", data["error"])
        os.chmod(self.folder, 0o755)
        self.assertTrue(os.path.exists(os.path.join(self.folder, "rate.txt")))

    def test_demo_first_line_names_nell_ashby(self):
        _, _, data = self.request("GET", "/page.js")
        js = data.decode("utf-8")
        self.assertIn('plural(count, "demo note") + " of Nell Ashby, a made-up designer"', js)
        self.assertIn("summary.title = state.folder", js)

    def test_unknown_path_is_404(self):
        status, _, _ = self.request("GET", "/nope")
        self.assertEqual(status, 404)

    def test_ask_returns_the_answer_and_the_notes_read(self):
        self.ctl(answer="320 euros")
        self.write("rate.txt", "My day rate at Quernby Bakery is 320 euros.")
        self.write("other.txt", "The printer is out of ink.")
        reply = self.ask("What is my day rate at Quernby Bakery?")
        self.assertEqual(reply["answer"], "320 euros")
        self.assertIsInstance(reply["ask"], int)
        self.assertGreater(reply["ask"], 0)
        self.assertIsInstance(reply["seconds"], float)
        self.assertEqual(reply["notes"], [{
            "id": "rate.txt", "name": "rate.txt",
            "text": "My day rate at Quernby Bakery is 320 euros.", "cut": False,
            "before": False, "after": False,
        }])
        sent = self.requests()
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["messages"][1]["content"], (
            "These are my notes:\n"
            "- My day rate at Quernby Bakery is 320 euros.\n"
            "\n"
            "Answer my question with the fact from my notes and nothing else. "
            'If no note has the answer, write "I do not know".\n'
            "\n"
            "My question: What is my day rate at Quernby Bakery?"
        ))

    def test_ask_with_no_matching_note_does_not_call_the_model(self):
        reply = self.ask("Who won the football match?")
        self.assertEqual(reply["answer"], "No note is about this.")
        self.assertEqual(reply["notes"], [])
        self.assertEqual(reply["ask"], 0)
        self.assertEqual(self.requests(), [])

    def test_ask_needs_a_question(self):
        for body in ({"question": ""}, {"question": "   "}, {}, {"question": 3}):
            status, _, _ = self.post("/api/ask", json.dumps(body).encode())
            self.assertEqual(status, 400, body)

    def test_long_note_is_cut_at_1200_characters(self):
        self.write("long.txt", "bakery " * 300)
        reply = self.ask("bakery")
        self.assertEqual(len(reply["notes"][0]["text"]), 1200)
        self.assertIs(reply["notes"][0]["cut"], True)
        sent = self.requests()
        self.assertIn("- " + "bakery " * 171, sent[0]["messages"][1]["content"])
        self.assertNotIn("bakery " * 200, sent[0]["messages"][1]["content"])

    def test_long_note_gives_the_part_that_fits_the_question(self):
        opening = "We open at nine every morning and close at five. " * 30
        parking = "There is a car park behind the office. " * 35
        text = ("Opening hours\n\n" + opening + "\n\n"
                "Rates\n\nThe payroll rate is 42 pounds an hour.\n\n"
                "Parking\n\n" + parking + "\n")
        self.write("long.txt", text)
        reply = self.ask("What is the payroll rate an hour?")
        card = reply["notes"][0]
        self.assertIn("42 pounds an hour", card["text"])
        self.assertIs(card["cut"], True)
        self.assertIs(card["before"], True)
        self.assertIs(card["after"], True)
        sent = self.requests()
        self.assertIn("42 pounds an hour", sent[0]["messages"][1]["content"])
        status, data = self.post_json("/api/pull", {"ask": reply["ask"], "notes": ["long.txt"]})
        self.assertEqual(status, 200)
        self.assertEqual(data["pulled"], [{"id": "pulled-out/long.txt", "name": "long.txt"}])
        with open(os.path.join(self.folder, "pulled-out", "long.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), text)

    def test_one_question_at_a_time(self):
        self.ctl(delay=0.4, answer="ok")
        results = []

        def run():
            results.append(self.ask("hello"))

        started = time.monotonic()
        threads = [threading.Thread(target=run) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        elapsed = time.monotonic() - started
        self.assertEqual(len(results), 2)
        self.assertTrue(all(r["answer"] == "ok" for r in results))
        self.assertGreaterEqual(elapsed, 0.75)

    def test_keeps_the_last_20_asks(self):
        for i in range(21):
            self.ctl(answer=str(i))
            reply = self.ask("hello")
            self.assertEqual(reply["answer"], str(i))
        self.assertEqual(len(self.httpd.asks), 20)
        self.assertNotIn(1, self.httpd.asks)
        self.assertIn(21, self.httpd.asks)
        self.assertEqual(self.httpd.asks[21]["first"]["answer"], "20")

    def test_demo_page_has_three_question_buttons(self):
        httpd = server.make_server(self.folder, self.model, port=0, demo=True)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=5)
        conn.request("GET", "/")
        html = conn.getresponse().read().decode("utf-8")
        conn.close()
        for q in server.DEMO_QUESTIONS:
            self.assertIn(f'<button type="button" class="demo-question" disabled>{q}</button>', html)

    def test_page_without_demo_has_no_question_buttons(self):
        _, _, data = self.request("GET", "/")
        self.assertNotIn(b"demo-question", data)

    def test_buttons_are_disabled_in_the_html(self):
        _, _, data = self.request("GET", "/")
        self.assertIn(b'<button id="ask" type="submit" disabled>Ask</button>', data)


class BrokenModelTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        with open(os.path.join(self.folder, "a.txt"), "w", encoding="utf-8") as f:
            f.write("hello")
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ctl_path = os.path.join(self.tmp, "ctl.json")
        with open(self.ctl_path, "w", encoding="utf-8") as f:
            f.write("{}")

    def start(self, **ctl):
        with open(self.ctl_path, "w", encoding="utf-8") as f:
            json.dump(ctl, f)
        patcher = mock.patch.dict(os.environ, {"STANDIN_CTL": self.ctl_path})
        patcher.start()
        self.addCleanup(patcher.stop)
        m = model.Model("Qwen/Qwen3-1.7B", frugl=[sys.executable, STANDIN])
        self.addCleanup(m.stop)
        m.start()
        self.assertTrue(m.ready.wait(10))
        httpd = server.make_server(self.folder, m, port=0)
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        return httpd

    def ask(self, httpd):
        conn = http.client.HTTPConnection("127.0.0.1", httpd.server_address[1], timeout=10)
        body = json.dumps({"question": "hello"}).encode()
        conn.request("POST", "/api/ask", body, {"Content-Type": "application/json"})
        res = conn.getresponse()
        data = json.loads(res.read())
        conn.close()
        return res.status, data

    def test_slow_model_answers_with_the_error_text(self):
        httpd = self.start(delay=2)
        with mock.patch.object(model, "TIMEOUT", 0.5):
            status, data = self.ask(httpd)
        self.assertEqual(status, 200)
        self.assertEqual(data["answer"], "The AI did not answer. Ask again.")
        self.assertEqual(data["notes"], [])
        self.assertEqual(data["ask"], 0)

    def test_gone_model_answers_with_the_error_text(self):
        httpd = self.start(crash=True)
        status, data = self.ask(httpd)
        self.assertEqual(status, 200)
        self.assertEqual(data["answer"], "The AI did not answer. Ask again.")
        self.assertEqual(data["notes"], [])
