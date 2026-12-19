import contextlib
import http.client
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from urllib.parse import urlsplit

from onebadmemory import __main__ as cli

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDIN = os.path.join(ROOT, "tests", "standin.py")
QUESTION = "What is my day rate at Quernby Bakery?"


def make_frugl(dirpath, marker=None):
    path = os.path.join(dirpath, "frugl")
    lines = ["#!/bin/sh"]
    if marker:
        lines.append(f'echo started >> "{marker}"')
    lines.append(f'exec "{sys.executable}" "{STANDIN}" "$@"')
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.chmod(path, 0o755)
    return path


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.bindir = os.path.join(self.tmp, "bin")
        os.makedirs(self.bindir)
        self.marker = os.path.join(self.tmp, "started")

    def env(self, path=None):
        env = dict(os.environ)
        env["HOME"] = self.home
        env["PATH"] = path if path is not None else self.bindir
        return env

    def run_cli(self, args, stdin="", path=None):
        return subprocess.run(
            [sys.executable, "-m", "onebadmemory"] + args,
            cwd=ROOT, input=stdin, capture_output=True, text=True,
            env=self.env(path), timeout=20,
        )

    def start_cli(self, args, answer=None):
        proc = subprocess.Popen(
            [sys.executable, "-m", "onebadmemory"] + args,
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=self.env(),
        )

        def stop():
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            proc.stdin.close()
            proc.stdout.close()
            proc.stderr.close()

        self.addCleanup(stop)
        if answer is not None:
            proc.stdin.write(answer)
            proc.stdin.flush()
        timer = threading.Timer(15, proc.kill)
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
        line = line[line.find("http://"):].strip() if "http://" in line else line.strip()
        return proc, line

    def get(self, port, path):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", path)
        res = conn.getresponse()
        data = res.read()
        conn.close()
        return res.status, data

    def test_frugl_missing_ends_before_a_port_opens(self):
        result = self.run_cli(["--demo", "--yes"])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "Install frugl: brew install ambujone/tap/frugl or use --api.\n")
        self.assertEqual(result.stdout, "")

    def test_missing_folder_ends_with_the_path(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli.main(["/no/such/folder"])
        self.assertEqual(code, 1)
        self.assertIn("/no/such/folder", err.getvalue())

    def test_folder_without_notes_ends_with_the_path(self):
        folder = os.path.join(self.tmp, "empty")
        os.makedirs(folder)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli.main([folder])
        self.assertEqual(code, 1)
        self.assertIn(folder, err.getvalue())

    def test_demo_copy_has_15_notes(self):
        folder = cli.demo_copy()
        self.addCleanup(shutil.rmtree, folder, True)
        files = []
        for dirpath, _, filenames in os.walk(folder):
            files.extend(filenames)
        self.assertEqual(len(files), 15)

    def test_no_to_the_download_ends_before_frugl_starts(self):
        make_frugl(self.bindir, marker=self.marker)
        result = self.run_cli(["--demo"], stdin="n\n")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(os.path.exists(self.marker))
        self.assertIn("The AI is a download of 4.1 GB. It is kept for the next time. Go on? [y/N]", result.stdout)
        self.assertNotIn("http://", result.stdout)

    def test_yes_to_the_download_starts_frugl(self):
        make_frugl(self.bindir)
        proc, line = self.start_cli(["--demo"], answer="y\n")
        self.assertTrue(line.startswith("http://127.0.0.1:"))
        port = urlsplit(line).port
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            _, data = self.get(port, "/api/state")
            if json.loads(data)["model"]["state"] == "ready":
                break
            time.sleep(0.1)
        self.assertEqual(json.loads(data)["model"]["state"], "ready")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        conn.request("POST", "/api/ask", json.dumps({"question": QUESTION}),
                     {"Content-Type": "application/json"})
        res = conn.getresponse()
        reply = json.loads(res.read())
        conn.close()
        self.assertEqual(res.status, 200)
        self.assertEqual(reply["answer"], "I do not know")
        self.assertEqual(len(reply["notes"]), 5)

    def test_cached_model_does_not_ask(self):
        make_frugl(self.bindir)
        os.makedirs(os.path.join(self.home, ".cache", "frugl", "hf", "Qwen", "Qwen3-1.7B"))
        proc, line = self.start_cli(["--demo"])
        self.assertTrue(line.startswith("http://127.0.0.1:"))

    def test_ctrl_c_at_the_download_question_ends_quietly(self):
        make_frugl(self.bindir)
        proc = subprocess.Popen(
            [sys.executable, "-m", "onebadmemory", "--demo"],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=self.env(),
        )
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        seen = ""
        deadline = time.monotonic() + 10
        while "[y/N]" not in seen and time.monotonic() < deadline:
            seen += proc.stdout.read(1)
        self.assertIn("Go on? [y/N]", seen)
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 1)
        self.assertNotIn("Traceback", err)
        self.assertNotIn("Traceback", out)
        self.assertNotIn("http://", out)

    def test_no_free_port_ends_with_one_sentence_and_stops_the_model(self):
        from unittest import mock
        from onebadmemory import server
        make_frugl(self.bindir)
        folder = os.path.join(self.tmp, "notes")
        os.makedirs(folder)
        with open(os.path.join(folder, "a.txt"), "w", encoding="utf-8") as f:
            f.write("hello")
        pid_file = os.path.join(self.tmp, "pid")
        err = io.StringIO()
        env = {"HOME": self.home, "PATH": self.bindir, "STANDIN_PID": pid_file,
               "STANDIN_CTL": os.path.join(self.tmp, "ctl.json")}
        with open(env["STANDIN_CTL"], "w", encoding="utf-8") as f:
            f.write("{}")
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(server, "make_server", side_effect=OSError("No free port")), \
                contextlib.redirect_stderr(err):
            code = cli.main([folder, "--yes"])
        self.assertEqual(code, 1)
        self.assertEqual(err.getvalue(), "No free port between 8500 and 8599 on this computer.\n")
        with open(pid_file, encoding="utf-8") as f:
            child = int(f.read().strip())
        deadline = time.monotonic() + 5
        alive = True
        while time.monotonic() < deadline and alive:
            try:
                os.kill(child, 0)
            except OSError:
                alive = False
            else:
                time.sleep(0.05)
        self.assertFalse(alive)

    def test_model_folder_does_not_ask(self):
        make_frugl(self.bindir)
        proc, line = self.start_cli(["--demo", "--model", self.home])
        self.assertTrue(line.startswith("http://127.0.0.1:"))
        port = urlsplit(line).port
        _, data = self.get(port, "/api/state")
        self.assertEqual(json.loads(data)["model"]["name"], self.home)
