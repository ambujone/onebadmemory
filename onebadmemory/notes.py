"""Reading notes from a folder."""

import os

MAX_SIZE = 100 * 1024
SUFFIXES = (".txt", ".md")
PULLED = "pulled-out"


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
