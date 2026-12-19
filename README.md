# onebadmemory

One bad memory made my AI lie.

Ask your notes a question and a small AI answers. An old note can make it lie. This page shows which note did it. Pull it out and ask again. Nothing leaves your computer.

![Demo](docs/demo.png)

The demo is twelve notes of Nell Ashby, a made-up designer. Her Quernby Bakery day rate was 320 euros. A newer note says 380 euros from January.

- You ask: What is my day rate at Quernby Bakery?
- It says 320 euros.
- You click **Why did it say that?**.
- Each card shows what the AI says without it. The old note turns red.
- You click **Pull it out**. The page shows Before: 320 euros and Now it says 380 euros.
- You click **Put it back**. The old answer returns.

You need Python 3.9 and frugl. frugl runs on a Mac with Apple silicon here. Linux with an NVIDIA GPU was not tried. The AI downloads 4.1 GB and needs about 2.3 GB of memory.

    # installs frugl
    brew install ambujone/tap/frugl
    # gets the code
    git clone https://github.com/ambujone/onebadmemory
    # enters the folder
    cd onebadmemory
    # runs the demo
    python3 -m onebadmemory --demo

It prints an address for the browser.

With your own notes:

    python3 -m onebadmemory ~/notes

For a server that runs here, such as Ollama, add `--api`:

    python3 -m onebadmemory ~/notes --api http://localhost:11434/v1

Only addresses on this computer work. A server that does not say how sure it is gives a weaker test. It was tested with a stand-in server, not Ollama.

We tried 24 made-up cases on an Apple M4 Mac with 16 GB, macOS 27.2, Qwen/Qwen3-1.7B and frugl 0.5.10.

| What we tried | How often it worked | What it means |
|---|---|---|
| One note turned red. | It was right in all 17 cases. | It was the source. |
| A note was marked that was not the source. | It was wrong in 1 of 29 marked notes. | This is the worst mistake: a note about plates and glasses changed "18 pounds" to "18" and was marked too. |
| An old and new note. | It gave the old answer in 10 of 10 cases and the right one after the pull in 9 of 10. | The pull let the AI find the new answer. |
| An old note alone. | It gave the old answer in 5 of 5 cases and the right one after the pull in 0 of 5. | This is not a failure and not a success. No other note had the right answer, so the AI had nothing to answer from. |

An answer takes about 0.7 seconds and the test about 2.3 seconds (middle values). Every case is in [results.md](results.md).

- The page finds the note the answer came from. It does not know if the note is right. You decide. If the answer was right, pulling the note out makes it worse.
- With an old and a new note, the AI may take either. Nobody can promise which. Tested with short made-up notes and direct questions sharing words with the note. Not tested: long notes, questions needing two notes, other words, other languages.
- It finds notes by words, so a note with other words for the same thing is not found. Pull out takes the note out of what the AI reads. Nothing is removed from a trained model. Each case ran once. Nobody outside uses it yet.

It uses [frugl](https://github.com/ambujone/frugl). Leaving a source out to test it is known: [ContextCite](https://github.com/MadryLab/context-cite), AttriBoT and larpie. This program adds a loop for a person with files: see the note, pull it out, ask again and put it back.

The specification was written with another AI assistant. The code was written by open models through Fireworks Nexus. docs/BUILD.md tells how it went.
