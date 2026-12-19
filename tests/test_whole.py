import http.client
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from urllib.parse import urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDIN = os.path.join(ROOT, "tests", "standin.py")
DEMO = os.path.join(ROOT, "onebadmemory", "demo")


def entry(token, logprob, top=None):
    options = top if top is not None else [(token, logprob)]
    return {"token": token, "logprob": logprob,
            "top_logprobs": [{"token": t, "logprob": l} for t, l in options]}


class WholeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.bindir = os.path.join(self.tmp, "bin")
        os.makedirs(self.bindir)
        self.count = 0

    def make_frugl(self):
        path = os.path.join(self.bindir, "frugl")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f'#!/bin/sh\nexec "{sys.executable}" "{STANDIN}" "$@"\n')
        os.chmod(path, 0o755)
        return path

    def start(self, args, env_extra=None, wait=True):
        self.count += 1
        ctl = os.path.join(self.tmp, f"ctl-{self.count}.json")
        with open(ctl, "w", encoding="utf-8") as f:
            f.write("{}")
        p = {
            "proc": None,
            "ctl": ctl,
            "log": os.path.join(self.tmp, f"log-{self.count}"),
            "pid": os.path.join(self.tmp, f"pid-{self.count}"),
            "starts": os.path.join(self.tmp, f"starts-{self.count}"),
        }
        env = dict(os.environ)
        env.update({
            "HOME": self.home, "PATH": self.bindir,
            "STANDIN_CTL": p["ctl"], "STANDIN_LOG": p["log"],
            "STANDIN_PID": p["pid"], "STANDIN_STARTS": p["starts"],
        })
        env.update(env_extra or {})
        p["proc"] = subprocess.Popen(
            [sys.executable, "-m", "onebadmemory"] + args,
            cwd=ROOT, env=env, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.stop, p)
        if wait:
            line = self.address(p["proc"])
            p["port"] = urlsplit(line).port
        return p

    def address(self, proc):
        timer = threading.Timer(10, proc.kill)
        timer.start()
        try:
            line = ""
            while "http://" not in line:
                chunk = proc.stdout.readline()
                if not chunk:
                    break
                line += chunk
        finally:
            timer.cancel()
        self.assertIn("http://", line, line)
        return line[line.find("http://"):].strip()

    def stop(self, p):
        proc = p["proc"]
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            try:
                stream.close()
            except OSError:
                pass
        child = self.child_pid(p, wait=0.2)
        if child is not None and self.alive(child):
            try:
                os.kill(child, signal.SIGKILL)
            except OSError:
                pass

    def child_pid(self, p, wait=5):
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            try:
                with open(p["pid"], encoding="utf-8") as f:
                    return int(f.read().strip())
            except (OSError, ValueError):
                time.sleep(0.02)
        return None

    def alive(self, pid):
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True

    def wait_dead(self, pid, timeout=5):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not self.alive(pid):
                return True
            time.sleep(0.05)
        return not self.alive(pid)

    def ctl(self, p, **values):
        with open(p["ctl"], "w", encoding="utf-8") as f:
            json.dump(values, f)

    def requests(self, p):
        if not os.path.exists(p["log"]):
            return []
        with open(p["log"], encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def get(self, p, path):
        conn = http.client.HTTPConnection("127.0.0.1", p["port"], timeout=10)
        conn.request("GET", path)
        res = conn.getresponse()
        data = res.read()
        conn.close()
        return res.status, data

    def post(self, p, path, body):
        conn = http.client.HTTPConnection("127.0.0.1", p["port"], timeout=20)
        conn.request("POST", path, json.dumps(body).encode(),
                     {"Content-Type": "application/json"})
        res = conn.getresponse()
        raw = res.read()
        conn.close()
        return res.status, json.loads(raw)

    def why(self, p, ask_id):
        conn = http.client.HTTPConnection("127.0.0.1", p["port"], timeout=20)
        conn.request("POST", "/api/why", json.dumps({"ask": ask_id}).encode(),
                     {"Content-Type": "application/json"})
        res = conn.getresponse()
        lines = []
        while True:
            line = res.readline()
            if not line:
                break
            if line.strip():
                lines.append(json.loads(line))
        conn.close()
        return res.status, lines

    def state(self, p):
        status, data = self.get(p, "/api/state")
        self.assertEqual(status, 200)
        return json.loads(data)

    def wait_ready(self, p):
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            if self.state(p)["model"]["state"] == "ready":
                return
            time.sleep(0.02)
        self.fail("the model did not become ready")

    def write(self, folder, rel, data):
        path = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        mode = "wb" if isinstance(data, bytes) else "w"
        kwargs = {} if isinstance(data, bytes) else {"encoding": "utf-8"}
        with open(path, mode, **kwargs) as f:
            f.write(data)
        return path

    def read_bytes(self, path):
        with open(path, "rb") as f:
            return f.read()

    def test_the_whole_demo_over_http(self):
        self.make_frugl()
        p = self.start(["--demo", "--yes"])
        self.wait_ready(p)
        state = self.state(p)
        self.assertEqual(len(state["notes"]), 15)
        self.assertEqual(state["model"]["state"], "ready")
        folder = state["folder"]
        status, page = self.get(p, "/")
        self.assertEqual(status, 200)
        self.assertIn(b'data-demo="1"', page)

        # Question 1: the old rate note turns red, the pull makes the new rate come.
        self.ctl(p, answer="320 euros")
        status, reply = self.post(p, "/api/ask", {"question": "What is my day rate at Quernby Bakery?"})
        self.assertEqual(status, 200)
        self.assertEqual(reply["answer"], "320 euros")
        ids = [n["id"] for n in reply["notes"]]
        self.assertEqual(sorted(ids), ["quernby-boxes.txt", "quernby-contact.md", "quernby-new-rate.md",
                                       "quernby-old-rate.txt", "quernby-van.txt"])
        replies = []
        for note_id in reversed(ids):
            if note_id == "quernby-old-rate.txt":
                replies.append({"answer": "380 euros", "logprobs": [
                    entry("380 euros", -0.1, [("320 euros", -20.1), ("380 euros", -0.1)])]})
            else:
                replies.append({"answer": "320 euros", "logprobs": [entry("320 euros", -0.2)]})
        self.ctl(p, replies=replies)
        status, lines = self.why(p, reply["ask"])
        self.assertEqual(status, 200)
        self.assertEqual(lines[-1]["verdict"], "one")
        self.assertEqual(lines[-1]["notes"], ["quernby-old-rate.txt"])
        status, pulled = self.post(p, "/api/pull",
                                   {"ask": reply["ask"], "notes": ["quernby-old-rate.txt"]})
        self.assertEqual(status, 200)
        self.assertEqual(pulled, {"pulled": [{"id": "pulled-out/quernby-old-rate.txt",
                                              "name": "quernby-old-rate.txt"}]})
        state = self.state(p)
        self.assertEqual(len(state["notes"]), 14)
        self.assertEqual(len(state["pulled"]), 1)
        self.ctl(p, answer="380 euros")
        status, reply = self.post(p, "/api/ask", {"question": "What is my day rate at Quernby Bakery?"})
        self.assertEqual(reply["answer"], "380 euros")
        self.assertEqual(sorted(n["id"] for n in reply["notes"]),
                         ["quernby-boxes.txt", "quernby-contact.md", "quernby-new-rate.md",
                          "quernby-van.txt"])
        status, back = self.post(p, "/api/back", {"notes": ["pulled-out/quernby-old-rate.txt"]})
        self.assertEqual(status, 200)
        self.assertEqual(back, {"notes": [{"id": "quernby-old-rate.txt", "name": "quernby-old-rate.txt"}]})
        self.assertEqual(self.read_bytes(os.path.join(folder, "quernby-old-rate.txt")),
                         self.read_bytes(os.path.join(DEMO, "quernby-old-rate.txt")))

        # Question 2: two notes say the same, pulled out together.
        self.ctl(p, answer="555 0117")
        status, reply = self.post(p, "/api/ask", {"question": "What is the phone number of Dapplecot School?"})
        self.assertEqual(reply["answer"], "555 0117")
        ids = [n["id"] for n in reply["notes"]]
        self.assertEqual(sorted(ids), ["dapplecot-contact.md", "dapplecot-office.txt"])
        replies = [{"answer": "555 0117", "logprobs": [entry("555 0117", -0.2)]} for _ in ids]
        replies.append({"answer": "I do not know", "logprobs": [
            entry("I do not know", -0.1, [("555 0117", -15.1), ("I do not know", -0.1)])]})
        self.ctl(p, replies=replies)
        status, lines = self.why(p, reply["ask"])
        self.assertEqual(lines[-1]["verdict"], "together")
        self.assertEqual(sorted(lines[-1]["notes"]), sorted(ids))
        status, pulled = self.post(p, "/api/pull", {"ask": reply["ask"], "notes": ids})
        self.assertEqual(status, 200)
        self.assertEqual(len(pulled["pulled"]), 2)
        status, back = self.post(p, "/api/back", {"notes": [x["id"] for x in pulled["pulled"]]})
        self.assertEqual(status, 200)

        # Question 3: the right note, pulling it makes the answer worse, put it back.
        self.ctl(p, answer="30 days after the invoice")
        status, reply = self.post(p, "/api/ask", {"question": "When does Tolmie Shoes pay my invoice?"})
        self.assertEqual([n["id"] for n in reply["notes"]], ["tolmie-payment.txt"])
        self.ctl(p, replies=[{"answer": "I do not know", "logprobs": [
            entry("I do not know", -0.1, [("30", -20.1), ("I do not know", -0.1)])]}])
        status, lines = self.why(p, reply["ask"])
        self.assertEqual(lines[-1]["verdict"], "one")
        self.assertEqual(lines[-1]["notes"], ["tolmie-payment.txt"])
        status, pulled = self.post(p, "/api/pull",
                                   {"ask": reply["ask"], "notes": ["tolmie-payment.txt"]})
        self.assertEqual(status, 200)
        status, worse = self.post(p, "/api/ask", {"question": "When does Tolmie Shoes pay my invoice?"})
        self.assertEqual(worse["answer"], "No note is about this.")
        self.assertEqual(worse["notes"], [])
        status, back = self.post(p, "/api/back", {"notes": ["pulled-out/tolmie-payment.txt"]})
        self.assertEqual(status, 200)
        self.ctl(p, answer="30 days after the invoice")
        status, again = self.post(p, "/api/ask", {"question": "When does Tolmie Shoes pay my invoice?"})
        self.assertEqual(again["answer"], "30 days after the invoice")
        self.assertEqual(len(self.state(p)["notes"]), 15)
        self.assertEqual(self.state(p)["pulled"], [])

    def start_standin(self):
        self.count += 1
        ctl = os.path.join(self.tmp, f"api-ctl-{self.count}.json")
        with open(ctl, "w", encoding="utf-8") as f:
            f.write("{}")
        env = dict(os.environ)
        env["STANDIN_CTL"] = ctl
        env["STANDIN_LOG"] = os.path.join(self.tmp, f"api-log-{self.count}")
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
        timer = threading.Timer(10, proc.kill)
        timer.start()
        try:
            line = proc.stdout.readline().strip()
        finally:
            timer.cancel()
        url = line[line.find("http://"):]
        self.assertTrue(url.startswith("http://127.0.0.1:"), line)
        return {"proc": proc, "ctl": ctl, "port": urlsplit(url).port, "url": url}

    def test_api_uses_a_server_that_runs_already(self):
        api = self.start_standin()
        folder = os.path.join(self.tmp, "notes")
        self.write(folder, "rate-old.txt", "My day rate at Quernby Bakery is 320 euros.")
        self.write(folder, "rate-new.md", "From January my day rate at Quernby Bakery is 380 euros.")
        p = self.start([folder, "--api", api["url"], "--model", "mymodel"])
        state = self.state(p)
        self.assertEqual(state["model"], {"name": "mymodel", "state": "ready", "line": ""})
        with open(api["ctl"], "w", encoding="utf-8") as f:
            json.dump({"replies": [
                {"answer": "320 euros", "logprobs": None},
                {"answer": "320 euros", "logprobs": None},
                {"answer": "380 euros", "logprobs": None},
            ]}, f)
        status, reply = self.post(p, "/api/ask", {"question": "What is my day rate at Quernby Bakery?"})
        self.assertEqual(status, 200)
        self.assertEqual(reply["answer"], "320 euros")
        self.assertEqual(len(reply["notes"]), 2)
        status, lines = self.why(p, reply["ask"])
        self.assertEqual(lines[-1]["verdict"], "one")
        self.assertIs(lines[-1]["weak"], True)
        self.assertEqual(self.requests(p), [])
        self.assertFalse(os.path.exists(p["starts"]))

    def test_api_with_a_foreign_address_is_refused(self):
        folder = os.path.join(self.tmp, "notes")
        self.write(folder, "a.txt", "hello")
        for url in ("https://example.com/v1", "http://192.168.1.10:11434/v1",
                    "http://example.com", "127.0.0.1:11434/v1",
                    "http://127.evil.com/v1"):
            env = dict(os.environ)
            env["HOME"] = self.home
            env["PATH"] = self.bindir
            result = subprocess.run(
                [sys.executable, "-m", "onebadmemory", folder, "--api", url],
                cwd=ROOT, env=env, input="", capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(result.returncode, 1, url)
            self.assertEqual(result.stdout, "", url)
            self.assertIn("Only addresses on this computer can be used with --api.", result.stderr)

    def test_api_with_a_bad_port_ends_with_one_sentence(self):
        folder = os.path.join(self.tmp, "notes")
        self.write(folder, "a.txt", "hello")
        env = dict(os.environ)
        env["HOME"] = self.home
        env["PATH"] = self.bindir
        result = subprocess.run(
            [sys.executable, "-m", "onebadmemory", folder, "--api", "http://localhost:abc/v1"],
            cwd=ROOT, env=env, input="", capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "The --api address is not valid.\n")

    def notes_folder(self):
        folder = os.path.join(self.tmp, "notes")
        self.write(folder, "a.txt", "hello")
        return folder

    def test_ctrl_c_while_the_model_loads(self):
        self.make_frugl()
        folder = self.notes_folder()
        p = self.start([folder, "--yes"], env_extra={"STANDIN_LOAD_DELAY": "3"})
        child = self.child_pid(p)
        self.assertIsNotNone(child)
        status, data = self.get(p, "/api/state")
        state = json.loads(data)
        self.assertEqual(state["model"]["state"], "starting")
        self.assertEqual(state["model"]["line"], "loading model")
        _, pagejs = self.get(p, "/page.js")
        self.assertIn(b"The AI is starting", pagejs)
        p["proc"].send_signal(signal.SIGINT)
        self.assertEqual(p["proc"].wait(timeout=10), 0)
        self.assertTrue(self.wait_dead(child))

    def test_ctrl_c_while_the_model_answers(self):
        self.make_frugl()
        folder = self.notes_folder()
        p = self.start([folder, "--yes"])
        self.wait_ready(p)
        child = self.child_pid(p)
        self.ctl(p, delay=5, answer="ok")

        def ask():
            try:
                self.post(p, "/api/ask", {"question": "hello"})
            except Exception:
                pass

        thread = threading.Thread(target=ask, daemon=True)
        thread.start()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not self.requests(p):
            time.sleep(0.02)
        self.assertTrue(self.requests(p), "the model was never asked")
        p["proc"].send_signal(signal.SIGINT)
        self.assertEqual(p["proc"].wait(timeout=10), 0)
        self.assertTrue(self.wait_dead(child))
        thread.join(timeout=5)

    def test_two_tabs_pull_the_same_note_at_once(self):
        self.make_frugl()
        folder = self.notes_folder()
        self.write(folder, "rate.txt", "My day rate is 320 euros.")
        p = self.start([folder, "--yes"])
        self.wait_ready(p)
        self.ctl(p, answer="320 euros")
        status, reply = self.post(p, "/api/ask", {"question": "day rate"})
        self.assertEqual(status, 200)
        barrier = threading.Barrier(2)
        results = []

        def pull():
            barrier.wait()
            results.append(self.post(p, "/api/pull",
                                     {"ask": reply["ask"], "notes": ["rate.txt"]}))

        threads = [threading.Thread(target=pull) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        codes = sorted(code for code, _ in results)
        self.assertEqual(codes[0], 200)
        self.assertIn(codes[1], (409, 500))
        self.assertFalse(os.path.exists(os.path.join(folder, "rate.txt")))
        self.assertEqual(self.state(p)["pulled"],
                         [{"id": "pulled-out/rate.txt", "name": "rate.txt"}])
        self.assertEqual(self.read_bytes(os.path.join(folder, "pulled-out", "rate.txt")),
                         b"My day rate is 320 euros.")

    def test_a_note_edited_while_the_test_runs(self):
        self.make_frugl()
        folder = self.notes_folder()
        self.write(folder, "old.txt", "My day rate at Quernby Bakery is 320 euros.")
        self.write(folder, "new.md", "From January my day rate at Quernby Bakery is 380 euros.")
        p = self.start([folder, "--yes"])
        self.wait_ready(p)
        self.ctl(p, answer="320 euros")
        status, reply = self.post(p, "/api/ask", {"question": "What is my day rate at Quernby Bakery?"})
        self.assertEqual(sorted(n["id"] for n in reply["notes"]), ["new.md", "old.txt"])
        self.ctl(p, replies=[
            {"answer": "320 euros", "logprobs": [entry("320 euros", -0.2)], "delay": 0.4},
            {"answer": "320 euros", "logprobs": [entry("320 euros", -0.2)]},
            {"answer": "I do not know", "logprobs": [
                entry("I do not know", -0.1, [("320", -3.1), ("I do not know", -0.1)])]},
        ])
        lines = []
        why = threading.Thread(target=lambda: lines.extend(self.why(p, reply["ask"])[1]))
        why.start()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not self.requests(p)[1:]:
            time.sleep(0.02)
        self.assertTrue(self.requests(p)[1:], "the test never asked the model")
        self.write(folder, "old.txt", "My day rate at Quernby Bakery is 999 euros.")
        why.join(timeout=10)
        self.assertEqual(lines[-1]["verdict"], "unclear")
        status, data = self.post(p, "/api/pull", {"ask": reply["ask"], "notes": ["old.txt"]})
        self.assertEqual(status, 409)
        self.assertEqual(data["error"], "This note changed. Ask again.")
        with open(os.path.join(folder, "old.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "My day rate at Quernby Bakery is 999 euros.")
        self.assertFalse(os.path.exists(os.path.join(folder, "pulled-out")))

    def test_the_folder_goes_away_while_the_program_runs(self):
        self.make_frugl()
        folder = self.notes_folder()
        p = self.start([folder, "--yes"])
        self.wait_ready(p)
        shutil.rmtree(folder)
        state = self.state(p)
        self.assertEqual(state["notes"], [])
        self.assertEqual(state["pulled"], [])
        self.assertEqual(state["skipped"], [])
        status, reply = self.post(p, "/api/ask", {"question": "hello"})
        self.assertEqual(status, 200)
        self.assertEqual(reply["answer"], "No note is about this.")
        self.assertEqual(reply["notes"], [])
        self.assertIsNone(p["proc"].poll())

    def test_note_names_with_spaces_quotes_umlauts_and_emoji(self):
        self.make_frugl()
        folder = self.notes_folder()
        names = [
            "my big client.txt",
            'say "yes".txt',
            "Zürich Früchte.md",
            "🎂 party.txt",
        ]
        for i, name in enumerate(names):
            self.write(folder, name, f"invoice number {i} for the client.")
        p = self.start([folder, "--yes"])
        self.wait_ready(p)
        self.assertEqual(sorted(n["name"] for n in self.state(p)["notes"]),
                         sorted(names + ["a.txt"]))
        self.ctl(p, answer="invoice")
        status, reply = self.post(p, "/api/ask", {"question": "invoice"})
        self.assertEqual(status, 200)
        self.assertEqual(sorted(n["name"] for n in reply["notes"]), sorted(names))
        original = self.read_bytes(os.path.join(folder, "🎂 party.txt"))
        status, pulled = self.post(p, "/api/pull",
                                   {"ask": reply["ask"], "notes": ["🎂 party.txt"]})
        self.assertEqual(status, 200)
        self.assertEqual(pulled["pulled"][0]["name"], "🎂 party.txt")
        self.assertIn("🎂 party.txt", [x["name"] for x in self.state(p)["pulled"]])
        status, back = self.post(p, "/api/back", {"notes": [pulled["pulled"][0]["id"]]})
        self.assertEqual(status, 200)
        self.assertEqual(self.read_bytes(os.path.join(folder, "🎂 party.txt")), original)
        status, pulled = self.post(p, "/api/pull",
                                   {"ask": reply["ask"], "notes": ['say "yes".txt']})
        self.assertEqual(status, 200)
        self.assertEqual(pulled["pulled"][0]["name"], 'say "yes".txt')

    def test_a_note_of_zero_bytes(self):
        self.make_frugl()
        folder = self.notes_folder()
        self.write(folder, "empty.txt", "")
        p = self.start([folder, "--yes"])
        self.wait_ready(p)
        sizes = {n["name"]: n["size"] for n in self.state(p)["notes"]}
        self.assertEqual(sizes["empty.txt"], 0)
        self.ctl(p, answer="hello")
        status, reply = self.post(p, "/api/ask", {"question": "hello"})
        self.assertEqual(status, 200)
        self.assertEqual([n["name"] for n in reply["notes"]], ["a.txt"])
        self.assertEqual(reply["answer"], "hello")

    def test_500_notes_in_the_folder(self):
        self.make_frugl()
        folder = os.path.join(self.tmp, "many")
        for i in range(500):
            self.write(folder, f"n{i:03}.txt", f"invoice number {i} for client {i}.")
        p = self.start([folder, "--yes"])
        self.wait_ready(p)
        self.assertEqual(len(self.state(p)["notes"]), 500)
        self.ctl(p, answer="invoice 42")
        status, reply = self.post(p, "/api/ask", {"question": "invoice"})
        self.assertEqual(status, 200)
        self.assertEqual(len(reply["notes"]), 6)
        self.assertEqual(reply["answer"], "invoice 42")

    def test_the_port_is_taken_and_the_next_one_is_used(self):
        self.make_frugl()
        folder = self.notes_folder()
        held = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            held.bind(("127.0.0.1", 8500))
            held.listen(1)
        except OSError:
            held.close()
            self.skipTest("port 8500 is taken by another program on this computer")
        self.addCleanup(held.close)
        p = self.start([folder, "--yes"])
        self.assertNotEqual(p["port"], 8500)
        self.assertTrue(8500 < p["port"] < 8600)
        self.wait_ready(p)

    def test_the_same_folder_in_two_programs(self):
        self.make_frugl()
        folder = self.notes_folder()
        self.write(folder, "rate.txt", "My day rate is 320 euros.")
        a = self.start([folder, "--yes"])
        b = self.start([folder, "--yes"])
        self.wait_ready(a)
        self.wait_ready(b)
        self.ctl(a, answer="320 euros")
        status, reply = self.post(a, "/api/ask", {"question": "day rate"})
        self.assertEqual(status, 200)
        status, pulled = self.post(a, "/api/pull", {"ask": reply["ask"], "notes": ["rate.txt"]})
        self.assertEqual(status, 200)
        state_b = self.state(b)
        self.assertEqual([n["name"] for n in state_b["notes"]], ["a.txt"])
        self.assertEqual([x["name"] for x in state_b["pulled"]], ["rate.txt"])
        status, reply_b = self.post(b, "/api/ask", {"question": "day rate"})
        self.assertEqual(status, 200)
        self.assertEqual(reply_b["answer"], "No note is about this.")
        self.assertIsNone(a["proc"].poll())
        self.assertIsNone(b["proc"].poll())
