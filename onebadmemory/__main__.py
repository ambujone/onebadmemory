"""Start onebadmemory."""

import argparse
import os
import shutil
import sys
import tempfile

from . import model, notes, server


def demo_copy():
    folder = tempfile.mkdtemp(prefix="onebadmemory-demo-")
    demo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo")
    shutil.copytree(demo, folder, dirs_exist_ok=True)
    return folder


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python3 -m onebadmemory")
    parser.add_argument("folder", nargs="?", help="folder with your notes")
    parser.add_argument("--demo", action="store_true", help="use a fresh copy of the demo notes")
    parser.add_argument("--model", default=None, help="model name or folder")
    parser.add_argument("--api", metavar="URL", help="use a model server that runs already, such as Ollama")
    parser.add_argument("--yes", action="store_true", help="do not ask before the download")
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

    api = None
    name = args.model
    if args.api:
        try:
            api = model.api_base(args.api)
        except ValueError as e:
            print(str(e), file=sys.stderr)
            return 1
        names = model.list_models(api)
        name, message, code = model.resolve_model(names, name, api)
        if message:
            print(message, file=sys.stderr)
            if code == 2:
                for listed in names:
                    print(listed, file=sys.stderr)
            return code
    else:
        if name is None:
            name = model.DEFAULT_MODEL
        if not model.find_frugl():
            print("Install frugl: brew install ambujone/tap/frugl or use --api.", file=sys.stderr)
            return 1
        if not args.yes and not model.is_cached(name):
            try:
                answer = input(model.DOWNLOAD_QUESTION)
            except (EOFError, KeyboardInterrupt):
                answer = ""
            if answer.strip().lower() not in ("y", "yes"):
                return 1

    m = model.Model(name, api=api)
    m.start()
    try:
        httpd = server.make_server(folder, m, demo=args.demo)
    except OSError:
        m.stop()
        print("No free port between 8500 and 8599 on this computer.", file=sys.stderr)
        return 1
    print(f"http://127.0.0.1:{httpd.server_address[1]}/", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        m.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
