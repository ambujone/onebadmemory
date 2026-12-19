# onebadmemory

One bad memory made my AI lie.

Ask your notes a question and a small AI answers. An old note can make it lie. This page shows which note did it. Pull it out and ask again. Nothing leaves your computer.

![Demo](docs/demo.png)

The picture shows the answer 320 euros, the notes it came from and the old note in red.

## Start it

You need Python 3.9 and frugl. It runs on a Mac with Apple silicon. Linux with an NVIDIA GPU was not tried. The AI downloads 4.1 GB and needs about 2.3 GB of memory.

    brew install ambujone/tap/frugl
    git clone https://github.com/ambujone/onebadmemory
    cd onebadmemory
    python3 -m onebadmemory --demo

It prints the address.

With your own notes:

    python3 -m onebadmemory ~/notes

For a server that runs here, such as Ollama:

    python3 -m onebadmemory ~/notes --api http://localhost:11434/v1

Only addresses on this computer work. A server that does not say how sure it is gives a weaker test. Ollama was not tried.

## Try the demo

The demo is fifteen notes of Nell Ashby, a made-up designer. Her Quernby Bakery day rate was 320 euros. A newer note says 380 euros from January. The demo notes were chosen so that the AI makes this mistake.

- You ask: What is my day rate at Quernby Bakery?
- It says 320 euros.
- You click **Why did it say that?**.
- Each card shows what the AI says without it. The old note turns red.
- You click **Pull it out**. The page shows Before: 320 euros and Now it says 380 euros.
- You click **Put it back**. The old answer returns.

## How well it works

It finds the note by asking the question again without each note and measuring how much less sure the AI is about its answer. The note where it gets much less sure is the one the answer hangs on.

I tried 24 made-up cases on an Apple M4 Mac with 16 GB, Qwen/Qwen3-1.7B and frugl 0.5.10.

| What I tried | How often it worked | What it means |
|---|---|---|
| One note turned red. | It was right in all 17 cases. | It was the source. |
| A wrong note was marked. | It was wrong in 1 of 29 marked notes. | The fact matched by accident. |
| Old and new note. | The old answer in 10 of 10 and the right one after the pull in 9 of 10. | The pull let the AI find the new answer. |
| An old note only. | The old answer in 5 of 5 and the right one after the pull in 0 of 5. | No other note had the right answer. |

An answer takes about 0.7 seconds and a test about 2.3 seconds. Every case is in [results.md](results.md).

## What it cannot do

- The page finds the note the answer came from. It does not know if the note is right. You decide. If the answer was right, pulling the note out makes it worse.
- With an old and a new note, the AI may take either. Nobody can promise which. Tested with short notes and direct questions sharing words. Not tested: long notes, questions needing two notes, other words, other languages.
- It finds notes by words, so a note with other words for the same thing is not found. Pull out takes the note out of what the AI reads. Nothing is removed from a trained model. Each case ran once and nobody outside uses it yet.

## Earlier work

It uses [frugl](https://github.com/ambujone/frugl). Leaving a source out to test it is known: [ContextCite](https://github.com/MadryLab/context-cite), AttriBoT and larpie. It adds a loop for a person with files: see the note, pull it out and ask again.

The spec was written with another AI assistant and the code through Fireworks Nexus.
