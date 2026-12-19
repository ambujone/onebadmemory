# onebadmemory

One bad memory made my AI lie.

Ask your notes a question and a small AI answers from them. A bad note can make it lie. This page shows which note did it. Pull it out and ask again. Nothing leaves your computer.

![Demo page](docs/demo.png)

Nell Ashby is a made-up designer. One note says her day rate at Quernby Bakery is 320 euros, a newer one 380 euros from January. Asked her day rate, the AI answers 320 euros. Click **Why did it say that?** and the old note turns red: without it the AI says 380 euros. Click **Pull it out**: "Before: 320 euros", "Now it says 380 euros.". **Put it back** brings the note back.

## Start it

The AI is a 4.1 GB download (kept for next time) and needs about 2.3 GB of memory. You need Python 3.9 and frugl.

    brew install ambujone/tap/frugl
    python3 -m onebadmemory --demo
    python3 -m onebadmemory ~/notes

The second uses twelve made-up demo notes, the third your .txt and .md files. It prints the address.

## How it finds the cause

It asks the question again once per note it read, without that note. For each note it measures how much less likely the answer became without it, from the probabilities the model gives each word. A note is clear when the drop is 12 or more: that note made the AI say it. If no note is clear, it checks whether two notes holding the fact are needed together, or the same answer comes with no notes.

## Measured

Twenty-four made-up cases of 3 to 6 notes ran once on a Mac with an Apple M4 and 16 GB, macOS 27.2, Qwen/Qwen3-1.7B, frugl 0.5.10. Full results: results.md.

- A red note held the fact of the answer: 17 of 17.
- The worst mistake, a marked note not holding the fact: 1 of 29 (plates and glasses turned "18 pounds" into "18").
- Two notes saying the same gave "More than one note says this.": 5 of 5.
- Old and new note (10 cases): old answer 10 of 10, right answer after the pull 9 of 10. Old note alone (5 cases): old answer 5 of 5, right answer after the pull 0 of 5.
- Nothing out of date (4 cases): right 4 of 4.
- Notes read: 3 to 5, 4 middle. Seconds: answer 0.48 to 2.54 (0.71), test 1.52 to 6.65 (2.29).

Before this code, a throwaway test tried 40 made-up questions: 20 of 20 plain ones were right, 17 of 20 with an out of date note gave the out of date answer, the largest drop on the source note. Not this build's numbers.

## Limits

- It finds the note the answer came from. It does not know if the note is right. You decide. If the answer was right and you pull that note out, the next answer gets worse. Put it back.
- If two notes say the same thing, no single one is the source. The page says so and can pull them out together.
- With an old and a new note the AI sometimes takes the old one and sometimes the new one. Nobody can promise which.
- Tested with short made-up notes and direct questions sharing words with the note. Not tested: long notes, questions needing two notes, other words, other languages.
- It finds notes by words. A note using other words for the same thing is not found.
- Pull out takes the note out of what the AI reads. Nothing is removed from inside a trained model.
- Tested on one Mac (Apple M4, 16 GB) with the default model. Linux with an NVIDIA GPU is untried. Each case ran once. Nobody outside uses it yet.

## Earlier work and others

frugl runs the model, by the same author. Testing a source by leaving it out is known: ContextCite, AttriBoT and larpie. New here is the loop for a person with files: see the note, pull it out, ask again and put it back. The spec was written with another AI assistant, the code through Fireworks Nexus. MIT license, author Ambuj A.
