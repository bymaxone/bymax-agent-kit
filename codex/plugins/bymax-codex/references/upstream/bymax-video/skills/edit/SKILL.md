---
name: edit
description: 'Edits recorded footage of a person talking into a tight cut: it times every word with a local speech model, proposes a cut list (false starts, repeated takes, long pauses, filler) for approval, cuts on word boundaries with short audio fades, adds punch-in zooms on emphasis, reframes to 9:16 on the face, and hands the result to /bymax-video:compose for captions, cards and the end card. The source file is never modified, and nothing is cut that the user did not see in the cut list. Usually invoked by /bymax-video:video; on its own it asks what it needs. Triggers: "edit this recording", "cut the pauses", "cut my mistakes", "jump cuts", "editar essa gravação", "cortar os erros", "cortar as pausas", "tirar os silêncios", "/bymax-video:edit".'
user-invocable: true
argument-hint: "[plan | cut] [the recording, and the film folder]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Edit — a recording of someone talking, cut tight

The material is a person's own words. Cutting changes what they appear to
have said, so the cut list is shown and approved before a frame is removed,
and a cut never joins two halves of different sentences into a statement the
person did not make.

## Laws

1. **The source is never touched.** Every output is a new file in the film's
   folder.
2. **Cuts follow words.** Every cut point comes from the word timings, placed
   in the silence between two words, never inside one.
3. **The cut list is approved.** `plan` writes it and stops. `cut` runs only
   on an approved list.
4. **Meaning is kept.** Removing a false start, a repeated take, a pause or a
   filler word is editing. Reordering sentences, or removing the middle of a
   sentence so it says something else, needs the user's explicit yes for that
   cut.

## Plan

1. Probe the recording and make a frame sheet (`/bymax-video:video`,
   `references/intake.md`). Note the frame size, the frame rate, whether it
   is variable (phone recordings often are) and where the face sits.
2. Time the words (`/bymax-video:voice`, `words`). Read the transcript whole
   before proposing anything.
3. Write `<film>/edit/cuts.md`: the transcript with times, and a table of
   proposed removals.

   | # | From | To | What | Why |
   | --- | --- | --- | --- | --- |
   | 1 | 3.42 | 5.10 | "então, é... então" | false start, the sentence restarts at 5.10 |

   Kinds of removal, in the order of how safe they are:

   | Kind | Rule |
   | --- | --- |
   | silence before the first word and after the last | always proposed |
   | a pause between sentences | shortened to about 0.25 s, never to zero: speech with no breath sounds wrong |
   | a pause inside a sentence longer than about 0.6 s | shortened to about 0.15 s |
   | a false start or a repeated take | the later, complete take is kept unless the user picks the earlier |
   | a filler word | proposed only when a silence on both sides makes a clean cut possible |

4. Also propose, on named lines of the script: punch-ins (law of taste
   below), and where the layout changes when the film has other scenes.
5. Show the list with the resulting length, and ask: approve, or change
   lines by number. **Stop.**

## Cut

1. Convert the approved list to the kept segments. Pad each kept segment
   by about 0.04 s on both sides so no consonant is clipped.
2. Normalise first when the recording has a variable frame rate: re-encode
   once to a constant 30 fps. Cutting a variable-rate file drifts the audio.
3. Cut and join with ffmpeg in one pass, re-encoding, with a 30 ms audio
   fade at each side of every join so no cut clicks: for each kept segment a
   `trim`/`setpts` pair for the picture and an `atrim`/`asetpts`/`afade`
   chain for the sound, then one `concat`. Stream-copy cutting is not used:
   it can only cut on keyframes and leaves frozen or missing frames.
4. Reframe to 9:16 when the source is not: crop on the face, keeping the
   eyes in the upper third and the same crop for the whole take. A crop that
   follows the face is a separate effect and is asked for.
5. Punch-ins: a scale of about 1.12 to 1.18 centred on the face, cut in on
   the first word of the emphasised line and out at its end, or eased over
   0.2 s. They are applied in the composition, on the tile or the full-frame
   footage, so they stay editable.
6. Time the words of the cut file again. Caption times come from this second
   pass, never from arithmetic on the first.
7. Measure the result and read its frame sheet. Check each join on the
   sheet: a jump in head position is expected in a jump cut; a jump in
   lighting or framing means two takes were joined and is reported.

## Taste

- A cut every sentence is a rhythm; a cut every three words is a stutter.
- Alternate the framing across a cut (a punch-in on one side) so a jump cut
  reads as a choice.
- At most one punch-in every 4 to 6 s, on the words that carry the point.
- Keep one breath before the hook's answer and before the call to action.

## Hand over

Map the kept words and pictures to the viewer benefit, change and answer in
`/bymax-video:script`, `references/retention.md`. Use the source's actual
words. Preserve context and record the tightest crop of each punch-in for
the visual review, including when handing over only a cut.

The cut footage, its new `words.json` and the list of what was removed go to
`/bymax-video:compose`, which adds the captions, the cards and the end card
and runs the delivery check. When the user wants only the cut, run the mix
and the delivery check here (`/bymax-video:voice`, `mix`; then the check of
`/bymax-video:compose`, `references/delivery.md`) and report the same way:
measured numbers, what was removed, and that you did not listen to it.
