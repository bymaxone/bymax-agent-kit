# Retention — why a viewer stays to the end

A hook earns the first seconds. What keeps the viewer after it is a
question they want answered and have not been given yet. This file is how a
script carries that question from the hook to the call, and where the idea
stops being honest.

Use it when the film has room for it and the subject is true to it. A
ten-second film with one image and one line needs a hook and a call, not a
plot.

## The loop

Four moves, in this order. A short film runs them once; a longer one runs
them again before the first is finished.

| Move | What the script does | Written as |
| --- | --- | --- |
| **stakes** | says what is to be won or lost, for whom, and by when | the hook, or the beat after it |
| **question** | gives just enough context for one question to form in the viewer's head, and does not answer it | `opens` on that beat |
| **turn** | the viewer expects one answer and the film gives another, or gives it another way | the beat that answers: `closes` |
| **next hook** | opens the next question before the answer to the last one has landed | `opens` on the beat that `closes`, or on the one before it |

### Stakes

A viewer who cannot tell what is at risk has no reason to wait. Stakes have
three parts, and a script that lacks one names which:

- **someone to side with:** the viewer themselves in most films of this
  kit ("you train five days a week"), or a person the film follows;
- **something to lose or to gain:** the time already spent, the money, the
  result they came for. It need not be large; it has to matter to this
  viewer;
- **a limit:** a date, a count, a distance, the end of the week.

The limit is real or absent (law 4 of the skill). A deadline invented to
hold attention is the defect that law names.

### Question

One question at a time, in the viewer's words: "which of these runs makes
me faster?", "does she sell the hundred?". The beat that opens it shows
enough to ask it and stops. Three ways a question fails:

- it is answered in the same breath, so nobody waited;
- it needs context the film has not given, so nobody asks it;
- it is the brand's question ("why is our app different?") and not the
  viewer's.

A question can be opened by the picture alone: something on screen that
the voice has not explained yet.

### Turn

The answer the viewer predicted is the weakest one the film can give. The
turn is the true answer when it is not the expected one: the slow run is
the one that makes the viewer faster; the app does in one tap what the
viewer does by hand. A subject with no surprise in it does not get a false
one: the answer is then given early and plainly, and the film is short.

### Next hook

A viewer whose question was answered is free to leave. The script opens
the next question before closing the last: the beat that answers "which
run?" has already asked "and how many of them in a week?". The last
question is answered before the call (`hooks.md`, "Paying it off"), and
the call opens none it does not answer.

## In the script file

A beat names the questions it opens and the ones it answers, in a few
words each, the same words both times:

```json
{"kind": "hook", "spoken": "...", "on_screen": "...", "opens": "which run makes me faster"},
{"kind": "value", "spoken": "...", "on_screen": "...", "opens": "how many a week", "closes": "which run makes me faster"},
{"kind": "demo", "spoken": "...", "on_screen": "...", "closes": "how many a week"}
```

`video-script.py check` reads them:

| It prints | Meaning |
| --- | --- |
| `FAIL  beat N opens "…" and no later beat answers it` | a promise the film never pays |
| `FAIL  beat N answers "…" and no earlier beat opened it` | the two labels differ, or the answer comes in the beat that asks |
| `LOOK  no question is open from beat N to beat M (… s)` | a stretch before the last beat that neither waits on an answer nor opens a question; the thresholds are in the command |

A `LOOK` line is answered in a sentence (law 5 of the skill): the stretch
is shortened, a question is opened across it, or it is kept and the reason
is said. A script that names no question is not checked for any of this.

## By format

| Format | How much of the loop |
| --- | --- |
| reel under 20 s | one question from the hook, answered with the turn, then the call |
| reel of 20 to 45 s | the hook's question and one more, opened before the first is answered |
| UGC-style ad | the problem beat carries the stakes; the question is whether the fix works for someone like the viewer; the proof beat is the answer |
| VSL | a chain: each section answers the question of the one before and opens its own (the mechanism answers "why did what I tried fail?" and opens "does it work?") |

## Where this comes from, and how far it goes

- **Curiosity as a gap.** Loewenstein (1994) describes curiosity as what a
  person feels on noticing a gap between what they know and what they want
  to know; it grows when they expect the gap to be closed. That is the
  ground for opening a question with context and for paying it.
- **The dopamine claim.** The films that teach this loop say dopamine
  rises on expecting a reward and not on getting it. The finding behind it
  (Schultz, reviewed 2016) is narrower: midbrain dopamine neurons signal
  the difference between the reward received and the reward predicted, so
  they respond to a cue that predicts a reward and to an outcome better
  than expected, and not to one fully predicted. It supports the turn. It
  was not measured on people watching short videos, and a script does not
  quote it as a fact about its viewer.
- **What the platforms rank.** Instagram's head named watch time, likes
  per reach and sends per reach as the signals that weigh most for Reels
  (January 2025, as reported by Social Media Today), counting both the
  share of the film watched and the seconds. The weights are not
  published.
- **The four moves themselves** are craft shared by creators and vendors
  (read December 2026); no source read for this file tests them against a
  control. Treat them as a way to write, and read the film's own retention
  graph after it is posted.

## Where it stops

- A question the film does not answer is bait. The check refuses it.
- Stakes, deadlines and surprises are true (laws 1 and 4).
- The mechanics this loop is compared to, a machine that pays at random so
  the player keeps pulling, are not a model for a film: the viewer is paid
  every time, with the answer they stayed for.
