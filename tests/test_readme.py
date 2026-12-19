"""Checks on the README."""

import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ReadmeTest(unittest.TestCase):
    def test_every_file_link_points_at_a_file(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            text = f.read()
        paths = re.findall(r"\]\(([^)]+)\)", text)
        self.assertTrue(paths, "the README links no file")
        for path in paths:
            if path.startswith(("http://", "https://", "#")):
                continue
            self.assertTrue(os.path.exists(os.path.join(ROOT, path)), path)
