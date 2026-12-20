# onebadmemory: spec

Written 2026-12-19, before any code. Code is written through Fireworks Nexus.

## In one sentence

One bad memory made my AI lie. Ask your notes a question, see which note made the AI say that, pull that note out and ask again.

## Who it is for

A freelancer who keeps clients, prices and dates in small text files. Some of the notes are old. An AI that answers from them will repeat an old price with full confidence. Other tools show which notes the AI **read**. They do not show which one **made it say that**, so the person has to open all of them.

Demo person: Nell Ashby, a made-up freelance designer. Made-up clients, made-up notes. One note has her old day rate and one has the new one. The notes and the three demo questions are in TASKS.md.

What it changes for her: she finds the note behind a wrong answer with one click and does not send a wrong price. With made-up numbers: a day rate of 320 euros in place of 380 on a job of 10 days is 600 euros lost. That is an example and not a measured saving. What gets measured is in "Test of the method".

## What happens, start to end

1. `python3 -m onebadmemory ~/notes` starts it and prints one address. `python3 -m onebadmemory --demo` makes a fresh copy of the demo notes in a new temporary folder and uses that.
2. The page shows the folder and how many notes it read.
3. You ask. The app picks at most 6 notes that share words with the question, gives them to a small model on this computer and shows the answer.
4. You click **Why did it say that?** The app asks the same question again without each of those notes, one at a time. The page shows each test as it ends.
5. The note that the answer came from turns red: "This note made it say that."
6. You click **Pull it out**. The file moves to `pulled-out`. The app picks notes again, asks again and shows both answers: before and now.
7. **Put it back** stands right next to the new answer. One click moves the file back and asks again.

**The app never says that a note is wrong.** It cannot know that. If the answer was right, the red note is the good one and pulling it out makes the answer worse. So step 7 is as important as step 6.

Nothing is trained. Nothing leaves the computer.

## How the cause is found

For one question, with `notes` = the notes in the prompt:

- `first` = the answer with all notes.
- For each note `n`, **from the last one in the prompt to the first**: ask again with all notes except `n`, in the same order and with no other note in its place. The last one first because the server then keeps most of the prompt and is faster.
- **Drop of `n`:** how much less likely `first` becomes without `n`. The server gives the log probability of each token that it writes and of the 20 most likely ones in its place. Walk over both answers together. For each token that is the same add `first` minus `without`. At the first token that differs add `first` minus the log probability that the second answer gives to the token of `first`, or the lowest of the 20 if it is not among them. Then stop.
- **Clear:** the drop is at least `LIMIT` and the answer changed. All words of both answers count in lower case, filler words too. When the words of one answer are the beginning of the words of the other one the answer did not change and the note is not clear whatever the drop is. The drop is still reported as measured. A next word that starts with a digit ("7" and "7:30") or is one of `and`, `or`, `but`, `no`, `not`, `except`, `until`, `to` is another fact, and an answer with no words counts as changed. It starts at 12 and is checked before the measured run, see "Test of the method".
- **When more than one note is clear:** ask once for each clear note with only that note in the prompt. A note stays when the answer is still the same fact, so `answer_changed` is false. One stays: the verdict is `one` with that note. Two or more stay: `several` with those. None stays: `several` with all clear notes, as before. With a server without probabilities the fact is compared as in `_clear`. With only one clear note this step does not run, so the results in `results.md` stay as measured.
- Each such question sends `{"only": [id], "answer": ..., "same": true or false}`. The card of that note shows "With only this note it says: ...". The final verdict decides which card is red. A server that fails in this step gives `unfinished`.

**Do not use "the answer changed" for this.** In a test before this project 3 of 10 questions with an old and a new note also changed when an unrelated note was taken away. Their drops were small (at most 8). The drop of the real source was 16 or more.

| Verdict | When | The page says |
|---|---|---|
| `one` | Exactly one note is clear | "This note made it say that." It turns red and has **Pull it out** |
| `several` | More than one note is clear | "The answer needs more than one note." They are marked, the largest drop first. Each has **Pull it out** |
| `together` | No note is clear. At least two notes hold the fact of the answer and without all of those the drop is clear | "More than one note says this." They are marked, with one button **Pull them out together** |
| `not_notes` | None of the above and the answer says the same with no notes at all | "It says this even without your notes." Nothing can be pulled |
| `unclear` | Everything else | "I could not find out which note it was." Nothing is marked. The cards stay so that the person can read them |
| `unknown` | `first` was "I do not know" | "It found no answer in these notes." No test is run |

- **The fact of the answer:** its words and numbers without filler words and without the words of the question. A note holds the fact when all of them are in it.
- `together` is also tested: one more request without those notes. It is never only a guess from the words.
- The test with no notes sends `(no notes)` in their place. It runs only when it is needed.
- **Never mark the highest note when no note is clear.** All drops can be near 0 and then the highest one means nothing.
- The cards show what the AI says without each note. If that text changed but the note is not clear, the card stays grey.

**A server that gives no probabilities** (some with `--api`): a note is clear when the fact of the answer changed. This is weaker, as the numbers above show. The page then says: "This AI does not say how sure it is, so this can point to the wrong note."

## The model

`frugl serve` 0.5.10 or newer with **Qwen/Qwen3-1.7B** in q8 weights. The smaller Qwen3-0.6B was tried and is not good enough: it often says "I do not know" although the note is there.

- **The first start downloads 4.1 GB.** The program says so and asks before it starts: "The AI is a download of 4.1 GB. It is kept for the next time. Go on? [y/N]". `--yes` skips the question. It does not ask when the model is in `~/.cache/frugl/hf` or a folder is given. It needs about 2.3 GB of memory.
- The app starts `frugl serve MODEL --weights q8 --context 4096 --port 0 --stop-with-stdin`, on a Mac also with `--backend metal`. It reads the address from the line `serving ... at http://127.0.0.1:PORT/v1`. It keeps stdin open, so frugl stops when the app stops, also after a crash.
- `--model NAME_OR_FOLDER` picks another model. The README says that only the default was tested.
- `--api http://127.0.0.1:11434/v1 --model NAME` uses a server that runs already, such as Ollama. Only addresses on localhost and loopback are allowed. Redirects are not followed and no proxy is used. The default frugl model is never sent to another server. The question about the 4.1 GB download is never asked with `--api`.
- With `--api` the app asks `GET base/models` at the start and reads the names in `data[].id`. A `--model` NAME is taken when the list has NAME or NAME + `:latest`, and the name is sent as the list has it. A 404 on `/models` goes on with the given name.
- With no `--model` and exactly one model, that model is taken. More than one prints "Choose a model with --model. The server has these:" and the names one per line and ends with code 2. A `--model` that the list does not have prints the same and ends with code 2.
- A server that gives no answer prints "Nothing answers at ADDRESS. Start the server and try again." and ends with code 1, with or without `--model`. An empty list prints "The server has no models. Get one first, for example with: ollama pull qwen3:1.7b" and ends with code 1.
- A request through `--api` also sends `model` and `reasoning_effort` `"none"`, so a model that thinks answers at once. If the server answers 400 to a request with `reasoning_effort`, the app asks once again without it and leaves it out of later requests. The first answer waits up to 300 seconds, because a server loads the model at the first question. After that each answer waits up to 60 seconds. Through frugl each answer waits up to 60 seconds.
- A request: `messages`, `temperature` 0, `max_tokens` 60, `logprobs` true, `top_logprobs` 20. Nothing changes through frugl.
- When the server answers with an error text `{"error":{"message":...}}`, the page shows it after "The AI did not answer: " in place of "Ask again.", at most 200 characters, as text and never as HTML. Without a message the sentence stays as it is.
- One question at a time. A second one waits.

The prompt, word for word. It was chosen by a test, so do not improve it:

```
system: You are a careful assistant.
user:   These are my notes:
        - {text of note 1}
        - {text of note 2}

        Answer my question with the fact from my notes and nothing else. If no note has the answer, write "I do not know".

        My question: {question}
```

The lines of the user message start at the left edge, one `- ` before each note, with an empty line before "Answer" and before "My question".

## Reading notes

- All `.txt` and `.md` files in the folder and its folders. Not `pulled-out`, not names that start with a dot, not links.
- A file over 100 KB or that is not UTF-8 is skipped. The page lists skipped files with the reason.
- The folder is read again for each question and after each pull, so a changed note counts at once. During the test of one answer the texts stay as they were.
- Pick with BM25 (word match) in plain Python, at most 6 notes and only notes that share a word with the question.
- A note over 1,200 characters is split at paragraphs (an empty line), and a paragraph that is too long at sentences or lines. The parts are scored with the same words as `pick()`. The best part goes into the prompt with its neighbours (following ones first) while it stays within 1,200 characters, and a heading line directly above it comes along if it fits. When no part shares a word with the question, the first 1,200 characters go in. A note of 1,200 characters or less goes in whole, byte for byte as before. The card shows the part with "..." where something is left out and says "The AI read only this part of the note."
- The unit is one file, because a file is what you pull out.

## Files are safe

- Pulling out **moves** a file to `pulled-out/` in the notes folder, with the same folders inside. It never deletes and never writes into a note.
- It never writes over a file. If the name is taken it adds `-2`, `-3` and so on before the ending.
- Putting back moves it to where it was. If there is a file with that name now, nothing moves and the page says so.
- If the note changed after the question was asked, nothing moves and the page says "This note changed. Ask again."
- Pulling several notes together moves all of them or none.
- The server takes only notes that it listed itself. It never takes a path from the page.

## Server

Python 3.9 standard library, `http.server`. It listens on 127.0.0.1, port 8500, or the next free one.

| Request | Body | Reply |
|---|---|---|
| `GET /`, `/page.js`, `/look.css` | | the page |
| `GET /api/state` | | `{folder, notes: [{id, name, size}], pulled: [{id, name}], skipped: [{name, why}], model: {name, state, line}}` with `state` one of `starting`, `ready`, `broken` |
| `POST /api/ask` | `{question}` | `{ask, answer, notes: [{id, name, text, cut, before, after}], seconds}` |
| `POST /api/why` | `{ask}` | one JSON per line as it happens: `{without: [id], answer, drop, clear}` for each test, `{only: [id], answer, same}` when more than one note is clear, last `{verdict, notes: [id], weak, seconds}`. `weak` is true when there were no probabilities |
| `POST /api/pull` | `{ask, notes: [id]}` | `{pulled: [{id, name}]}` |
| `POST /api/back` | `{notes: [id]}` | `{notes: [{id, name}]}` |

`ask` is a number that the server gives. It keeps the last 20 questions with the exact text of their notes in memory, so the test uses the same text as the answer. It writes nothing about questions to disk.

**Refuse** with 403 every request whose `Host` is not `127.0.0.1:PORT` or `localhost:PORT`. Refuse every POST whose `Content-Type` is not `application/json` or that has an `Origin` other than its own address. Without this any web page could move files. Bodies over 64 KB get 413.

The page gets `Content-Security-Policy: default-src 'self'` and `X-Content-Type-Options: nosniff`. Notes and answers go into the page with `textContent` and never as HTML. No inline script.

## The page

One page, no framework, works at 400 px width and with the keyboard. Words that a person understands who has never used AI. A note that the AI read may be called a "memory" on the page where that is clear. Files are always "notes". No "context", "token", "retrieval" or "attribution".

1. Top: "Ask your notes" and "15 notes in ~/notes". A box and a button **Ask**. In the demo three questions to click.
2. The answer in large type. Under it **Why did it say that?** and "It read 4 notes."
3. The notes that it read as cards. During the test each card shows "Asking without this note..." and then what the AI says without it. The note that the answer came from turns red.
4. On the red card: "This note made it say that. Is it out of date?" and **Pull it out**.
5. After it, in large type: "Before: 320 euros. Now: 380 euros." Right under it, as large as the pull button was: **Put it back** with "Was the first answer right? Put the note back."
6. At the bottom the pulled out notes, each with **Put it back**, as long as there are any.

The page never says "wrong note", "fixed" or "corrected". It says "Now it says".

## Errors

| What | What the person sees |
|---|---|
| frugl is missing | "Install frugl: brew install ambujone/tap/frugl" or use `--api`. The app ends before it opens a port |
| the folder does not exist or has no notes | one sentence with the path. The app ends |
| the model is still loading | "The AI is starting" and the last line of frugl. **Ask** waits |
| the model stopped or takes over 60 seconds (300 seconds for the first answer with `--api`) | "The AI did not answer. Ask again." frugl is started again once |
| no note shares a word with the question | "No note is about this." The model is not asked |
| a test fails in the middle | the tests that ended stay, the verdict is "The test did not finish" |
| the page is closed during a test | the test stops at the next note |
| moving a file fails | the reason from the system, nothing else changes |

## Limits that judges must see (README and video)

- It finds the note that the answer came from. It does not know if the note is **right**. You decide. If the answer was right and you pull that note out, the next answer gets worse. Put it back.
- If two notes say the same thing no single one is the source. The page says so and can pull them out together.
- With an old and a new note the AI sometimes takes the old one and sometimes the new one. Nobody can promise which.
- Tested only with short made-up notes and direct questions that share words with the note. **Not tested:** long notes, questions that need two notes, questions in other words than the note and other languages.
- It finds notes by words. A note that uses other words for the same thing is not found.
- The first start downloads 4.1 GB and it needs about 2.3 GB of memory.
- "Pull out" takes the note out of what the AI reads. Nothing is removed from inside a trained model.
- Tested on one Mac with an Apple M4 and 16 GB of memory and only with the default model. It should run on Linux with an NVIDIA GPU but nobody tried. Each case ran once. Nobody outside uses it yet.

## Test of the method

All cases are made up, in the repo and committed **before** the first run of any of them. No names, notes or questions from the earlier probe.

1. **Tuning, 12 cases** in `tests/tuning.json`: 6 with an old and a new note, 3 with only an old note and 3 where two notes say the same. `python3 -m tests.measure tuning` prints every drop. This only checks `LIMIT`:
   - if every single source is at 12 or more and every other note is under 12, it stays 12
   - if not, and there is a gap, `LIMIT` becomes the middle of the gap
   - if there is no gap it stays 12 and `results.md` says so
   `LIMIT` is then committed. After that it does not change.
2. **The 24 cases** in `tests/cases.json` run once: `python3 -m tests.measure` writes `results.md`. 10 with an old and a new note, 5 with only an old note, 5 where two notes say the same and 4 with nothing out of date. Other made-up clients than in the tuning cases. With `--api URL --model NAME` the cases run through a server on this computer and the results go to `results-api.md`, `results-hard-api.md` or `results-long-api.md` in place of `results.md`, `results-hard.md` or `results-long.md`. The first lines name the model as given and say "through a server on this computer" with the address path left out.

Each case names the notes that hold each fact and the right answer. Counted over the 24:

- how often the red note is the one that holds the fact of the answer, right or wrong
- how often a note was marked that does not hold it. This is the worst mistake
- how often two notes that agree give `together`
- how often the AI repeated the old note and how often the answer was right after that note was pulled out
- the seconds for an answer and for a test
- how many notes were read in each case, because without the test a person has to open them

All cases go into the result, also the ones that fail. Nothing is run a second time to get a better number.

## Not in it

No training, no accounts, no cloud, no PDF or Word files, no editing of notes, no chat history, no search by meaning, no installer.

## Earlier work and others

- [frugl](https://github.com/ambujone/frugl) runs the model. It is by the same author and from before this project.
- The page draws its threads of light in one canvas with plain HTML, CSS and JavaScript. No library and nothing from the network.
- Testing a source by leaving it out is known: [ContextCite](https://github.com/MadryLab/context-cite), [AttriBoT](https://github.com/r-three/AttriBoT) and [larpie](https://pypi.org/project/larpie/). New here is the loop for a person with files: see the note, pull it out, ask again and put it back.
- The README says in one sentence that this spec was written with another AI assistant and that the code was written through Fireworks Nexus.

MIT license, author "Ambuj A.".

## Why we think it works

Before the build the method was tested on 2026-12-19 with throwaway code and two sets of made-up notes, 40 questions and 6 extra ones. None of that code and none of those notes are in this project. The README says that this test took place.

- Qwen3-1.7B gave the right answer to all 20 plain questions.
- 17 of 20 questions with an out of date note got the out of date answer. In all 17 the note with the largest drop was the one that it came from.
- After that note was taken out the old answer was gone each time. If a newer note was there the new answer was right, 10 of 10.
- An answer took at most 1.1 seconds and a test at most 2.1 seconds on a MacBook Air M4.

Those numbers are not the numbers of this project. `results.md` has those.
