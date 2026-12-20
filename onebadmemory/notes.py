"""Reading and picking notes."""

import errno
import math
import os
import re

MAX_SIZE = 100 * 1024
SUFFIXES = (".txt", ".md")
PULLED = "pulled-out"
PICK_LIMIT = 6
STOP = set("""
a about above after again against all also am an and any are as at be because been
before being below between both but by can could did do does doing down during each
every few for from further had has have having he her here hers herself him himself
his how i if in into is it its itself just me more most my myself no nor not now of
off on once only or other our ours ourselves out over own please same she should so
some such tell than that the their theirs them themselves then there these they this
those through to too under until up very was we were what when where which while who
whom why will with would you your yours yourself yourselves
""".split())


def all_words(text):
    return re.findall(r"[^\W_]+", text.lower())


def words(text):
    return [w for w in all_words(text) if w not in STOP]


def pick(notes, question, limit=PICK_LIMIT):
    terms = set(words(question))
    if not terms or not notes:
        return []
    docs = [words(n["text"]) for n in notes]
    count = len(docs)
    avg = sum(len(d) for d in docs) / count
    scored = []
    for note, doc in zip(notes, docs):
        score = 0.0
        for term in terms:
            if term not in doc:
                continue
            df = sum(1 for d in docs if term in d)
            idf = math.log((count - df + 0.5) / (df + 0.5) + 1)
            tf = doc.count(term)
            score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * len(doc) / avg))
        if score > 0:
            scored.append((score, note))
    scored.sort(key=lambda item: (-item[0], item[1]["name"]))
    return [note for _, note in scored[:limit]]


def _walk(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if not d.startswith(".") and d != PULLED
            and not os.path.islink(os.path.join(dirpath, d))
        )
        for filename in sorted(filenames):
            if filename.startswith(".") or not filename.lower().endswith(SUFFIXES):
                continue
            yield os.path.join(dirpath, filename)


def read_notes(folder):
    found, skipped = [], []
    for path in _walk(folder):
        rel = os.path.relpath(path, folder).replace(os.sep, "/")
        if os.path.islink(path):
            skipped.append({"name": rel, "why": "It is a link."})
            continue
        try:
            if not os.path.isfile(path):
                skipped.append({"name": rel, "why": "It is not a text file."})
                continue
            size = os.path.getsize(path)
            if size > MAX_SIZE:
                skipped.append({"name": rel, "why": "It is over 100 KB."})
                continue
            with open(path, "rb") as f:
                text = f.read().decode("utf-8")
        except UnicodeDecodeError:
            skipped.append({"name": rel, "why": "It is not UTF-8 text."})
            continue
        except OSError as e:
            skipped.append({"name": rel, "why": e.strerror or str(e)})
            continue
        found.append({"id": rel, "name": rel, "size": size, "text": text})
    found.sort(key=lambda n: n["name"])
    skipped.sort(key=lambda n: n["name"])
    return found, skipped


def read_pulled(folder):
    root = os.path.join(folder, PULLED)
    pulled = []
    if not os.path.isdir(root):
        return pulled
    for path in _walk(root):
        if os.path.islink(path):
            continue
        rel = os.path.relpath(path, root).replace(os.sep, "/")
        pulled.append({"id": f"{PULLED}/{rel}", "name": rel})
    pulled.sort(key=lambda n: n["name"])
    return pulled


class NotesError(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.message = message
        self.status = status


def _free_name(path, taken=()):
    if not os.path.exists(path) and path not in taken:
        return path
    root, ext = os.path.splitext(path)
    number = 2
    while os.path.exists(f"{root}-{number}{ext}") or f"{root}-{number}{ext}" in taken:
        number += 1
    return f"{root}-{number}{ext}"


def _copy_new(src, dst):
    with open(src, "rb") as f:
        data = f.read()
    mode = os.stat(src).st_mode & 0o777
    fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
        os.chmod(dst, mode)
        with open(dst, "rb") as f:
            if f.read() != data:
                raise OSError(errno.EIO, os.strerror(errno.EIO))
    except OSError:
        try:
            os.unlink(dst)
        except OSError:
            pass
        raise
    os.unlink(src)


def _move_one(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
    except FileExistsError:
        raise
    except OSError:
        _copy_new(src, dst)
        return
    try:
        os.unlink(src)
    except OSError:
        try:
            os.unlink(dst)
        except OSError:
            pass
        raise


def _move_all(moves):
    moved = []
    try:
        for src, dst in moves:
            _move_one(src, dst)
            moved.append((src, dst))
    except OSError as e:
        for src, dst in reversed(moved):
            try:
                _move_one(dst, src)
            except OSError:
                pass
        raise NotesError(e.strerror or str(e), 500)


def pull_out(folder, ids, original):
    root = os.path.join(folder, PULLED)
    moves = []
    taken = set()
    for rel in ids:
        src = os.path.join(folder, rel)
        try:
            with open(src, "rb") as f:
                text = f.read().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            raise NotesError("This note changed. Ask again.")
        if text != original[rel]:
            raise NotesError("This note changed. Ask again.")
        dst = _free_name(os.path.join(root, rel), taken)
        taken.add(dst)
        moves.append((src, dst))
    _move_all(moves)
    pulled = []
    for _, dst in moves:
        rel = os.path.relpath(dst, root).replace(os.sep, "/")
        pulled.append({"id": f"{PULLED}/{rel}", "name": rel})
    return pulled


def put_back(folder, ids):
    root = os.path.join(folder, PULLED)
    moves = []
    for note_id in ids:
        rel = note_id[len(PULLED) + 1:]
        dst = os.path.join(folder, rel)
        if os.path.exists(dst):
            raise NotesError("A note with that name is already in the folder.")
        moves.append((os.path.join(root, rel), dst))
    _move_all(moves)
    back = []
    for _, dst in moves:
        rel = os.path.relpath(dst, folder).replace(os.sep, "/")
        back.append({"id": rel, "name": rel})
    return back
