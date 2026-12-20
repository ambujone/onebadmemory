# onebadmemory

[![tests](https://github.com/ambujone/onebadmemory/actions/workflows/test.yml/badge.svg)](https://github.com/ambujone/onebadmemory/actions/workflows/test.yml)

One bad memory made my AI lie.

**[Try it in your browser](https://ambujone.github.io/onebadmemory/)**. Nothing to install. It plays back real recorded answers.

Ask your notes a question and a small AI answers. An old note can make it lie. This page shows which note did it. Pull it out and ask again. Nothing leaves your computer.

![The answer 320 euros with a red thread to the old note that made it say that](docs/demo.png)

## Start it

You need Python 3.9 or newer and frugl. The app runs on a Mac with Apple silicon through frugl. On December 20 the commands below were tried on a clean Mac at GitHub and took about two minutes with the download on a fast line. With Ollama it runs on Linux too. The AI downloads 4.1 GB and needs about 2.3 GB of memory.

    brew install ambujone/tap/frugl
    git clone https://github.com/ambujone/onebadmemory
    cd onebadmemory
    python3 -m onebadmemory --demo

It prints an address. Open it in your browser.

With your own notes:

    python3 -m onebadmemory ~/notes

For a server that runs here, such as Ollama:

    ollama pull llama3.2
    python3 -m onebadmemory ~/notes --api http://localhost:11434/v1 --model llama3.2

Only addresses on this computer work. Ollama was tried on December 20 with Llama 3.2 on a Linux computer at GitHub. In the 24 cases one note turned red in 11 cases and it was right in all 11. No wrong note was marked. It found the source in 0 of 6 harder cases that could be counted and in 1 of 12 long ones. For the rest it says that it could not find out. So the default model Qwen3-1.7B is the better choice.

## Try the demo

The demo is fifteen notes of Nell Ashby, a made-up designer. It is March in this story, so 380 euros is right. Her Quernby Bakery day rate was 320 euros. A newer note says 380 euros from January. Another note says the bakery wants 320 cake boxes. So a search for 320 finds two notes and only one of them made the AI say 320 euros. The demo notes were chosen so that the AI makes this mistake.

- You ask: What is my day rate at Quernby Bakery?
- It says 320 euros.
- You click **Why did it say that?**.
- Each card shows what the AI says without it. The old note turns red.
- You click **Pull it out**. The page shows Before: 320 euros and Now it says 380 euros.
- You click **Put it back**. The old answer returns.

## How well it works

It finds the note by asking the question again without each note and measuring how much less sure the AI is about its answer. The note where it gets much less sure is the one the answer hangs on.

This was measured with 24 made-up cases on an Apple M4 Mac with 16 GB, Qwen/Qwen3-1.7B and frugl 0.5.10.

| What was tried | How often it worked | What it means |
|---|---|---|
| One note turned red. | It was right in all 18 cases. | It was the source. |
| A wrong note was marked. | It was wrong in 0 of 24 cases. | No wrong note was marked. |
| Old and new note. | The old answer in 10 of 10 and the right one after the pull in 9 of 10. | The pull let the AI find the new answer. |
| An old note only. | The old answer in 5 of 5 and the right one after the pull in 0 of 5. | No other note had the right answer. |

A first run on December 19 marked one wrong note. That fault was fixed and the same cases were run again on December 20.

Then came 16 harder cases on the same Mac and model. They were written so that a plain search has trouble: the answer is only yes or no, or the same number is in another note too. Three cases could not be counted because the answer held none of the two answer words or both. Every case is in [results-hard.md](results-hard.md).

| What was tried | How often it worked |
|---|---|
| Harder cases | 16, of which 13 could be counted |
| This app found the source | 11 of 13 |
| A word search found the source | 0 of 13, by design |
| A wrong note was marked | 0 of 13 |

The word search looks for the words of the answer in the notes. No note has the word yes or no and each repeated number or word is in two notes, so it cannot point to one.

In the 24 easier cases above a plain search did better: 19 of 19 against 18 of 19. The harder cases are where this app helps.

Then came 12 cases with long notes where the fact stands late in the note. The cases were written before the code for long notes. It found the source in 9 of 12 and could not find out in 3. No wrong note was marked. Every case is in [results-long.md](results-long.md).

In the 24 cases an answer took about 0.3 seconds and a test about 1.1 seconds. Long notes took about 2.6 seconds for an answer and 5.2 seconds for a test. The AI read 3 to 5 notes for an answer so you look at one marked note and not at all of them. Every case is in [results.md](results.md).

To run the measurements again:

    python3 -m tests.measure
    python3 -m tests.measure hard
    python3 -m tests.measure long
    python3 -m unittest

## What it cannot do

- The page finds the note the answer came from. It does not know if the note is right. You decide. If the answer was right, pulling the note out makes it worse.
- With an old and a new note, the AI may take either. Nobody can promise which. Tested with notes and direct questions sharing words. Not tested: questions needing two notes, other words, other languages.
- It finds notes by words, so a note with other words for the same thing is not found. Pull out takes the note out of what the AI reads. Nothing is removed from a trained model. Each case ran once and nobody outside uses it yet.

## Earlier work

It uses [frugl](https://github.com/ambujone/frugl). frugl is by the same author and has been public since December 4, before this event. Leaving a source out to test it is known: [ContextCite](https://github.com/MadryLab/context-cite), AttriBoT and larpie. It adds a loop for a person with files: see the note, pull it out and ask again.

The spec was written with another AI assistant and the code through Fireworks Nexus.
