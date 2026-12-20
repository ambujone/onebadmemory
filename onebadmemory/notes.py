"""Reading and picking notes."""

import errno
import math
import os
import re

MAX_SIZE = 100 * 1024
SUFFIXES = (".txt", ".md")
PULLED = "pulled-out"
PICK_LIMIT = 6
NOTE_CHARS = 1200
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


def _bm25(terms, docs):
    count = len(docs)
    if not count:
        return []
    avg = sum(len(d) for d in docs) / count
    scores = []
    for doc in docs:
        score = 0.0
        for term in terms:
            if term not in doc:
                continue
            df = sum(1 for d in docs if term in d)
            idf = math.log((count - df + 0.5) / (df + 0.5) + 1)
            tf = doc.count(term)
            score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * len(doc) / avg))
        scores.append(score)
    return scores


def _split_at(text, start, end, pattern):
    spans = []
    pos = start
    for m in re.finditer(pattern, text[start:end]):
        cut = start + m.start()
        if cut > pos:
            spans.append((pos, cut))
        pos = start + m.end()
    if pos < end:
        spans.append((pos, end))
    return spans


def _paragraphs(text):
    spans = []
    pos = 0
    for m in re.finditer(r"\r?\n[ \t]*\r?\n", text):
        spans.append((pos, m.start()))
        pos = m.end()
    spans.append((pos, len(text)))
    out = []
    for start, end in spans:
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
        if start < end:
            out.append((start, end))
    return out


def _units(text, start, end):
    units = []
    for s, e in _split_at(text, start, end, r"(?<=[.!?])\s+"):
        if e - s <= NOTE_CHARS:
            units.append((s, e))
            continue
        for ls, le in _split_at(text, s, e, r"(?:\r?\n)+"):
            if le - ls <= NOTE_CHARS:
                units.append((ls, le))
                continue
            pos = ls
            while le - pos > NOTE_CHARS:
                units.append((pos, pos + NOTE_CHARS))
                pos += NOTE_CHARS
            if pos < le:
                units.append((pos, le))
    return units


def _parts(text):
    parts = []
    for start, end in _paragraphs(text):
        if end - start <= NOTE_CHARS:
            parts.append((start, end))
            continue
        cur_start = cur_end = None
        for s, e in _units(text, start, end):
            if cur_start is None:
                cur_start, cur_end = s, e
            elif e - cur_start <= NOTE_CHARS:
                cur_end = e
            else:
                parts.append((cur_start, cur_end))
                cur_start, cur_end = s, e
        if cur_start is not None:
            parts.append((cur_start, cur_end))
    return parts


def _heading_start(text, start):
    before = text[:start].rstrip()
    if not before:
        return None
    line_start = before.rfind("\n") + 1
    line = before[line_start:]
    if not line or len(line) > 80:
        return None
    if re.match(r"^\s*(?:[-*+•]|\d+[.)])\s", line):
        return None
    if line.startswith("#"):
        return line_start
    if line.endswith((".", "!", "?", ",", ";", ":")):
        return None
    if len(line.split()) <= 8:
        return line_start
    return None


def best_part(text, question):
    """The span of text that fits the question best, or None when no part
    shares a word with the question."""
    terms = set(words(question))
    if not terms:
        return None
    parts = _parts(text)
    if not parts:
        return None
    docs = [words(text[s:e]) for s, e in parts]
    scores = _bm25(terms, docs)
    best = None
    for i, score in enumerate(scores):
        if score > 0 and (best is None or score > scores[best]):
            best = i
    if best is None:
        return None
    start, end = parts[best]
    heading = _heading_start(text, start)
    if heading is not None and end - heading <= NOTE_CHARS:
        start = heading
    j = best + 1
    while j < len(parts) and parts[j][1] - start <= NOTE_CHARS:
        end = parts[j][1]
        j += 1
    j = best - 1
    while j >= 0:
        cand = parts[j][0]
        heading = _heading_start(text, cand)
        if heading is not None and end - heading <= NOTE_CHARS:
            start = heading
        elif end - cand <= NOTE_CHARS:
            start = cand
        else:
            break
        j -= 1
    return start, end


def part_for(text, question):
    """What the AI reads of one note: (text, left out before, left out after)."""
    text = text.strip()
    if len(text) <= NOTE_CHARS:
        return text, False, False
    span = best_part(text, question)
    if span is None:
        return text[:NOTE_CHARS], False, True
    start, end = span
    return text[start:end], start > 0, end < len(text)


def pick(notes, question, limit=PICK_LIMIT):
    terms = set(words(question))
    if not terms or not notes:
        return []
    docs = []
    for note in notes:
        text = note["text"]
        if len(text.strip()) > NOTE_CHARS:
            span = best_part(text.strip(), question)
            if span is not None:
                text = text.strip()[span[0]:span[1]]
        docs.append(words(text))
    scores = _bm25(terms, docs)
    scored = [(score, note) for score, note in zip(scores, notes) if score > 0]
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
