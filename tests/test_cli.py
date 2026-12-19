import contextlib
import http.client
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.parse import urlsplit

from onebadmemory import __main__ as cli

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CliTest(unittest.TestCase):
    def test_missing_folder_ends_with_the_path(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli.main(["/no/such/folder"])
        self.assertEqual(code, 1)
        self.assertIn("/no/such/folder", err.getvalue())

    def test_folder_without_notes_ends_with_the_path(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli.main([folder])
        self.assertEqual(code, 1)
        self.assertIn(folder, err.getvalue())

    def test_demo_copy_has_12_notes(self):
        folder = cli.demo_copy()
        self.addCleanup(shutil.rmtree, folder, True)
        files = []
        for dirpath, _, filenames in os.walk(folder):
            files.extend(filenames)
        self.assertEqual(len(files), 12)

    def test_demo_prints_one_address_and_serves_12_notes(self):
        proc = subprocess.Popen(
            [sys.executable, "-m", "onebadmemory", "--demo"],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(proc.kill)
        timer = threading.Timer(10, proc.kill)
        timer.start()
        try:
            line = proc.stdout.readline().strip()
        finally:
            timer.cancel()
        parts = urlsplit(line)
        self.assertEqual(parts.scheme, "http")
        self.assertEqual(parts.hostname, "127.0.0.1")
        self.assertTrue(parts.port)
        self.assertEqual(proc.poll(), None)

        conn = http.client.HTTPConnection("127.0.0.1", parts.port, timeout=5)
        conn.request("GET", "/api/state")
        res = conn.getresponse()
        state = json.loads(res.read())
        conn.close()
        proc.terminate()
        proc.wait(timeout=5)
        proc.stdout.close()
        proc.stderr.close()
        self.assertEqual(res.status, 200)
        self.assertEqual(len(state["notes"]), 12)
        self.assertEqual(state["model"]["name"], "Qwen/Qwen3-1.7B")
