import errno
import os
import shutil
import tempfile
import threading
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

    def test_a_file_that_is_not_a_text_file_is_skipped_not_hung_on(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("this computer cannot make a fifo")
        self.write("a.txt", "hello")
        os.mkfifo(os.path.join(self.folder, "pipe.txt"))
        done = []

        def read():
            found, skipped = notes.read_notes(self.folder)
            done.append((found, skipped))

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        reader.join(5)
        self.assertFalse(reader.is_alive(), "reading the notes did not end")
        found, skipped = done[0]
        self.assertEqual([n["id"] for n in found], ["a.txt"])
        self.assertEqual([s["name"] for s in skipped], ["pipe.txt"])
        self.assertEqual(skipped[0]["why"], "It is not a text file.")

    def test_read_pulled(self):
        self.write("pulled-out/old.txt", "x")
        self.write("pulled-out/clients/y.md", "y")
        self.assertEqual(notes.read_pulled(self.folder), [
            {"id": "pulled-out/clients/y.md", "name": "clients/y.md"},
            {"id": "pulled-out/old.txt", "name": "old.txt"},
        ])


class PullBackTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)

    def write(self, rel, data):
        path = os.path.join(self.folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        mode = "wb" if isinstance(data, bytes) else "w"
        with open(path, mode) as f:
            f.write(data)
        return path

    def read(self, rel):
        with open(os.path.join(self.folder, rel), encoding="utf-8") as f:
            return f.read()

    def raw(self, rel):
        with open(os.path.join(self.folder, rel), "rb") as f:
            return f.read()

    def test_pull_moves_the_file_and_back_returns_the_same_bytes(self):
        data = "My day rate is 320 euros.\n".encode("utf-8")
        self.write("rate.txt", data)
        pulled = notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": data.decode("utf-8")})
        self.assertEqual(pulled, [{"id": "pulled-out/rate.txt", "name": "rate.txt"}])
        self.assertFalse(os.path.exists(os.path.join(self.folder, "rate.txt")))
        self.assertEqual(self.raw("pulled-out/rate.txt"), data)
        found, _ = notes.read_notes(self.folder)
        self.assertEqual(found, [])
        self.assertEqual(notes.read_pulled(self.folder), [{"id": "pulled-out/rate.txt", "name": "rate.txt"}])
        back = notes.put_back(self.folder, ["pulled-out/rate.txt"])
        self.assertEqual(back, [{"id": "rate.txt", "name": "rate.txt"}])
        self.assertEqual(self.raw("rate.txt"), data)
        self.assertEqual(notes.read_pulled(self.folder), [])

    def test_pull_keeps_the_folders_inside_pulled_out(self):
        self.write("clients/rate.txt", "320")
        pulled = notes.pull_out(self.folder, ["clients/rate.txt"], {"clients/rate.txt": "320"})
        self.assertEqual(pulled, [{"id": "pulled-out/clients/rate.txt", "name": "clients/rate.txt"}])
        notes.put_back(self.folder, ["pulled-out/clients/rate.txt"])
        self.assertEqual(self.read("clients/rate.txt"), "320")

    def test_taken_name_gets_a_number(self):
        self.write("rate.txt", "new")
        self.write("pulled-out/rate.txt", "old")
        self.write("pulled-out/rate-2.txt", "older")
        pulled = notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": "new"})
        self.assertEqual(pulled, [{"id": "pulled-out/rate-3.txt", "name": "rate-3.txt"}])
        self.assertEqual(self.read("pulled-out/rate.txt"), "old")
        self.assertEqual(self.read("pulled-out/rate-2.txt"), "older")
        self.assertEqual(self.read("pulled-out/rate-3.txt"), "new")

    def test_two_notes_pulled_together_do_not_pick_the_same_new_name(self):
        self.write("rate.txt", "the old rate")
        self.write("rate-2.txt", "a second note")
        self.write("pulled-out/rate.txt", "pulled earlier")
        pulled = notes.pull_out(self.folder, ["rate.txt", "rate-2.txt"],
                                {"rate.txt": "the old rate", "rate-2.txt": "a second note"})
        self.assertEqual(pulled, [
            {"id": "pulled-out/rate-2.txt", "name": "rate-2.txt"},
            {"id": "pulled-out/rate-2-2.txt", "name": "rate-2-2.txt"},
        ])
        self.assertEqual(self.read("pulled-out/rate.txt"), "pulled earlier")
        self.assertEqual(self.read("pulled-out/rate-2.txt"), "the old rate")
        self.assertEqual(self.read("pulled-out/rate-2-2.txt"), "a second note")
        self.assertFalse(os.path.exists(os.path.join(self.folder, "rate.txt")))
        self.assertFalse(os.path.exists(os.path.join(self.folder, "rate-2.txt")))

    def test_changed_note_is_not_moved(self):
        self.write("rate.txt", "changed")
        with self.assertRaises(notes.NotesError) as caught:
            notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": "old text"})
        self.assertEqual(caught.exception.message, "This note changed. Ask again.")
        self.assertEqual(self.read("rate.txt"), "changed")
        self.assertFalse(os.path.exists(os.path.join(self.folder, "pulled-out")))

    def test_pulling_the_same_note_again_says_it_changed(self):
        self.write("rate.txt", "the old rate")
        original = {"rate.txt": "the old rate"}
        notes.pull_out(self.folder, ["rate.txt"], original)
        with self.assertRaises(notes.NotesError) as caught:
            notes.pull_out(self.folder, ["rate.txt"], original)
        self.assertEqual(caught.exception.message, "This note changed. Ask again.")

    def test_two_notes_of_which_one_changed_are_both_not_moved(self):
        self.write("a.txt", "same")
        self.write("b.txt", "changed")
        with self.assertRaises(notes.NotesError):
            notes.pull_out(self.folder, ["a.txt", "b.txt"], {"a.txt": "same", "b.txt": "old"})
        self.assertEqual(self.read("a.txt"), "same")
        self.assertEqual(self.read("b.txt"), "changed")
        self.assertEqual(notes.read_pulled(self.folder), [])

    def test_put_back_onto_a_new_file_is_refused(self):
        self.write("rate.txt", "old")
        notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": "old"})
        self.write("rate.txt", "new file")
        with self.assertRaises(notes.NotesError) as caught:
            notes.put_back(self.folder, ["pulled-out/rate.txt"])
        self.assertIn("already", caught.exception.message)
        self.assertEqual(self.read("rate.txt"), "new file")
        self.assertEqual(self.read("pulled-out/rate.txt"), "old")

    def test_put_back_several_moves_none_when_one_is_taken(self):
        self.write("a.txt", "a")
        self.write("b.txt", "b")
        notes.pull_out(self.folder, ["a.txt", "b.txt"], {"a.txt": "a", "b.txt": "b"})
        self.write("b.txt", "new")
        with self.assertRaises(notes.NotesError):
            notes.put_back(self.folder, ["pulled-out/a.txt", "pulled-out/b.txt"])
        self.assertFalse(os.path.exists(os.path.join(self.folder, "a.txt")))
        self.assertEqual(self.read("pulled-out/a.txt"), "a")

    def test_folder_without_write_permission_gives_the_system_reason(self):
        if os.geteuid() == 0:
            self.skipTest("root can write anywhere")
        self.write("rate.txt", "320")
        os.chmod(self.folder, 0o555)
        self.addCleanup(os.chmod, self.folder, 0o755)
        with self.assertRaises(notes.NotesError) as caught:
            notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": "320"})
        self.assertIn("Permission denied", caught.exception.message)
        self.assertEqual(self.read("rate.txt"), "320")

    def test_put_back_fails_when_the_name_is_taken_in_the_gap(self):
        self.write("rate.txt", "the old rate")
        notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": "the old rate"})
        real_link = os.link

        def link_after_a_late_save(src, dst):
            if os.path.basename(dst) == "rate.txt":
                with open(dst, "w", encoding="utf-8") as f:
                    f.write("the new rate, saved while the page was open")
            real_link(src, dst)

        with mock.patch("onebadmemory.notes.os.link", side_effect=link_after_a_late_save):
            with self.assertRaises(notes.NotesError) as caught:
                notes.put_back(self.folder, ["pulled-out/rate.txt"])
        self.assertIn("File exists", caught.exception.message)
        self.assertEqual(self.read("rate.txt"), "the new rate, saved while the page was open")
        self.assertEqual(self.read("pulled-out/rate.txt"), "the old rate")

    def test_move_without_hard_links_copies_the_note_and_removes_the_source(self):
        self.write("rate.txt", "the old rate")
        notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": "the old rate"})
        with mock.patch("onebadmemory.notes.os.link",
                        side_effect=OSError(errno.EPERM, "Operation not permitted")):
            back = notes.put_back(self.folder, ["pulled-out/rate.txt"])
        self.assertEqual(back, [{"id": "rate.txt", "name": "rate.txt"}])
        self.assertEqual(self.read("rate.txt"), "the old rate")
        self.assertFalse(os.path.exists(os.path.join(self.folder, "pulled-out", "rate.txt")))

    def test_copy_fallback_fails_when_the_name_is_taken_in_the_gap(self):
        self.write("rate.txt", "the old rate")
        notes.pull_out(self.folder, ["rate.txt"], {"rate.txt": "the old rate"})

        def no_links_after_a_late_save(src, dst):
            with open(dst, "w", encoding="utf-8") as f:
                f.write("the new rate, saved while the page was open")
            raise OSError(errno.EPERM, "Operation not permitted")

        with mock.patch("onebadmemory.notes.os.link", side_effect=no_links_after_a_late_save):
            with self.assertRaises(notes.NotesError) as caught:
                notes.put_back(self.folder, ["pulled-out/rate.txt"])
        self.assertIn("File exists", caught.exception.message)
        self.assertEqual(self.read("rate.txt"), "the new rate, saved while the page was open")
        self.assertEqual(self.read("pulled-out/rate.txt"), "the old rate")

    def test_failed_second_move_puts_the_first_back(self):
        if os.geteuid() == 0:
            self.skipTest("root can write anywhere")
        self.write("a.txt", "a")
        self.write("sub/b.txt", "b")
        os.makedirs(os.path.join(self.folder, "pulled-out", "sub"))
        os.chmod(os.path.join(self.folder, "pulled-out", "sub"), 0o555)
        self.addCleanup(os.chmod, os.path.join(self.folder, "pulled-out", "sub"), 0o755)
        with self.assertRaises(notes.NotesError) as caught:
            notes.pull_out(self.folder, ["a.txt", "sub/b.txt"], {"a.txt": "a", "sub/b.txt": "b"})
        self.assertIn("Permission denied", caught.exception.message)
        self.assertEqual(self.read("a.txt"), "a")
        self.assertEqual(self.read("sub/b.txt"), "b")
        self.assertFalse(os.path.exists(os.path.join(self.folder, "pulled-out", "a.txt")))
