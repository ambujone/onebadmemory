"""The test that finds which note made the answer, and the verdict."""

from .notes import all_words, words

LIMIT = 12
UNKNOWN = "i do not know"
TURNS = ("and", "or", "but", "no", "not", "except", "until", "to")


class Failed(Exception):
    pass


def has_probs(reply):
    entries = reply.get("logprobs") or []
    return bool(entries) and all(entry.get("top_logprobs") for entry in entries)


def lowest(entry):
    options = entry.get("top_logprobs") or []
    if options:
        return min(option["logprob"] for option in options)
    return entry["logprob"]


def step_prob(entry, token):
    options = entry.get("top_logprobs") or []
    for option in options:
        if option.get("token") == token:
            return option["logprob"]
    if token == entry.get("token"):
        return entry["logprob"]
    return lowest(entry)


def drop(first, without):
    a = first.get("logprobs") or []
    b = without.get("logprobs") or []
    total = 0.0
    for i, fa in enumerate(a):
        if i < len(b):
            fb = b[i]
            total += fa["logprob"] - step_prob(fb, fa["token"])
            if fa["token"] != fb["token"]:
                break
        else:
            total += fa["logprob"] - (lowest(b[-1]) if b else lowest(fa))
            break
    return round(total, 2) + 0.0


def is_unknown(answer):
    return answer.strip().rstrip(".").strip().lower() == UNKNOWN


def normal(answer):
    return " ".join(answer.lower().split()).rstrip(".")


def same_answer(a, b):
    return normal(a) == normal(b)


def answer_changed(a, b):
    """True when the two answers are different facts. All words count, filler
    words too. An answer that only lost or gained words at the end is the same
    fact, unless the next word starts with a digit or turns it around."""
    wa, wb = all_words(a), all_words(b)
    if not wa or not wb:
        return True
    short, longer = (wa, wb) if len(wa) <= len(wb) else (wb, wa)
    if short != longer[:len(short)]:
        return True
    if len(short) == len(longer):
        return False
    next_word = longer[len(short)]
    return next_word[0].isdigit() or next_word in TURNS


def fact(answer, question):
    asked = set(words(question))
    return [word for word in words(answer) if word not in asked]


def holds(text, fact_words):
    if not fact_words:
        return False
    found = set(words(text))
    return all(word in found for word in fact_words)


def weak_fact(answer, question):
    found = fact(answer, question)
    return set(found) if found else {normal(answer)}


def _clear(first, reply, weak, limit, question):
    if weak:
        return None, weak_fact(reply["answer"], question) != weak_fact(first["answer"], question)
    if not has_probs(reply):
        raise Failed()
    value = drop(first, reply)
    return value, value >= limit and answer_changed(first["answer"], reply["answer"])


def same_fact(first, reply, weak, question):
    if weak:
        return weak_fact(reply["answer"], question) == weak_fact(first["answer"], question)
    return not answer_changed(first["answer"], reply["answer"])


def run(cards, question, first, ask, send, limit=LIMIT):
    """Run the tests for one answer. cards are in prompt order. ask(cards)
    returns a reply or raises Failed. send(event) returns False when the page
    is gone. Returns the final event, or None when the page is gone."""
    weak = not has_probs(first)
    first_answer = first["answer"]
    if is_unknown(first_answer):
        return {"verdict": "unknown", "notes": [], "weak": weak}
    clear = []
    for note in reversed(cards):
        rest = [card for card in cards if card["id"] != note["id"]]
        try:
            reply = ask(rest)
            value, is_clear = _clear(first, reply, weak, limit, question)
        except Failed:
            return {"verdict": "unfinished", "notes": [], "weak": weak}
        event = {"without": [note["id"]], "answer": reply["answer"], "drop": value, "clear": is_clear}
        if send(event) is False:
            return None
        if is_clear:
            clear.append((value if value is not None else 0, note["id"]))
    if len(clear) == 1:
        return {"verdict": "one", "notes": [clear[0][1]], "weak": weak}
    if len(clear) > 1:
        clear.sort(key=lambda item: -item[0])
        by_id = {card["id"]: card for card in cards}
        stay = []
        for _, note_id in clear:
            try:
                reply = ask([by_id[note_id]])
            except Failed:
                return {"verdict": "unfinished", "notes": [], "weak": weak}
            same = same_fact(first, reply, weak, question)
            event = {"only": [note_id], "answer": reply["answer"], "same": same}
            if send(event) is False:
                return None
            if same:
                stay.append(note_id)
        if len(stay) == 1:
            return {"verdict": "one", "notes": stay, "weak": weak}
        if len(stay) > 1:
            return {"verdict": "several", "notes": stay, "weak": weak}
        return {"verdict": "several", "notes": [note_id for _, note_id in clear], "weak": weak}
    holders = [card["id"] for card in cards if holds(card["text"], fact(first_answer, question))]
    if len(holders) >= 2:
        rest = [card for card in cards if card["id"] not in holders]
        try:
            reply = ask(rest)
            value, is_clear = _clear(first, reply, weak, limit, question)
        except Failed:
            return {"verdict": "unfinished", "notes": [], "weak": weak}
        event = {"without": holders, "answer": reply["answer"], "drop": value, "clear": is_clear}
        if send(event) is False:
            return None
        if is_clear:
            return {"verdict": "together", "notes": holders, "weak": weak}
    try:
        reply = ask([])
    except Failed:
        return {"verdict": "unfinished", "notes": [], "weak": weak}
    if not weak and not has_probs(reply):
        return {"verdict": "unfinished", "notes": [], "weak": weak}
    same = same_answer(reply["answer"], first_answer)
    value = None if weak else drop(first, reply)
    event = {"without": [], "answer": reply["answer"], "drop": value, "clear": same}
    if send(event) is False:
        return None
    if same:
        return {"verdict": "not_notes", "notes": [], "weak": weak}
    return {"verdict": "unclear", "notes": [], "weak": weak}
