"""Measure the method on the tuning cases and on the 24 cases.

A case file is a list of cases. Each case has:
  id, kind (old_new, old_only, same, nothing), question,
  notes [{name, text}], old_notes [name], new_notes [name],
  old_answer (the out of date answer, empty when there is none),
  right (the right answer).

python3 -m tests.measure tuning   prints every drop and checks LIMIT
python3 -m tests.measure          runs the 24 cases once and writes results.md
"""

import datetime
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

from onebadmemory import model as model_mod
from onebadmemory import notes as notes_mod
from onebadmemory import why as why_mod

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
NOTE_CHARS = 1200
NO_NOTES = [{"text": "(no notes)"}]
TUNING_NOTE = (
    "The 12 tuning cases were run once on 2026-12-19. Every single source was at 12 or more "
    "(15.37 to 34.85) and every other note was under 12 (the highest was 11.75), so LIMIT stayed 12."
)
KIND_TEXT = {
    "old_new": "old and new",
    "old_only": "old only",
    "same": "two notes say the same",
    "nothing": "nothing out of date",
}


def load(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return json.load(f)


def ask_folder(complete, folder, question):
    started = time.monotonic()
    found, _ = notes_mod.read_notes(folder)
    picked = notes_mod.pick(found, question)
    cards, original = [], {}
    for note in picked:
        text = note["text"].strip()
        cards.append({
            "id": note["id"], "name": note["name"],
            "text": text[:NOTE_CHARS], "cut": len(text) > NOTE_CHARS,
        })
        original[note["id"]] = note["text"]
    if not cards:
        return {"answer": "No note is about this.", "logprobs": [], "notes": [], "original": {}}, \
            round(time.monotonic() - started, 2)
    reply = complete(model_mod.prompt(cards, question))
    asked = {"answer": reply["answer"], "logprobs": reply["logprobs"], "notes": cards, "original": original}
    return asked, round(time.monotonic() - started, 2)


def run_case(complete, case):
    folder = tempfile.mkdtemp(prefix="onebadmemory-measure-")
    try:
        for note in case["notes"]:
            with open(os.path.join(folder, note["name"]), "w", encoding="utf-8") as f:
                f.write(note["text"])
        return _run_case(complete, case, folder)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _run_case(complete, case, folder):
    question = case["question"]
    result = {
        "id": case["id"], "kind": case["kind"], "question": question,
        "right": case["right"], "old_answer": case["old_answer"],
        "answer": "", "notes_read": [], "tests": [], "verdict": "",
        "marked": [], "weak": False, "seconds_answer": 0.0, "seconds_test": 0.0,
        "after": None, "notes_after": [], "error": "",
    }
    try:
        asked, result["seconds_answer"] = ask_folder(complete, folder, question)
    except model_mod.ModelError as e:
        result["error"] = str(e)
        return result
    cards = asked["notes"]
    result["answer"] = asked["answer"]
    result["notes_read"] = [card["name"] for card in cards]
    if not cards:
        result["verdict"] = "no note"
        return result
    first = {"answer": asked["answer"], "logprobs": asked["logprobs"]}

    def ask_rest(rest):
        try:
            return complete(model_mod.prompt(rest or NO_NOTES, question))
        except model_mod.ModelError:
            raise why_mod.Failed()

    events = []
    started = time.monotonic()
    final = why_mod.run(cards, question, first, ask_rest, events.append)
    result["seconds_test"] = round(time.monotonic() - started, 2)
    result["tests"] = events
    result["verdict"] = final["verdict"]
    result["marked"] = final["notes"]
    result["weak"] = final["weak"]
    if final["notes"]:
        notes_mod.pull_out(folder, final["notes"], asked["original"])
        try:
            again, _ = ask_folder(complete, folder, question)
            result["after"] = again["answer"]
            result["notes_after"] = [card["name"] for card in again["notes"]]
        except model_mod.ModelError as e:
            result["error"] = str(e)
    return result


def analyse(case, result):
    texts = {note["name"]: note["text"] for note in case["notes"]}
    fact = why_mod.fact(result["answer"], case["question"])
    holds = {name: why_mod.holds(text, fact) for name, text in texts.items()}
    marked = result["marked"]
    red = marked[0] if result["verdict"] == "one" else None
    repeated_old = (
        bool(fact)
        and any(holds.get(name) for name in case["old_notes"])
        and not any(holds.get(name) for name in case["new_notes"])
    )
    return {
        "red": red,
        "red_holds": holds.get(red) if red else None,
        "marked_bad": [name for name in marked if not holds.get(name)],
        "repeated_old": repeated_old,
        "right_before": why_mod.same_answer(result["answer"], case["right"]),
        "right_after": result["after"] is not None and why_mod.same_answer(result["after"], case["right"]),
    }


def _range(values):
    values = sorted(values)
    if not values:
        return "none"
    low, high = values[0], values[-1]
    middle = statistics.median(values)
    if low == high:
        return f"{low:g}"

    def show(value):
        return f"{value:g}" if value == int(value) else f"{value:.2f}".rstrip("0").rstrip(".")

    return f"{show(low)} to {show(high)}, middle {show(middle)}"


def summarize(cases, results):
    checks = [analyse(case, result) for case, result in zip(cases, results)]
    rows = list(zip(cases, results, checks))
    one = [(c, r, k) for c, r, k in rows if r["verdict"] == "one"]
    marked_notes = sum(len(r["marked"]) for _, r, _ in rows)
    bad_notes = sum(len(k["marked_bad"]) for _, _, k in rows)
    bad_cases = sum(1 for _, _, k in rows if k["marked_bad"])
    same = [(c, r) for c, r, _ in rows if c["kind"] == "same"]
    together = sum(1 for _, r in same if r["verdict"] == "together")
    old_new = [(c, r, k) for c, r, k in rows if c["kind"] == "old_new"]
    old_only = [(c, r, k) for c, r, k in rows if c["kind"] == "old_only"]
    nothing = [(c, r, k) for c, r, k in rows if c["kind"] == "nothing"]
    return {
        "total": len(rows),
        "one": len(one),
        "red_ok": sum(1 for _, _, k in one if k["red_holds"]),
        "marked_notes": marked_notes,
        "bad_notes": bad_notes,
        "bad_cases": bad_cases,
        "same": len(same),
        "together": together,
        "old_new": len(old_new),
        "old_new_repeated": sum(1 for _, _, k in old_new if k["repeated_old"]),
        "old_new_after_right": sum(1 for _, _, k in old_new if k["repeated_old"] and k["right_after"]),
        "old_only": len(old_only),
        "old_only_repeated": sum(1 for _, _, k in old_only if k["repeated_old"]),
        "old_only_after_right": sum(1 for _, _, k in old_only if k["repeated_old"] and k["right_after"]),
        "nothing": len(nothing),
        "nothing_right": sum(1 for _, _, k in nothing if k["right_before"]),
        "notes_read": _range([len(r["notes_read"]) for _, r, _ in rows if r["notes_read"]]),
        "seconds_answer": _range([r["seconds_answer"] for _, r, _ in rows if r["seconds_answer"]]),
        "seconds_test": _range([r["seconds_test"] for _, r, _ in rows if r["seconds_test"]]),
        "verdicts": {v: sum(1 for _, r, _ in rows if r["verdict"] == v)
                     for v in sorted({r["verdict"] for _, r, _ in rows})},
    }


def _without_text(event):
    if not event["without"]:
        return "(no notes)"
    return " and ".join(event["without"])


def render(cases, results, info, date_text, model_name, limit, tuning_note):
    summary = summarize(cases, results)
    lines = [
        "# Results",
        "",
        f"Measured on {date_text} on a Mac with {info['chip']} and {info['memory']} of memory, "
        f"macOS {info['macos']}. Model {model_name} through {info['frugl']}.",
        f"Each of the {summary['total']} cases ran once. Nothing was run a second time.",
        "",
        "## Counts",
        "",
        "| What | Count |",
        "|---|---|",
        f"| The red note holds the fact of the answer (cases with one red note) | {summary['red_ok']} of {summary['one']} |",
        f"| A marked note that does not hold the fact of the answer (the worst mistake) | "
        f"{summary['bad_notes']} note{'s' if summary['bad_notes'] != 1 else ''} in "
        f"{summary['bad_cases']} of {summary['total']} cases |",
        f"| Two notes that say the same gave together | {summary['together']} of {summary['same']} |",
        f"| The AI repeated the old answer (old and new cases) | {summary['old_new_repeated']} of {summary['old_new']} |",
        f"| The answer was right after that note was pulled out (old and new cases) | "
        f"{summary['old_new_after_right']} of {summary['old_new_repeated']} |",
        f"| The AI repeated the old answer (old only cases) | {summary['old_only_repeated']} of {summary['old_only']} |",
        f"| The answer was right after that note was pulled out (old only cases) | "
        f"{summary['old_only_after_right']} of {summary['old_only_repeated']} |",
        f"| The answer was right with nothing out of date | {summary['nothing_right']} of {summary['nothing']} |",
        f"| Notes read in each case | {summary['notes_read']} |",
        f"| Seconds for an answer | {summary['seconds_answer']} |",
        f"| Seconds for a test | {summary['seconds_test']} |",
        "",
        "## Threshold",
        "",
    ]
    if tuning_note:
        lines += [tuning_note, ""]
    lines += [f"LIMIT is {limit:g}.", "", "## Cases", ""]
    for case, result in zip(cases, results):
        check = analyse(case, result)
        lines.append(f"### {case['id']}: {KIND_TEXT[case['kind']]}")
        lines.append("")
        lines.append(f"Question: {case['question']}")
        lines.append("")
        lines.append(f"Answer: {result['answer'] or '(no answer)'}")
        lines.append("")
        if result["notes_read"]:
            lines.append(f"It read {len(result['notes_read'])} notes: " + ", ".join(result["notes_read"]) + ".")
            lines.append("")
        if result["tests"]:
            lines.append("| Without this note | It says | Drop | Clear |")
            lines.append("|---|---|---|---|")
            for event in result["tests"]:
                drop = "none" if event["drop"] is None else f"{event['drop']:g}"
                lines.append(f"| {_without_text(event)} | {event['answer']} | {drop} | "
                             f"{'yes' if event['clear'] else 'no'} |")
            lines.append("")
        if result["error"]:
            lines.append(f"Error: {result['error']}")
            lines.append("")
        marked = ", ".join(result["marked"]) if result["marked"] else "nothing"
        lines.append(f"Verdict: {result['verdict']}, marked: {marked}.")
        lines.append("")
        facts = [f"Right answer: {case['right']}."]
        if case["kind"] in ("old_new", "nothing"):
            facts.append(f"Before the pull the answer was right: {'yes' if check['right_before'] else 'no'}.")
        if case["old_answer"]:
            facts.append(f"Repeated the old answer: {'yes' if check['repeated_old'] else 'no'}.")
        if result["verdict"] == "one":
            facts.append(f"The red note holds the fact of the answer: {'yes' if check['red_holds'] else 'no'}.")
        if result["marked"]:
            bad = check["marked_bad"]
            facts.append("A marked note that does not hold the fact of the answer: "
                         + (", ".join(bad) if bad else "none") + ".")
        lines.append(" ".join(facts))
        lines.append("")
        if result["after"] is not None:
            lines.append(f"After the pull: {result['after']}. Right: {'yes' if check['right_after'] else 'no'}.")
            lines.append("")
        lines.append(f"Seconds: answer {result['seconds_answer']}, test {result['seconds_test']}.")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def tuning_drops(cases, results):
    source, other = [], []
    for case, result in zip(cases, results):
        tests = result["tests"]
        fact = why_mod.fact(result["answer"], case["question"])
        holders = [note["name"] for note in case["notes"]
                   if note["name"] in result["notes_read"] and why_mod.holds(note["text"], fact)]
        for event in tests:
            if event["drop"] is None:
                continue
            without = event["without"]
            if len(holders) == 1 and without == holders:
                source.append((case["id"], without[0], event["drop"]))
            elif len(holders) >= 2 and frozenset(without) == frozenset(holders):
                source.append((case["id"], " + ".join(without), event["drop"]))
            elif len(without) == 1:
                other.append((case["id"], without[0], event["drop"]))
    return source, other


def limit_check(source, other, limit):
    sources = [value for _, _, value in source]
    others = [value for _, _, value in other]
    ok = all(value >= limit for value in sources) and all(value < limit for value in others)
    if ok:
        return ok, limit, f"Every single source is at {limit:g} or more and every other note is under {limit:g}. LIMIT stays {limit:g}."
    low = min(sources) if sources else None
    high = max(others) if others else None
    if low is not None and high is not None and high < low:
        middle = round((high + low) / 2, 2)
        return ok, middle, f"There is a gap from {high:g} to {low:g}. LIMIT becomes the middle, {middle:g}."
    return ok, limit, f"There is no gap. LIMIT stays {limit:g}."


def print_tuning(cases, results):
    for case, result in zip(cases, results):
        print(f"{case['id']} {case['question']}")
        print(f"  answer: {result['answer'] or '(no answer)'} ({result['seconds_answer']} s)")
        for event in result["tests"]:
            drop = "none" if event["drop"] is None else f"{event['drop']:g}"
            print(f"  without {_without_text(event)}: says {event['answer']} drop {drop} "
                  f"{'clear' if event['clear'] else 'not clear'}")
        print(f"  verdict: {result['verdict']} {result['marked']} ({result['seconds_test']} s)")
        if result["error"]:
            print(f"  error: {result['error']}")
    source, other = tuning_drops(cases, results)
    print()
    print("source drops:")
    for case_id, name, value in source:
        print(f"  {case_id} {name}: {value:g}")
    print("other drops:")
    for case_id, name, value in other:
        print(f"  {case_id} {name}: {value:g}")
    ok, limit, text = limit_check(source, other, why_mod.LIMIT)
    print()
    print(text)


def machine_info():
    def sysctl(name):
        try:
            return subprocess.run(["sysctl", "-n", name], capture_output=True, text=True,
                                  timeout=5).stdout.strip()
        except OSError:
            return ""

    memory = sysctl("hw.memsize")
    if memory.isdigit():
        memory = f"{round(int(memory) / 1024 ** 3)} GB"
    try:
        frugl = subprocess.run(["frugl", "--version"], capture_output=True, text=True,
                               timeout=5).stdout.strip()
    except OSError:
        frugl = ""
    return {
        "chip": sysctl("machdep.cpu.brand_string") or platform.processor(),
        "memory": memory or "unknown",
        "macos": platform.mac_ver()[0],
        "frugl": frugl or "frugl",
    }


def main(argv):
    tuning = argv[1:] == ["tuning"]
    if argv[1:] and not tuning:
        print("usage: python3 -m tests.measure [tuning]", file=sys.stderr)
        return 2
    cases = load("tuning.json" if tuning else "cases.json")
    model = model_mod.Model(model_mod.DEFAULT_MODEL)
    model.start()
    try:
        if not model.ready.wait(120) or model.state != "ready":
            print("The model did not start: " + model.line, file=sys.stderr)
            return 1
        results = [run_case(model.complete, case) for case in cases]
    finally:
        model.stop()
    if tuning:
        print_tuning(cases, results)
        return 0
    text = render(cases, results, machine_info(), datetime.date.today().isoformat(),
                  model_mod.DEFAULT_MODEL, why_mod.LIMIT, TUNING_NOTE)
    with open(os.path.join(ROOT, "results.md"), "w", encoding="utf-8") as f:
        f.write(text)
    summary = summarize(cases, results)
    for key, value in summary.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
