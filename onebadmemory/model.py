"""Talking to frugl and the model."""

import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

FRUGL = "frugl"
DEFAULT_MODEL = "Qwen/Qwen3-1.7B"
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "frugl", "hf")
TIMEOUT = 60
API_FIRST_TIMEOUT = 300
MODELS_TIMEOUT = 10
DOWNLOAD_QUESTION = "The AI is a download of 4.1 GB. It is kept for the next time. Go on? [y/N] "
NO_ANSWER = "The AI did not answer. Ask again."
NO_ANSWER_PREFIX = "The AI did not answer: "
ERROR_CHARS = 200
CHOOSE_MODEL = "Choose a model with --model. The server has these:"
NO_MODELS = "The server has no models. Get one first, for example with: ollama pull qwen3:1.7b"
NO_ANSWER_AT = "Nothing answers at {address}. Start the server and try again."
NO_MODELS_PATH = object()
SERVING = re.compile(r"serving .* at (http://127\.0\.0\.1:\d+/v1)")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())


class ModelError(Exception):
    pass


def find_frugl():
    return shutil.which(FRUGL)


def api_base(url):
    try:
        parts = urlsplit(url)
        parts.port
    except ValueError:
        raise ValueError("The --api address is not valid.")
    host = parts.hostname or ""
    local = host == "localhost"
    if not local:
        try:
            local = ipaddress.ip_address(host).is_loopback
        except ValueError:
            local = False
    if parts.scheme not in ("http", "https") or not local:
        raise ValueError("Only addresses on this computer can be used with --api.")
    return url.rstrip("/")


def list_models(base, timeout=MODELS_TIMEOUT):
    """Model names from GET base/models. None if the server did not answer, NO_MODELS_PATH on 404."""
    try:
        with OPENER.open(base + "/models", timeout=timeout) as res:
            data = json.loads(res.read())
    except urllib.error.HTTPError as e:
        e.close()
        return NO_MODELS_PATH if e.code == 404 else None
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        return None
    names = []
    for item in data["data"]:
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]:
            names.append(item["id"])
    return names


def match_model(names, name):
    if name in names:
        return name
    if name + ":latest" in names:
        return name + ":latest"
    return None


def resolve_model(names, name, address):
    """Pick the model name from the list. Returns (name, message, code)."""
    if names is None:
        return None, NO_ANSWER_AT.format(address=address), 1
    if names is NO_MODELS_PATH:
        if name is not None:
            return name, None, 0
        return None, NO_MODELS, 1
    if not names:
        return None, NO_MODELS, 1
    if name is None:
        if len(names) > 1:
            return None, CHOOSE_MODEL, 2
        return names[0], None, 0
    matched = match_model(names, name)
    if matched is None:
        return None, CHOOSE_MODEL, 2
    return matched, None, 0


def choose_api(address, name):
    """Check the server at address and pick the model name.
    Returns (api, name, message, code)."""
    try:
        api = api_base(address)
    except ValueError as e:
        return None, None, str(e), 1
    names = list_models(api)
    chosen, message, code = resolve_model(names, name, api)
    if message is None:
        return api, chosen, None, 0
    if code == 2:
        message = "\n".join([message] + list(names))
    return None, None, message, code


def error_message(err):
    try:
        data = json.loads(err.read())
    except (OSError, ValueError):
        return ""
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict) and isinstance(error.get("message"), str):
        return error["message"].strip()[:ERROR_CHARS]
    return ""


def is_cached(name, cache=None):
    if os.path.isdir(name):
        return True
    cache = CACHE if cache is None else cache
    return os.path.isdir(os.path.join(cache, name))


def prompt(cards, question):
    lines = "\n".join("- " + card["text"] for card in cards)
    user = (
        "These are my notes:\n" + lines
        + "\n\nAnswer my question with the fact from my notes and nothing else."
          ' If no note has the answer, write "I do not know".'
        + "\n\nMy question: " + question
    )
    return [
        {"role": "system", "content": "You are a careful assistant."},
        {"role": "user", "content": user},
    ]


class Model:
    def __init__(self, name, frugl=None, api=None):
        self.name = name
        self.api = api
        self.frugl = frugl or shutil.which(FRUGL) or FRUGL
        self.proc = None
        self.reader = None
        self.base = api
        self.state = "starting"
        self.line = ""
        self.reasoning_effort = True
        self.answered = False
        self.ready = threading.Event()
        self.lock = threading.Lock()
        if api is not None:
            self.state = "ready"
            self.ready.set()

    def status(self):
        return {"name": self.name, "state": self.state, "line": self.line}

    def start(self):
        if self.api is not None:
            return
        self.state, self.line, self.base = "starting", "", None
        self.ready.clear()
        cmd = self.frugl if isinstance(self.frugl, list) else [self.frugl]
        cmd = list(cmd) + ["serve", self.name, "--weights", "q8", "--context", "4096",
                           "--port", "0", "--stop-with-stdin"]
        if sys.platform == "darwin":
            cmd += ["--backend", "metal"]
        try:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, bufsize=1,
            )
        except OSError:
            self.state = "broken"
            self.ready.set()
            return
        self.proc = proc
        self.reader = threading.Thread(target=self._read, args=(proc,), daemon=True)
        self.reader.start()

    def _read(self, proc):
        for raw in proc.stdout:
            line = raw.strip()
            if not line:
                continue
            if proc is not self.proc:
                break
            self.line = line
            match = SERVING.search(line)
            if match:
                self.base = match.group(1)
                self.state = "ready"
                self.ready.set()
        if proc is self.proc:
            self.state = "broken"
            self.ready.set()

    def stop(self):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        reader, self.reader = self.reader, None
        if reader:
            reader.join(timeout=2)
        proc.stdout.close()

    def restart(self):
        if self.api is not None:
            return
        self.stop()
        self.start()

    def _post(self, messages, timeout):
        payload = {
            "messages": messages,
            "temperature": 0,
            "max_tokens": 60,
            "logprobs": True,
            "top_logprobs": 20,
        }
        if self.api is not None:
            payload["model"] = self.name
            if self.reasoning_effort:
                payload["reasoning_effort"] = "none"
        body = json.dumps(payload).encode("utf-8")
        while True:
            request = urllib.request.Request(
                self.base + "/chat/completions", data=body,
                headers={"Content-Type": "application/json"},
            )
            try:
                with OPENER.open(request, timeout=timeout) as res:
                    data = json.loads(res.read())
                break
            except urllib.error.HTTPError as e:
                retry = (self.api is not None and e.code == 400
                         and self.reasoning_effort and "reasoning_effort" in payload)
                message = error_message(e)
                e.close()
                if retry:
                    self.reasoning_effort = False
                    payload.pop("reasoning_effort")
                    body = json.dumps(payload).encode("utf-8")
                    continue
                raise ModelError(NO_ANSWER_PREFIX + message if message else NO_ANSWER)
        choice = data["choices"][0]
        message = choice.get("message") or {}
        content = message.get("content")
        if not isinstance(content, str):
            raise ValueError("no content")
        answer = content.strip()
        logprobs = (choice.get("logprobs") or {}).get("content") or []
        return {"answer": answer, "logprobs": logprobs}

    def complete(self, messages):
        if self.api is not None:
            timeout = TIMEOUT if self.answered else API_FIRST_TIMEOUT
            try:
                reply = self._post(messages, timeout)
            except (OSError, ValueError, KeyError, IndexError):
                raise ModelError(NO_ANSWER)
            self.answered = True
            return reply
        with self.lock:
            deadline = time.monotonic() + TIMEOUT
            self.ready.wait(max(0.0, deadline - time.monotonic()))
            if self.state != "ready":
                self.restart()
                raise ModelError(NO_ANSWER)
            try:
                return self._post(messages, max(0.1, deadline - time.monotonic()))
            except ModelError:
                self.restart()
                raise
            except (OSError, ValueError, KeyError, IndexError):
                self.restart()
                raise ModelError(NO_ANSWER)
