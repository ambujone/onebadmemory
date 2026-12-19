import os
import shutil
import tempfile
import unittest
from unittest import mock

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

    def test_note_without_read_permission_is_skipped_with_system_reason(self):
        if os.geteuid() == 0:
            self.skipTest("root can read any file")
        self.write("ok.txt", "hello")
        path = self.write("secret.txt", "hidden")
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o644)
        found, skipped = notes.read_notes(self.folder)
        self.assertEqual([n["id"] for n in found], ["ok.txt"])
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["name"], "secret.txt")
        self.assertIn("Permission denied", skipped[0]["why"])

    def test_note_gone_between_listing_and_reading_is_skipped_with_system_reason(self):
        self.write("ok.txt", "hello")
        gone = self.write("gone.txt", "bye")
        real_getsize = os.path.getsize

        def getsize(path):
            if path == gone:
                raise FileNotFoundError(2, "No such file or directory", path)
            return real_getsize(path)

        with mock.patch("onebadmemory.notes.os.path.getsize", side_effect=getsize):
            found, skipped = notes.read_notes(self.folder)
        self.assertEqual([n["id"] for n in found], ["ok.txt"])
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["name"], "gone.txt")
        self.assertIn("No such file or directory", skipped[0]["why"])

    def test_read_pulled(self):
        self.write("pulled-out/old.txt", "x")
        self.write("pulled-out/clients/y.md", "y")
        self.assertEqual(notes.read_pulled(self.folder), [
            {"id": "pulled-out/clients/y.md", "name": "clients/y.md"},
            {"id": "pulled-out/old.txt", "name": "old.txt"},
        ])
