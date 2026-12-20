# onebadmemory

One bad memory made my AI lie.

**[Try it in your browser](https://ambujone.github.io/onebadmemory/)**. Nothing to install. It plays back real recorded answers.

Ask your notes a question and a small AI answers. An old note can make it lie. This page shows which note did it. Pull it out and ask again. Nothing leaves your computer.

![The answer 320 euros with a red thread to the old note that made it say that](docs/demo.png)

## Start it

You need Python 3.9 or newer and frugl. It runs on a Mac with Apple silicon. Linux with an NVIDIA GPU was not tried. The AI downloads 4.1 GB and needs about 2.3 GB of memory.

    brew install ambujone/tap/frugl
    git clone https://github.com/ambujone/onebadmemory
    cd onebadmemory
    python3 -m onebadmemory --demo

It prints an address. Open it in your browser.

With your own notes:

    python3 -m onebadmemory ~/notes

For a server that runs here, such as Ollama:

    python3 -m onebadmemory ~/notes --api http://localhost:11434/v1 --model NAME

Only addresses on this computer work. Ollama was not tried.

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
| One note turned red. | It was right in all 17 cases. | It was the source. |
| A wrong note was marked. | It was wrong in 1 of 29 marked notes. | Without that note the AI said "18" and not "18 pounds" and the app took that for a new answer. Fixed on December 20: with the same recorded answers only the right note is marked. |
| Old and new note. | The old answer in 10 of 10 and the right one after the pull in 9 of 10. | The pull let the AI find the new answer. |
| An old note only. | The old answer in 5 of 5 and the right one after the pull in 0 of 5. | No other note had the right answer. |

Then came 16 harder cases on the same Mac and model. They were written so that a plain search has trouble: the answer is only yes or no, or the same number is in another note too. Three cases could not be counted because the answer held none of the two answer words or both. Every case is in [results-hard.md](results-hard.md).

| What was tried | How often it worked |
|---|---|
| Harder cases | 16, of which 13 could be counted |
| This app found the source | 11 of 13 |
| A word search found the source | 0 of 13, by design |
| A wrong note was marked | 0 of 13 |

The word search looks for the words of the answer in the notes. No note has the word yes or no and each repeated number or word is in two notes, so it cannot point to one.

In the 24 easier cases above a plain search did better: 19 of 19 against 17 of 19. The harder cases are where this app helps.

In the 24 cases an answer took about 0.7 seconds and a test about 2.3 seconds. The AI read 3 to 5 notes for an answer so you look at one marked note and not at all of them. Every case is in [results.md](results.md).

To run the measurements again:

    python3 -m tests.measure
    python3 -m tests.measure hard
    python3 -m unittest

## What it cannot do

- The page finds the note the answer came from. It does not know if the note is right. You decide. If the answer was right, pulling the note out makes it worse.
- With an old and a new note, the AI may take either. Nobody can promise which. Tested with short notes and direct questions sharing words. Not tested: long notes, questions needing two notes, other words, other languages.
- It finds notes by words, so a note with other words for the same thing is not found. Pull out takes the note out of what the AI reads. Nothing is removed from a trained model. Each case ran once and nobody outside uses it yet.

## Earlier work

It uses [frugl](https://github.com/ambujone/frugl). frugl is by the same author and has been public since December 4, before this event. Leaving a source out to test it is known: [ContextCite](https://github.com/MadryLab/context-cite), AttriBoT and larpie. It adds a loop for a person with files: see the note, pull it out and ask again.

The spec was written with another AI assistant and the code through Fireworks Nexus.
