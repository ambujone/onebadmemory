import os
import shutil
import tempfile
import unittest

from onebadmemory import notes


class ReadNotesTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)

    def write(self, rel, data):
        path = os.path.join(self.folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if isinstance(data, bytes):
            with open(path, "wb") as f:
                f.write(data)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(data)
        return path

    def test_reads_txt_and_md_in_subfolders(self):
        self.write("a.txt", "hello")
        self.write("sub/b.md", "world")
        found, skipped = notes.read_notes(self.folder)
        self.assertEqual([n["id"] for n in found], ["a.txt", "sub/b.md"])
        self.assertEqual(found[1]["text"], "world")
        self.assertEqual(skipped, [])

    def test_skips_hidden_pulled_out_and_other_files(self):
        self.write("a.txt", "hello")
        self.write(".hidden.txt", "no")
        self.write(".dot/c.txt", "no")
        self.write("pulled-out/d.txt", "no")
        self.write("image.png", "no")
        found, skipped = notes.read_notes(self.folder)
        self.assertEqual([n["id"] for n in found], ["a.txt"])
        self.assertEqual(skipped, [])

    def test_skips_link_big_file_and_bad_utf8(self):
        self.write("a.txt", "hello")
        self.write("big.txt", "x" * (100 * 1024 + 1))
        self.write("bad.txt", b"\xff\xfe")
        os.symlink(os.path.join(self.folder, "a.txt"), os.path.join(self.folder, "link.txt"))
        found, skipped = notes.read_notes(self.folder)
        self.assertEqual([n["id"] for n in found], ["a.txt"])
        reasons = {s["name"]: s["why"] for s in skipped}
        self.assertEqual(set(reasons), {"big.txt", "bad.txt", "link.txt"})
        self.assertIn("100 KB", reasons["big.txt"])
        self.assertIn("UTF-8", reasons["bad.txt"])
        self.assertIn("link", reasons["link.txt"])

    def test_file_of_100_kb_is_read(self):
        self.write("a.txt", "x" * (100 * 1024))
        found, skipped = notes.read_notes(self.folder)
        self.assertEqual(len(found), 1)
        self.assertEqual(skipped, [])

    def test_read_pulled(self):
        self.write("pulled-out/old.txt", "x")
        self.write("pulled-out/clients/y.md", "y")
        self.assertEqual(notes.read_pulled(self.folder), [
            {"id": "pulled-out/clients/y.md", "name": "clients/y.md"},
            {"id": "pulled-out/old.txt", "name": "old.txt"},
        ])
