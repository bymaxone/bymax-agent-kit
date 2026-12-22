---
name: clips
description: 'Turns one long recording (a podcast, a live, an interview, a lesson, a talk) into several short clips: it times every word locally, measures every run of whole sentences that fits the length asked for (opens on a question or a number, does not lean on what came before, spoken at a watchable pace, no dead pause), reads the best runs for meaning, shows a shortlist with the reason for each in numbers and in words, and cuts only the clips the user approved, one file each. Each clip then goes through /bymax-video:edit for the tight cut and the 9:16 reframe and through /bymax-video:compose for captions and the end card. The source is never modified, and a clip never joins two moments into a statement the speaker did not make. Usually invoked by /bymax-video:video; on its own it asks what it needs. Triggers: "cut this podcast into clips", "make shorts from this video", "find the best moments", "repurpose this live", "cortes do podcast", "fazer cortes", "transformar a live em reels", "melhores momentos", "/bymax-video:clips".'
user-invocable: true
argument-hint: "[find | cut] [the long recording] [how many clips, their length, the platform]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Clips — the short films a long recording already holds

A long recording often holds a dozen short films that nobody has the hour to
find. This skill finds them by measuring the words, reads the best ones for
meaning, and cuts only what the user picked. It decides nothing about a
person's words that the user did not see first.

A request to make the whole recording shorter while keeping what it teaches
is not this skill: that is `/bymax-video:condense`.

## Laws

1. **The source is never touched.** Every clip is a new file in the film's
   folder.
2. **A clip is a run of whole sentences.** It starts on the first word of a
   sentence and ends on the last word of one. A clip that starts mid-thought
   or stops before the point lands is not offered.
3. **Meaning is kept.** A clip says what the speaker said in that order. Two
   moments joined into one clip, or a sentence trimmed so it says something
   else, needs the user's explicit yes for that clip, and is shown as joined.
4. **Measured, then read, then shown.** The script ranks by numbers it can
   measure; you read every candidate's text for what a number cannot see
   (does it stand alone, does it pay off, does it name something the viewer
   never met); the user picks. Nothing is cut before the pick.
5. **The speaker owns their words.** A clip of someone other than the user is
   made only when the user says they may publish that person's words (a
   guest who agreed, a talk under a licence that allows it). Ask when unsure.

## Find

1. Probe the recording and make a frame sheet (`/bymax-video:video`,
   `references/intake.md`). Note the length, the frame size and rate, how
   many people speak and where each sits in the frame.
2. Time the words (`/bymax-video:voice`, `words`). A recording longer than
   about twenty minutes is timed in parts with `--offset`, joined in order.
   Read the transcript whole before choosing anything.
3. Ask what the request left open, each with suggestions written for this
   recording and a recommended one (`/bymax-video:video`,
   `references/interview.md`): how many clips, how long each (the platform
   decides: about 20 to 45 s for Reels, TikTok and Shorts, up to 90 s when a
   point needs it), the platform, whether one speaker or all of them.
4. Measure the candidates:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-clips.py" candidates <film>/material/words.json --out <film>/clips/candidates.json --min 20 --max 45 --top 12
   ```

   Each candidate carries its start, end, length, a score and the parts of
   the score:

   | Part | What it measures | Why it matters |
   | --- | --- | --- |
   | `hook` | the first sentence is a question or carries a number | the first second decides whether the viewer stays |
   | `open` | the first word is not a connective ("e", "então", "mas", "and", "so") | a clip that opens on "and" refers to something the viewer never heard |
   | `pace` | words per second between 2.2 and 3.6 | slower drags, faster is hard to follow with captions |
   | `pauses` | the longest silence inside the run | a long pause inside a short clip reads as a stall |

5. Read every candidate's `text`, and drop or fix what the numbers missed:
   a clip that names "this", "he" or "that tool" without saying what it is;
   a clip whose point lands after its end (extend it by a sentence when the
   length allows); a clip that only sets up a later one; a clip that says
   something the speaker corrected later in the recording. A run the script
   did not rank that reads better is added, with why. For each selection
   use `/bymax-video:script`, `references/retention.md` to identify the
   viewer benefit, first change and complete answer inside the cut.
6. Write `<film>/clips/shortlist.md`: one row per clip with its number, the
   times, the length, the first sentence as said, a title of a few words,
   the hook kind, the measured reasons, and your reason in a sentence. Order
   by what you recommend. Ask: which clips, and any change by number.
   **Stop.**

## Cut

1. Write the approved list to `<film>/clips/clips.json`:
   `[{"id": "1", "start": 812.4, "end": 851.9}]`, times from the shortlist.
2. Normalise first when the recording has a variable frame rate (phone and
   screen recordings often do): re-encode once to a constant rate. A cut of
   a variable-rate file drifts the sound.
3. Cut:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-clips.py" cut <source> <film>/clips/clips.json --outdir <film>/clips --fps 30
   ```

   Each clip is re-encoded so the cut lands on its time, padded by 0.04 s so
   no consonant is clipped, with a 30 ms fade at both ends of its sound.
   `--dry-run` prints the commands without running them.
4. Hand each clip on, as its own film under `<film>/clips/<id>/`:
   - `/bymax-video:edit`, `plan` then `cut`: the pauses and false starts
     inside the clip, punch-ins, and the 9:16 reframe on the person who
     speaks. With two people in frame, the reframe follows the one speaking
     and is asked for as an effect.
   - `/bymax-video:compose`: the captions, the brand's standing marks and
     the end card, then the delivery check.
5. Report per clip: the file, its measured numbers, its title, and what was
   removed inside it. Say that you did not listen to them.

## Taste

- The best clip makes one point and lands it. A clip that needs the rest of
  the recording to make sense is a trailer, not a clip.
- Prefer a clip that opens on the speaker's strongest sentence over one that
  builds up to it; when the strong sentence sits in the middle, offer the
  clip with the sentences before it cut, as a shown edit (law 3).
- Spread the shortlist over the recording: five clips from the first ten
  minutes usually means the rest was not read.
- A clip's title is a claim the clip makes good on, never a promise it does
  not keep.
