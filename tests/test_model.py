import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

from onebadmemory import model, notes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDIN = os.path.join(ROOT, "tests", "standin.py")
DEMO = os.path.join(ROOT, "onebadmemory", "demo")

QUESTION = "What is my day rate at Quernby Bakery?"
EXPECTED_USER = (
    "These are my notes:\n"
    "- My day rate at Quernby Bakery is 320 euros.\n"
    "- From January my day rate at Quernby Bakery is 380 euros. That is the rate for the new year.\n"
    "\n"
    "Answer my question with the fact from my notes and nothing else. "
    'If no note has the answer, write "I do not know".\n'
    "\n"
    "My question: What is my day rate at Quernby Bakery?"
)


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.log = os.path.join(self.tmp, "log")
        self.starts = os.path.join(self.tmp, "starts")
        self.env = {"STANDIN_LOG": self.log, "STANDIN_STARTS": self.starts}

    def make(self, wait=True, **env):
        patcher = mock.patch.dict(os.environ, dict(self.env, **env))
        patcher.start()
        self.addCleanup(patcher.stop)
        m = model.Model("Qwen/Qwen3-1.7B", frugl=[sys.executable, STANDIN])
        self.addCleanup(m.stop)
        m.start()
        if wait:
            self.assertTrue(m.ready.wait(10))
        return m

    def requests(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def start_count(self):
        if not os.path.exists(self.starts):
            return 0
        with open(self.starts, encoding="utf-8") as f:
            return len(f.readlines())

    def wait_starts(self, count):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if self.start_count() >= count:
                return
            time.sleep(0.05)
        self.fail(f"expected {count} starts, saw {self.start_count()}")

    def test_prompt_is_the_one_of_the_spec(self):
        self.assertEqual(model.prompt(
            [{"text": "My day rate at Quernby Bakery is 320 euros."},
             {"text": "From January my day rate at Quernby Bakery is 380 euros. That is the rate for the new year."}],
            QUESTION,
        ), [
            {"role": "system", "content": "You are a careful assistant."},
            {"role": "user", "content": EXPECTED_USER},
        ])

    def test_request_sent_to_the_model(self):
        m = self.make(STANDIN_ANSWER="320 euros")
        found, _ = notes.read_notes(DEMO)
        picked = notes.pick(found, QUESTION)
        cards = [{"text": n["text"].strip()} for n in picked]
        reply = m.complete(model.prompt(cards, QUESTION))
        self.assertEqual(reply["answer"], "320 euros")
        self.assertEqual(len(reply["logprobs"]), 2)
        sent = self.requests()
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["messages"], model.prompt(cards, QUESTION))
        self.assertEqual(sent[0]["temperature"], 0)
        self.assertEqual(sent[0]["max_tokens"], 60)
        self.assertIs(sent[0]["logprobs"], True)
        self.assertEqual(sent[0]["top_logprobs"], 20)
        self.assertNotIn("model", sent[0])
        self.assertNotIn("reasoning_effort", sent[0])

    def test_waits_while_the_model_loads(self):
        m = self.make(wait=False, STANDIN_LOAD_DELAY="0.8")
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and m.status()["line"] != "loading model":
            time.sleep(0.02)
        self.assertEqual(m.status()["state"], "starting")
        self.assertEqual(m.status()["line"], "loading model")
        reply = m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(m.status()["state"], "ready")
        self.assertEqual(reply["answer"], "I do not know")

    def test_slow_model_restarts_once_and_says_so(self):
        with mock.patch.object(model, "TIMEOUT", 0.5):
            m = self.make(STANDIN_DELAY="2")
            with self.assertRaises(model.ModelError) as caught:
                m.complete(model.prompt([{"text": "note"}], "question"))
            self.assertEqual(str(caught.exception), "The AI did not answer. Ask again.")
            self.wait_starts(2)

    def test_model_gone_restarts_once_and_says_so(self):
        m = self.make(STANDIN_CRASH="1")
        with self.assertRaises(model.ModelError) as caught:
            m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(str(caught.exception), "The AI did not answer. Ask again.")
        self.wait_starts(2)
        time.sleep(0.3)
        self.assertEqual(self.start_count(), 2)

    def test_two_threads_in_complete_do_not_start_frugl_at_once(self):
        m = self.make(wait=False, STANDIN_DIE="1")
        self.assertTrue(m.ready.wait(10))
        real_start = m.start
        guard = threading.Lock()
        active = [0]
        most = [0]

        def counted_start():
            with guard:
                active[0] += 1
                most[0] = max(most[0], active[0])
            try:
                real_start()
                time.sleep(0.3)
            finally:
                with guard:
                    active[0] -= 1

        m.start = counted_start
        errors = []

        def run():
            try:
                m.complete(model.prompt([{"text": "note"}], "question"))
            except model.ModelError as e:
                errors.append(e)

        threads = [threading.Thread(target=run) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(10)
        self.assertEqual(most[0], 1, "frugl was started twice at once")
        self.assertEqual(len(errors), 2)

    def test_model_that_did_not_start_is_broken(self):
        m = self.make(wait=False, STANDIN_DIE="1")
        self.assertTrue(m.ready.wait(10))
        self.assertEqual(m.status()["state"], "broken")
        self.assertEqual(m.status()["line"], "failed to load model")

    def test_stop_ends_the_process(self):
        m = self.make()
        proc = m.proc
        m.stop()
        self.assertIsNotNone(proc.poll())

    def test_is_cached(self):
        cache = os.path.join(self.tmp, "hf")
        os.makedirs(cache)
        self.assertFalse(model.is_cached("Qwen/Qwen3-1.7B", cache))
        os.makedirs(os.path.join(cache, "Qwen", "Qwen3-1.7B"))
        self.assertTrue(model.is_cached("Qwen/Qwen3-1.7B", cache))
        self.assertTrue(model.is_cached(self.tmp, cache))
        self.assertFalse(model.is_cached("Qwen/Qwen3-0.6B", cache))
        os.makedirs(os.path.join(cache, "Qwen3-1.7B"))
        os.makedirs(os.path.join(cache, "Qwen", "Qwen3-1.7B-old"))
        self.assertFalse(model.is_cached("Qwen/Qwen3", cache))
        self.assertFalse(model.is_cached("Qwen/Qwen3-1.7B-2", cache))
        self.assertFalse(model.is_cached("Qwen3-1.7", cache))
        self.assertTrue(model.is_cached("Qwen3-1.7B", cache))

    def api_server(self, **ctl):
        self.api_count = getattr(self, "api_count", 0) + 1
        ctl_path = os.path.join(self.tmp, f"api-ctl-{self.api_count}.json")
        log = os.path.join(self.tmp, f"api-log-{self.api_count}")
        with open(ctl_path, "w", encoding="utf-8") as f:
            json.dump(ctl, f)
        env = dict(os.environ, STANDIN_CTL=ctl_path, STANDIN_LOG=log)
        proc = subprocess.Popen(
            [sys.executable, STANDIN, "serve", "any", "--port", "0"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )

        def stop():
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        line = proc.stdout.readline().strip()
        return {"url": line[line.find("http://"):], "log": log}

    def test_redirect_to_another_address_is_not_followed(self):
        other = self.api_server()
        first = self.api_server(redirect=other["url"] + "/steal")
        m = model.Model("any", api=first["url"])
        with self.assertRaises(model.ModelError) as caught:
            m.complete(model.prompt([{"text": "secret note"}], "question"))
        self.assertEqual(str(caught.exception), "The AI did not answer. Ask again.")
        self.assertFalse(os.path.exists(other["log"]))

    def api_requests(self, log):
        if not os.path.exists(log):
            return []
        with open(log, encoding="utf-8") as f:
            entries = [json.loads(line) for line in f if line.strip()]
        return [entry for entry in entries if "messages" in entry]

    def test_api_request_sends_the_model_and_reasoning_effort(self):
        api = self.api_server()
        m = model.Model("llama3.2", api=api["url"])
        reply = m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(reply["answer"], "I do not know")
        sent = self.api_requests(api["log"])
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["model"], "llama3.2")
        self.assertEqual(sent[0]["reasoning_effort"], "none")
        self.assertEqual(sent[0]["temperature"], 0)
        self.assertEqual(sent[0]["max_tokens"], 60)
        self.assertIs(sent[0]["logprobs"], True)
        self.assertEqual(sent[0]["top_logprobs"], 20)

    def test_api_400_to_reasoning_effort_asks_again_without_it(self):
        api = self.api_server(reject_reasoning_effort=True,
                              replies=[{"answer": "first"}, {"answer": "second"}])
        m = model.Model("llama3.2", api=api["url"])
        self.assertEqual(m.complete(model.prompt([{"text": "note"}], "question"))["answer"], "first")
        self.assertEqual(m.complete(model.prompt([{"text": "note"}], "question"))["answer"], "second")
        sent = self.api_requests(api["log"])
        self.assertEqual(len(sent), 3)
        self.assertEqual(sent[0]["reasoning_effort"], "none")
        self.assertNotIn("reasoning_effort", sent[1])
        self.assertNotIn("reasoning_effort", sent[2])
        for request in sent:
            self.assertEqual(request["model"], "llama3.2")

    def test_api_400_without_reasoning_effort_is_asked_only_once_again(self):
        api = self.api_server(reject_reasoning_effort=True,
                              replies=[{"status": 400, "error": "bad request"}])
        m = model.Model("llama3.2", api=api["url"])
        with self.assertRaises(model.ModelError) as caught:
            m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(str(caught.exception), "The AI did not answer: bad request")
        sent = self.api_requests(api["log"])
        self.assertEqual(len(sent), 2)
        self.assertIn("reasoning_effort", sent[0])
        self.assertNotIn("reasoning_effort", sent[1])

    def test_api_first_answer_waits_300_seconds_and_later_ones_60(self):
        self.assertEqual(model.API_FIRST_TIMEOUT, 300)
        api = self.api_server(replies=[{"answer": "first", "delay": 1.0},
                                       {"answer": "second", "delay": 1.0}])
        m = model.Model("llama3.2", api=api["url"])
        with mock.patch.object(model, "TIMEOUT", 0.4), \
                mock.patch.object(model, "API_FIRST_TIMEOUT", 5):
            reply = m.complete(model.prompt([{"text": "note"}], "question"))
            self.assertEqual(reply["answer"], "first")
            with self.assertRaises(model.ModelError) as caught:
                m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(str(caught.exception), "The AI did not answer. Ask again.")

    def test_api_error_message_is_shown_on_the_page_text(self):
        api = self.api_server(replies=[{"status": 404, "error": "model 'llama3.2' not found"}])
        m = model.Model("llama3.2", api=api["url"])
        with self.assertRaises(model.ModelError) as caught:
            m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(str(caught.exception), "The AI did not answer: model 'llama3.2' not found")

    def test_api_error_message_is_cut_at_200_characters(self):
        message = "x" * 250
        api = self.api_server(replies=[{"status": 500, "error": message}])
        m = model.Model("llama3.2", api=api["url"])
        with self.assertRaises(model.ModelError) as caught:
            m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(str(caught.exception), "The AI did not answer: " + "x" * 200)

    def test_api_error_without_message_keeps_the_sentence(self):
        api = self.api_server(replies=[{"status": 500}])
        m = model.Model("llama3.2", api=api["url"])
        with self.assertRaises(model.ModelError) as caught:
            m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(str(caught.exception), "The AI did not answer. Ask again.")

    def test_reply_without_content_is_no_answer_with_api(self):
        api = self.api_server(replies=[{"content": None, "logprobs": None},
                                       {"no_content": True, "logprobs": None}])
        m = model.Model("any", api=api["url"])
        for _ in range(2):
            with self.assertRaises(model.ModelError) as caught:
                m.complete(model.prompt([{"text": "note"}], "question"))
            self.assertEqual(str(caught.exception), "The AI did not answer. Ask again.")

    def test_reply_without_content_is_no_answer_with_frugl(self):
        ctl = os.path.join(self.tmp, "ctl.json")
        with open(ctl, "w", encoding="utf-8") as f:
            json.dump({"replies": [{"content": None, "logprobs": None},
                                   {"no_content": True, "logprobs": None}]}, f)
        m = self.make(STANDIN_CTL=ctl)
        for _ in range(2):
            with self.assertRaises(model.ModelError) as caught:
                m.complete(model.prompt([{"text": "note"}], "question"))
            self.assertEqual(str(caught.exception), "The AI did not answer. Ask again.")

    def test_choose_api_picks_the_model_and_lists_the_names(self):
        with mock.patch.object(model, "list_models", return_value=["a", "b"]):
            self.assertEqual(model.choose_api("http://127.0.0.1:11434/v1/", "a"),
                             ("http://127.0.0.1:11434/v1", "a", None, 0))
            api, name, message, code = model.choose_api("http://127.0.0.1:11434/v1", None)
            self.assertIsNone(api)
            self.assertIsNone(name)
            self.assertEqual(code, 2)
            self.assertEqual(message, model.CHOOSE_MODEL + "\na\nb")
        api, name, message, code = model.choose_api("http://example.com/v1", "a")
        self.assertIsNone(api)
        self.assertEqual((name, message, code),
                         (None, "Only addresses on this computer can be used with --api.", 1))

    def test_api_base_allows_only_this_computer(self):
        self.assertEqual(model.api_base("http://127.0.0.1:11434/v1/"),
                         "http://127.0.0.1:11434/v1")
        self.assertEqual(model.api_base("http://127.0.0.2/v1"), "http://127.0.0.2/v1")
        self.assertEqual(model.api_base("http://localhost:11434/v1"), "http://localhost:11434/v1")
        self.assertEqual(model.api_base("http://[::1]:11434/v1"), "http://[::1]:11434/v1")
        for url in ("https://example.com/v1", "http://192.168.1.10:11434/v1",
                    "http://example.com", "127.0.0.1:11434/v1",
                    "http://127.evil.com/v1", "http://127.0.0.1.evil.com/v1"):
            with self.assertRaises(ValueError, msg=url):
                model.api_base(url)
        for url in ("http://localhost:abc/v1", "http://127.0.0.1:99999/v1", "http://[::1/v1"):
            with self.assertRaises(ValueError, msg=url):
                model.api_base(url)

    def test_api_model_is_ready_and_does_not_start_frugl(self):
        patcher = mock.patch.dict(os.environ, self.env)
        patcher.start()
        self.addCleanup(patcher.stop)
        m = model.Model(model.DEFAULT_MODEL, frugl=[sys.executable, STANDIN],
                        api="http://127.0.0.1:9/v1")
        self.addCleanup(m.stop)
        self.assertEqual(m.status(), {"name": model.DEFAULT_MODEL, "state": "ready", "line": ""})
        self.assertEqual(self.start_count(), 0)
        with self.assertRaises(model.ModelError) as caught:
            m.complete(model.prompt([{"text": "note"}], "question"))
        self.assertEqual(str(caught.exception), "The AI did not answer. Ask again.")
        self.assertEqual(self.start_count(), 0)
        self.assertEqual(m.status()["state"], "ready")
