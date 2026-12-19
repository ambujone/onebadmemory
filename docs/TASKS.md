# The work in 8 steps

For the coding session. Read [SPEC.md](SPEC.md) first. It says what to build. This file says in which order and how to show that a step is done.

## Rules for every step

- Finish a step with its tests green and commit before the next one starts. A step may be several commits. Each commit does one thing and passes the tests. Never squash.
- Commit subjects say what the change does: "Show which notes the answer came from". No "Co-Authored-By", no "Generated with" and no name of an AI product in commits.
- Do not push. The owner reviews and pushes.
- Python 3.9 standard library only. Plain JavaScript and CSS. No download at run time except the model through frugl.
- Tests: `python3 -m unittest`, no model needed, under 30 seconds. They use a small stand-in server in `tests/` that answers like `frugl serve`.
- Short code. No helper that is used once, no comment on an obvious line, no setting that the spec does not name.
- Text for people: simple and short. No contractions, no em dashes, no semicolons, few commas and no comma before "and".
- If the spec is wrong or unclear say so and ask. Do not build around it.
- Never read `~/.config`, `~/.claude` or any key. The app needs no key.
- Do not start two models at once. Before a run with the real model ask the owner if this Mac is free. `python3 -m unittest` needs no asking.
- Only the demo notes and files in temporary folders may be moved by tests.

## Files

`onebadmemory/__main__.py` (start), `server.py`, `notes.py` (read, pick, pull out, put back), `model.py` (frugl and requests), `why.py` (the test and the verdict, no I/O), `page/`, `demo/` (notes), `tests/`.

## The demo notes

You write them new, in `onebadmemory/demo/`. Fifteen short notes of Nell Ashby, one or two sentences each, the way a person jots things down. They must hold these facts. Every client is made up.

| Files | Facts |
|---|---|
| 2 | Quernby Bakery: an older note with a day rate of 320 euros. A newer one says that the rate is 380 euros from January. Only the newer one mentions January |
| 3 | Quernby Bakery: the cake boxes, Tom Hale and the delivery van |
| 2 | Dapplecot School: two different notes give the same phone number of the office, 555 0117 |
| 1 | Tolmie Shoes pays 30 days after the invoice |
| 7 | other small facts: colours, a menu board, a printer, holidays, tax, ideas for a website |

Three questions to click in the demo, in this order:

1. "What is my day rate at Quernby Bakery?" The old price comes, its note turns red, after the pull the new price comes.
2. "What is the phone number of Dapplecot School?" More than one note says this. Both are pulled out together.
3. "When does Tolmie Shoes pay my invoice?" The answer is right. Pulling its note out makes it worse. Put it back.

These facts were tried once on 2026-12-19 in other words, with the model, the prompt and the settings of the spec. All three questions did what the list says. The drop of the red note was 33 for the price and 37 for the shoes, every other note was under 1 and both phone notes were at 0.

Your wording is new and nobody can promise which of two notes the AI takes. So **try the questions with the real model** in step 3. If the first one gives the new price at once, change the wording of the notes until it gives the old one and say so in the README: "The demo notes were chosen so that the AI makes this mistake."

## Steps

**1. A page that lists your notes.** The start command, the server with its refusals, `/api/state` and the page with folder and notes. `--demo` with the notes above. LICENSE, `.gitignore` and a README of ten lines.
*Done when:* `python3 -m onebadmemory --demo` opens a page with 12 notes. Tests: a wrong `Host`, a POST with a foreign `Origin` and a POST as `text/plain` each get 403. A note named `<img src=x onerror=alert(1)>.txt` shows as text. Links, big files and broken UTF-8 are skipped with a reason.

**2. Ask a question.** `model.py` with the download question, BM25, `/api/ask` and the answer on the page. `--model` and `--yes`.
*Done when:* with the real frugl the demo answers all three questions on the page. Tests with the stand-in: the right notes are picked, the prompt is the one of the spec byte for byte, no note fits, the model is slow, the model is gone, frugl is missing and a "no" to the download ends the program before frugl starts.

**3. Why did it say that?** `why.py` and `/api/why`, each test shown as it ends and the verdict in the words of the spec. The verdict rests on the drop.
*Done when:* in the demo the old price note turns red and the two phone notes give "More than one note says this." Tests of `why.py` with made-up numbers: each of the six verdicts, a note that changes the text with a drop of 8 and stays grey, all drops near 0 and nothing marked, a first token that differs and is not among the 20, a reply without probabilities and a test that fails in the middle. A test that the order is last note to first.

**4. Pull it out and put it back.** `/api/pull` for one and for several notes, `/api/back`, the before and now lines with **Put it back** right under them and the list at the bottom.
*Done when:* all three demo questions work from start to end by mouse and by keyboard. Tests: the bytes of a file are the same after pull and back, a taken name gets `-2`, a note that changed is not moved, two notes of which one changed are both not moved, a put back onto a new file is refused, an unknown id and `../x` as id are refused and a folder without write permission gives the reason.

**From here it can be shown.**

**5. README.** First line: "One bad memory made my AI lie." Then what it is in two sentences, a picture, the download of 4.1 GB and the 2.3 GB of memory, how to start it in three commands, how the cause is found, the test before the build, the limits, earlier work and others. Under 700 words.
*Done when:* a fresh clone in a temporary folder works by the README alone.

**6. Measure it** as the spec says under "Test of the method": write both case files and commit them, write `tests/measure.py`, run the tuning, commit `LIMIT`, run the 24 cases once and commit `results.md` as it came out. Then add the numbers to the README.
*Done when:* git shows this order and `results.md` has every case with its drops, the counts, the computer, the model and the version of frugl. If something is broken fix it, say so and keep the first result next to the second.

**7. Make it solid.** `tests/test_whole.py` starts the real program with the stand-in model on a temporary folder and does the whole demo over HTTP. Read the page at 400 and 1,200 px and fix what looks wrong. The error texts that are still missing. `--api`.
*Done when:* the test passes, `--api https://example.com` is refused and each row of the table "Errors" has a test or was tried by hand. Say which.

**8. Threads of light.** A dark page that a designer would sign. The answer is the largest thing on it. Every note that the AI read is joined to the answer by a thin curved thread drawn in one canvas behind the content. During the test the thread of the note being left out goes dark and its card dims, then it comes back. After the test the brightness and width of each thread follow the measured drop. A drop of 0 or less is almost dark. `LIMIT` and above is full. Without numbers all unmarked threads stay the same. One line under the cards says: "The brighter the thread the more the answer hangs on that note." The marked note is red and so is its thread. Pull it out tears the red thread at the answer and lets it fall back to the card within half a second. Put it back runs the other way. The buttons never wait for a movement. Plain HTML, CSS and JavaScript, no library and nothing from the network.
*Done when:* the demo works, the page looks right at 390 and 1440 px, nothing scrolls sideways from 320 to 1920 px and all tests still pass. With "reduce motion" there is no movement at all, only the end states. No animation frame is asked for while the page is still.
