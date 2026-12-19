"""Start onebadmemory."""

import argparse
import os
import shutil
import sys
import tempfile

from . import notes, server


def demo_copy():
    folder = tempfile.mkdtemp(prefix="onebadmemory-demo-")
    demo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo")
    shutil.copytree(demo, folder, dirs_exist_ok=True)
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m onebadmemory")
    parser.add_argument("folder", nargs="?", help="folder with your notes")
    parser.add_argument("--demo", action="store_true", help="use a fresh copy of the demo notes")
    args = parser.parse_args(argv)
    if args.demo and args.folder:
        parser.error("give a folder or --demo, not both")
    if not args.demo and not args.folder:
        parser.error("give a folder or --demo")

    if args.demo:
        folder = demo_copy()
    else:
        folder = os.path.abspath(os.path.expanduser(args.folder))
        if not os.path.isdir(folder):
            print(f"The folder {args.folder} does not exist.", file=sys.stderr)
            return 1
    found, _ = notes.read_notes(folder)
    if not found:
        print(f"The folder {server.display_path(folder)} has no notes.", file=sys.stderr)
        return 1

    httpd = server.make_server(folder)
    print(f"http://127.0.0.1:{httpd.server_address[1]}/", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
