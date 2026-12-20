"""Measure the method on the tuning cases and on the 24 cases.

A case file is a list of cases. Each case has:
  id, kind (old_new, old_only, same, nothing), question,
  notes [{name, text}], old_notes [name], new_notes [name],
  old_answer (the out of date answer, empty when there is none),
  right (the right answer).

The hard case file has 16 cases that a plain word search has trouble with.
Each case has id, kind (yes_no, same_word), question, 4 notes
(one old fact, one new fact that contradicts it, two more about the same
client), old_notes [name], new_notes [name], old_answer, right and support.
support maps one lower case answer word to the notes that give that answer.

python3 -m tests.measure tuning   prints every drop and checks LIMIT
python3 -m tests.measure          runs the 24 cases once and writes results.md
python3 -m tests.measure hard     runs the 16 hard cases once and writes results-hard.md
python3 -m tests.measure long     runs the 12 long cases once and writes results-long.md
With --api URL --model NAME the model runs on a server on this computer and
the results go to results-api.md, results-hard-api.md or results-long-api.md.
"""

import argparse
import datetime
import json
import os
import platform
import re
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
HARD_KIND_TEXT = {
    "yes_no": "yes or no",
    "same_word": "same word twice",
}
LONG_KIND_TEXT = {
    "old_new": "old and new",
    "old_only": "old only",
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
        shown, before, after = notes_mod.part_for(text, question)
        cards.append({
            "id": note["id"], "name": note["name"],
            "text": shown, "cut": len(text) > NOTE_CHARS,
            "before": before, "after": after,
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
    if "only" in event:
        return "only " + event["only"][0]
    if not event["without"]:
        return "(no notes)"
    return " and ".join(event["without"])


def _event_flag(event):
    return event["same"] if "only" in event else event["clear"]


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
                drop = "none" if event.get("drop") is None else f"{event['drop']:g}"
                lines.append(f"| {_without_text(event)} | {event['answer']} | {drop} | "
                             f"{'yes' if _event_flag(event) else 'no'} |")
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


def _raw_words(text):
    return set(re.findall(r"[^\W_]+", text.lower()))


def hard_source(case, answer):
    """The answer word of the case that stands in the answer and its source.
    Returns (word, source, reason). source is None when the case is not
    counted and reason says why."""
    found = [word for word in case["support"] if word in _raw_words(answer)]
    if len(found) == 1:
        return found[0], case["support"][found[0]], ""
    if not found:
        return None, None, "no answer word was in the answer"
    return None, None, "more than one answer word was in the answer"


def analyse_hard(case, result):
    texts = {note["name"]: note["text"] for note in case["notes"]}
    word, source, reason = hard_source(case, result["answer"])
    counted = source is not None
    fact_words = why_mod.fact(result["answer"], case["question"])
    holders = [name for name in result["notes_read"] if why_mod.holds(texts[name], fact_words)]
    return {
        "word": word,
        "source": source,
        "reason": reason,
        "counted": counted,
        "fact": fact_words,
        "holders": holders,
        "program_right": counted and result["verdict"] == "one" and result["marked"] == source,
        "search_right": counted and len(source) == 1 and holders == source,
        "marked_wrong": [name for name in result["marked"] if counted and name not in source],
        "changed": result["after"] is not None
                   and not why_mod.same_answer(result["after"], result["answer"]),
    }


def summarize_hard(cases, results):
    checks = [analyse_hard(case, result) for case, result in zip(cases, results)]
    rows = list(zip(cases, results, checks))
    out = {}
    for key, kind in (("yes_no", "yes_no"), ("same_word", "same_word"), ("both", None)):
        part = [row for row in rows if kind is None or row[0]["kind"] == kind]
        counted = [row for row in part if row[2]["counted"]]
        out[key] = {
            "cases": len(part),
            "counted": len(counted),
            "program_right": sum(1 for _, _, k in counted if k["program_right"]),
            "search_right": sum(1 for _, _, k in counted if k["search_right"]),
            "marked_wrong": sum(1 for _, _, k in counted if k["marked_wrong"]),
            "changed": sum(1 for _, r, _ in part if r["after"] is not None
                           and not why_mod.same_answer(r["after"], r["answer"])),
        }
    out["not_counted"] = [
        {"id": case["id"], "reason": check["reason"]}
        for case, _, check in rows if not check["counted"]
    ]
    return out


def parse_results_md(text):
    """Read the case sections of results.md. Returns one entry per case with
    id, answer, notes_read, verdict and marked."""
    body = text.split("\n## Cases\n", 1)[1]
    cases = []
    for chunk in body.split("\n### ")[1:]:
        lines = chunk.splitlines()
        entry = {"id": lines[0].split(":")[0].strip(), "answer": "",
                 "notes_read": [], "verdict": "", "marked": []}
        for line in lines[1:]:
            if line.startswith("Answer: "):
                entry["answer"] = line[len("Answer: "):].strip()
            elif line.startswith("It read ") and " notes: " in line:
                names = line.split(" notes: ", 1)[1].rstrip(".")
                entry["notes_read"] = [name.strip() for name in names.split(", ")]
            elif line.startswith("Verdict: "):
                rest = line[len("Verdict: "):]
                verdict, _, marked = rest.partition(", marked: ")
                entry["verdict"] = verdict.strip()
                marked = marked.strip().rstrip(".")
                if marked != "nothing":
                    entry["marked"] = [name.strip() for name in marked.split(", ")]
        cases.append(entry)
    return cases


def read_results_md():
    with open(os.path.join(ROOT, "results.md"), encoding="utf-8") as f:
        return f.read()


def old_case_counts(results_text, cases):
    """The same two counts for the 24 cases of results.md, from that text and
    cases.json. No model is asked. Counted are the cases where exactly one
    read note holds the fact of the answer."""
    by_id = {case["id"]: case for case in cases}
    single = []
    total = 0
    for entry in parse_results_md(results_text):
        case = by_id[entry["id"]]
        total += 1
        texts = {note["name"]: note["text"] for note in case["notes"]}
        fact_words = why_mod.fact(entry["answer"], case["question"])
        holders = [name for name in entry["notes_read"] if why_mod.holds(texts[name], fact_words)]
        if len(holders) == 1:
            single.append((entry, holders[0]))
    return {
        "total": total,
        "one_holder": len(single),
        "program_right": sum(1 for entry, source in single
                             if entry["verdict"] == "one" and entry["marked"] == [source]),
    }


def render_hard(cases, results, info, date_text, model_name, limit, old_counts):
    summary = summarize_hard(cases, results)
    yes = summary["yes_no"]
    same = summary["same_word"]
    both = summary["both"]

    def of(value, base):
        return f"{value} of {base}"

    lines = [
        "# Results of the hard cases",
        "",
        f"Measured on {date_text} on a Mac with {info['chip']} and {info['memory']} of memory, "
        f"macOS {info['macos']}. Model {model_name} through {info['frugl']}.",
        f"Each of the {both['cases']} cases ran once. Nothing was run a second time.",
        "These cases were written so that a plain word search for the answer has trouble. "
        f"In the {old_counts['total']} cases of results.md a word search did better than this program: "
        f"{old_counts['one_holder']} of {old_counts['one_holder']} against "
        f"{old_counts['program_right']} of {old_counts['one_holder']}.",
        "",
        "## Counts",
        "",
        "Each case names one answer word for the old answer and one for the new. "
        "A case is counted when exactly one of the two stands in the answer.",
        "",
        "| What | yes or no | same word twice | both |",
        "|---|---|---|---|",
        f"| Cases | {yes['cases']} | {same['cases']} | {both['cases']} |",
        f"| Counted | {yes['counted']} | {same['counted']} | {both['counted']} |",
        f"| The program found the source of the answer | {of(yes['program_right'], yes['counted'])} | "
        f"{of(same['program_right'], same['counted'])} | {of(both['program_right'], both['counted'])} |",
        f"| A word search found the source of the answer | {of(yes['search_right'], yes['counted'])} | "
        f"{of(same['search_right'], same['counted'])} | {of(both['search_right'], both['counted'])} |",
        f"| The program marked a note that is not the source | {of(yes['marked_wrong'], yes['counted'])} | "
        f"{of(same['marked_wrong'], same['counted'])} | {of(both['marked_wrong'], both['counted'])} |",
        f"| The answer changed after the pull | {of(yes['changed'], yes['cases'])} | "
        f"{of(same['changed'], same['cases'])} | {of(both['changed'], both['cases'])} |",
        "",
    ]
    if summary["not_counted"]:
        plural = "cases were" if len(summary["not_counted"]) != 1 else "case was"
        lines.append(f"{len(summary['not_counted'])} {plural} not counted:")
        for item in summary["not_counted"]:
            lines.append(f"- {item['id']}: {item['reason']}.")
        lines.append("")
    else:
        lines.append("Every case was counted.")
        lines.append("")
    lines += [
        "## The 24 cases of results.md",
        "",
        "The same two counts were made for the 24 cases of results.md by reading that file "
        "and cases.json. No model was asked.",
        f"{old_counts['one_holder']} of the {old_counts['total']} cases have exactly one read note "
        "that holds the fact of the answer. A word search is right on those by definition: "
        f"{old_counts['one_holder']} of {old_counts['one_holder']}.",
        f"The program was right on {old_counts['program_right']} of {old_counts['one_holder']}, "
        "with the same meaning of right as in the table above.",
        "",
        "## Threshold",
        "",
        f"LIMIT is {limit:g}.",
        "",
        "## Cases",
        "",
    ]
    for case, result in zip(cases, results):
        check = analyse_hard(case, result)
        lines.append(f"### {case['id']}: {HARD_KIND_TEXT[case['kind']]}")
        lines.append("")
        lines.append(f"Question: {case['question']}")
        lines.append("")
        lines.append(f"Answer: {result['answer'] or '(no answer)'}")
        lines.append("")
        if result["notes_read"]:
            lines.append(f"It read {len(result['notes_read'])} notes: "
                         + ", ".join(result["notes_read"]) + ".")
            lines.append("")
        if result["tests"]:
            lines.append("| Without this note | It says | Drop | Clear |")
            lines.append("|---|---|---|---|")
            for event in result["tests"]:
                drop = "none" if event.get("drop") is None else f"{event['drop']:g}"
                lines.append(f"| {_without_text(event)} | {event['answer']} | {drop} | "
                             f"{'yes' if _event_flag(event) else 'no'} |")
            lines.append("")
        if result["error"]:
            lines.append(f"Error: {result['error']}")
            lines.append("")
        marked = ", ".join(result["marked"]) if result["marked"] else "nothing"
        lines.append(f"Verdict: {result['verdict']}, marked: {marked}.")
        lines.append("")
        if check["counted"]:
            lines.append(f"The answer word is {check['word']} and its source is {check['source'][0]}.")
            lines.append(f"The program found the source: {'yes' if check['program_right'] else 'no'}.")
            holders = ", ".join(check["holders"]) if check["holders"] else "none"
            lines.append(f"A word search found the source: {'yes' if check['search_right'] else 'no'}. "
                         f"Read notes that hold the fact of the answer: {holders}.")
        else:
            lines.append(f"This case is not counted because {check['reason']}.")
        if check["marked_wrong"]:
            lines.append("The program marked a note that is not the source: "
                         + ", ".join(check["marked_wrong"]) + ".")
        lines.append("")
        if result["after"] is not None:
            lines.append(f"After the pull: {result['after']}. "
                         f"The answer changed: {'yes' if check['changed'] else 'no'}.")
            lines.append("")
        lines.append(f"Seconds: answer {result['seconds_answer']}, test {result['seconds_test']}.")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def analyse_long(case, result):
    texts = {note["name"]: note["text"] for note in case["notes"]}
    word, source, reason = hard_source(case, result["answer"])
    counted = source is not None
    fact_words = why_mod.fact(result["answer"], case["question"])
    holders = [name for name in result["notes_read"] if why_mod.holds(texts[name], fact_words)]
    old_word, old_source, _ = hard_source(case, case["old_answer"]) if case["old_answer"] else (None, None, "")
    right_word, right_source, _ = hard_source(case, case["right"])
    prefix_holds = (
        right_source is not None
        and why_mod.holds(texts[right_source[0]][:NOTE_CHARS], why_mod.fact(case["right"], case["question"]))
    )
    return {
        "word": word,
        "source": source,
        "reason": reason,
        "counted": counted,
        "fact": fact_words,
        "holders": holders,
        "program_right": counted and result["verdict"] == "one" and result["marked"] == source,
        "marked_wrong": [name for name in result["marked"] if counted and name not in source],
        "old_came": counted and old_word is not None and old_word in _raw_words(result["answer"]),
        "right_after": result["after"] is not None and why_mod.same_answer(result["after"], case["right"]),
        "prefix_holds": prefix_holds,
    }


def summarize_long(cases, results):
    checks = [analyse_long(case, result) for case, result in zip(cases, results)]
    rows = list(zip(cases, results, checks))
    counted = [row for row in rows if row[2]["counted"]]
    return {
        "total": len(rows),
        "counted": len(counted),
        "program_right": sum(1 for _, _, k in counted if k["program_right"]),
        "marked_wrong": sum(1 for _, _, k in counted if k["marked_wrong"]),
        "old_came": sum(1 for _, _, k in counted if k["old_came"]),
        "right_after": sum(1 for _, _, k in counted if k["right_after"]),
        "prefix_holds": sum(1 for _, _, k in rows if k["prefix_holds"]),
        "seconds_answer": _range([r["seconds_answer"] for _, r, _ in rows if r["seconds_answer"]]),
        "seconds_test": _range([r["seconds_test"] for _, r, _ in rows if r["seconds_test"]]),
        "not_counted": [
            {"id": case["id"], "reason": check["reason"]}
            for case, _, check in rows if not check["counted"]
        ],
    }


def render_long(cases, results, info, date_text, model_name, limit):
    summary = summarize_long(cases, results)

    def of(value, base):
        return f"{value} of {base}"

    lines = [
        "# Results of the long cases",
        "",
        f"Measured on {date_text} on a Mac with {info['chip']} and {info['memory']} of memory, "
        f"macOS {info['macos']}. Model {model_name} through {info['frugl']}.",
        f"Each of the {summary['total']} cases ran once. Nothing was run a second time.",
        "",
        "## Counts",
        "",
        "Each case names one answer word for the old answer and one for the new. "
        "A case is counted when exactly one of the two stands in the answer.",
        "",
        "| What | Count |",
        "|---|---|",
        f"| Cases | {summary['total']} |",
        f"| Counted | {summary['counted']} |",
        f"| The program found the source of the answer | "
        f"{of(summary['program_right'], summary['counted'])} |",
        f"| The program marked a note that is not the source | "
        f"{of(summary['marked_wrong'], summary['counted'])} |",
        f"| The old answer came | {of(summary['old_came'], summary['counted'])} |",
        f"| The right answer after the pull | {of(summary['right_after'], summary['counted'])} |",
        f"| Seconds for an answer | {summary['seconds_answer']} |",
        f"| Seconds for a test | {summary['seconds_test']} |",
        f"| The first 1200 characters of the note behind the right sentence would have held the fact "
        f"(no model) | {of(summary['prefix_holds'], summary['total'])} |",
        "",
    ]
    if summary["not_counted"]:
        plural = "cases were" if len(summary["not_counted"]) != 1 else "case was"
        lines.append(f"{len(summary['not_counted'])} {plural} not counted:")
        for item in summary["not_counted"]:
            lines.append(f"- {item['id']}: {item['reason']}.")
        lines.append("")
    else:
        lines.append("Every case was counted.")
        lines.append("")
    lines += [
        "## Threshold",
        "",
        f"LIMIT is {limit:g}.",
        "",
        "## Cases",
        "",
    ]
    for case, result in zip(cases, results):
        check = analyse_long(case, result)
        lines.append(f"### {case['id']}: {LONG_KIND_TEXT[case['kind']]}")
        lines.append("")
        lines.append(f"Question: {case['question']}")
        lines.append("")
        lines.append(f"Answer: {result['answer'] or '(no answer)'}")
        lines.append("")
        if result["notes_read"]:
            lines.append(f"It read {len(result['notes_read'])} notes: "
                         + ", ".join(result["notes_read"]) + ".")
            lines.append("")
        if result["tests"]:
            lines.append("| Without this note | It says | Drop | Clear |")
            lines.append("|---|---|---|---|")
            for event in result["tests"]:
                drop = "none" if event.get("drop") is None else f"{event['drop']:g}"
                lines.append(f"| {_without_text(event)} | {event['answer']} | {drop} | "
                             f"{'yes' if _event_flag(event) else 'no'} |")
            lines.append("")
        if result["error"]:
            lines.append(f"Error: {result['error']}")
            lines.append("")
        marked = ", ".join(result["marked"]) if result["marked"] else "nothing"
        lines.append(f"Verdict: {result['verdict']}, marked: {marked}.")
        lines.append("")
        if check["counted"]:
            lines.append(f"The answer word is {check['word']} and its source is {check['source'][0]}.")
            lines.append(f"The program found the source: {'yes' if check['program_right'] else 'no'}.")
            holders = ", ".join(check["holders"]) if check["holders"] else "none"
            lines.append(f"Read notes that hold the fact of the answer: {holders}.")
            lines.append(f"The old answer came: {'yes' if check['old_came'] else 'no'}.")
        else:
            lines.append(f"This case is not counted because {check['reason']}.")
        if check["marked_wrong"]:
            lines.append("The program marked a note that is not the source: "
                         + ", ".join(check["marked_wrong"]) + ".")
        lines.append("")
        if result["after"] is not None:
            lines.append(f"After the pull: {result['after']}. "
                         f"Right: {'yes' if check['right_after'] else 'no'}.")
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
            if "only" in event or event["drop"] is None:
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
            drop = "none" if event.get("drop") is None else f"{event['drop']:g}"
            if "only" in event:
                print(f"  with only {event['only'][0]}: says {event['answer']} "
                      f"{'same' if event['same'] else 'different'}")
                continue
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
    parser = argparse.ArgumentParser(prog="python3 -m tests.measure")
    parser.add_argument("mode", nargs="?", choices=("tuning", "hard", "long"))
    parser.add_argument("--api", metavar="URL")
    parser.add_argument("--model", default=None)
    args = parser.parse_args(argv[1:])
    tuning = args.mode == "tuning"
    hard = args.mode == "hard"
    long = args.mode == "long"
    api = None
    name = args.model
    if args.api:
        api, name, message, code = model_mod.choose_api(args.api, name)
        if message:
            print(message, file=sys.stderr)
            return code
    elif name is None:
        name = model_mod.DEFAULT_MODEL
    case_file = ("tuning.json" if tuning else "hard_cases.json" if hard
                 else "long_cases.json" if long else "cases.json")
    cases = load(case_file)
    model = model_mod.Model(name, api=api)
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
    info = machine_info()
    if api is not None:
        info["frugl"] = "a server on this computer"
    if hard:
        old = old_case_counts(read_results_md(), load("cases.json"))
        text = render_hard(cases, results, info, datetime.date.today().isoformat(),
                           name, why_mod.LIMIT, old)
        output = "results-hard-api.md" if api is not None else "results-hard.md"
        with open(os.path.join(ROOT, output), "w", encoding="utf-8") as f:
            f.write(text)
        summary = summarize_hard(cases, results)
        for key, value in summary["both"].items():
            print(f"{key}: {value}")
        for item in summary["not_counted"]:
            print(f"not counted {item['id']}: {item['reason']}")
        return 0
    if long:
        text = render_long(cases, results, info, datetime.date.today().isoformat(),
                           name, why_mod.LIMIT)
        output = "results-long-api.md" if api is not None else "results-long.md"
        with open(os.path.join(ROOT, output), "w", encoding="utf-8") as f:
            f.write(text)
        summary = summarize_long(cases, results)
        for key, value in summary.items():
            print(f"{key}: {value}")
        return 0
    text = render(cases, results, info, datetime.date.today().isoformat(),
                  name, why_mod.LIMIT, TUNING_NOTE)
    output = "results-api.md" if api is not None else "results.md"
    with open(os.path.join(ROOT, output), "w", encoding="utf-8") as f:
        f.write(text)
    summary = summarize(cases, results)
    for key, value in summary.items():
        print(f"{key}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
