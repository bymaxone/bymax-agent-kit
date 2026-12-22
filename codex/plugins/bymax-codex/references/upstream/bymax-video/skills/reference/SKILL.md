---
name: reference
description: 'Reads a video you send as a reference and writes a breakdown a new film can be built from: the hook of the first seconds, the structure beat by beat, what is said with its times, every cut and on-screen change, the animation points named with the effects catalogue, the pacing in numbers, and the caption style. Then it maps that structure onto your own product as a blueprint for /bymax-video:video. Local and free: it uploads nothing. A reference shows a pattern; its words, footage, art and music are never reused, while a film of your own can be reused as a template. Triggers: "analyse this video", "break down this reel", "make one like this", "use this video as a base", "analisar esse vídeo", "extrair o roteiro do vídeo", "fazer um igual a esse", "usar esse vídeo como base", "/bymax-video:reference".'
user-invocable: true
argument-hint: "<video file> [more files] [what the new film is about]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Reference — reading a video to learn how it is built

A reference video is evidence of what works for an audience: how it opens,
how fast it moves, where something appears on screen and why. This skill
turns one into a written breakdown and a blueprint for a new film of the
user's own.

## Two kinds of source, two different rules

| The video is | What may be taken from it |
| --- | --- |
| **someone else's** (a creator's reel, an ad, a competitor) | The way it worked, reproduced faithfully: the kind of hook, the order of beats, the pacing, the kind of call to action, which effects appear and when. Never the video itself: not its script wording, its footage, its art, its music or the person in it. The new film is not an identical copy; its script, screens and examples are written fresh for the user's product and audience. |
| **the user's own film** | Anything: it is a template. When its project still exists under `.claude/video/`, copy that project and change it, rather than rebuilding it from the pixels. |

Ask which it is when the request does not say. When in doubt it is someone
else's.

## What you can and cannot read

- **You see frames, not motion.** An animation is inferred from frames a
  fraction of a second apart. Sample densely where something happens.
- **You do not hear.** Speech is read through the local speech model. Music,
  tone of voice and sound effects are not perceived: say so in the breakdown,
  and ask the user what the sound is like when it matters.
- **The scripts find candidates.** Cuts are found reliably. A card sliding in
  is found sometimes, a slow zoom or a fade never. The frame sheets decide.

## Procedure

1. **Probe and look.** The delivery check with a frame sheet
   (`/bymax-video:video`, `references/intake.md`). A screen recording of a
   phone playing the video has the app's interface around it: note the area
   the video itself occupies and read only that.
2. **Cuts and changes.**

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-shots.py" <video> --out <film>/material/<name>-shots.json --sheet <film>/material/<name>-shots.jpg
   ```

   It writes every shot with its start and length, the times something
   changes inside a shot, the pacing numbers, and a sheet with the middle
   frame of each shot. A film made of motion graphics has few cuts and many
   changes; lower `--change` to find more of them, and expect false ones.
   Add `--colours 5` to have it report the colours that fill the middle
   frame of every shot, each as a hex value with its share. It measures
   what fills the frame, not which colour the eye goes to: read the accent
   off the sheet.
3. **Speech.** Time the words (`/bymax-video:voice`, `words`), with the
   video's language. No speech, or speech under music the model cannot
   separate, is reported as such.
4. **Dense frames where it matters.** For the first three seconds, and for a
   second around every cut and every change, extract frames at about ten a
   second into a sheet and read them in order. That is where the hook and
   the animations are.
5. **Write the breakdown** to `<film>/material/<name>-reference.md`, in the
   sections below. Every line states what a frame or the transcript shows; a
   guess is marked as one.
6. **Blueprint.** Map the structure onto the user's product
   ("Blueprint" below) and hand it to `/bymax-video:video` as the starting
   point of the interview and the brief.

## The breakdown

1. **Facts.** Length, frame size, shots, cuts per minute, words per second,
   whether a person is on screen and for how much of the film.
2. **Hook (0 to 3 s).** What is on screen at frame 0, the first words, the
   first change and when it comes. Name the kind of hook: a claim that
   contradicts the viewer, a result shown first, a question, a number, a
   mistake called out, a countdown or a list promised. Note separately
   what the voice, picture and title establish. Read the first two
   sentences in isolation when available. What expectation do they set
   and what, if anything, changes it? Give the time of the turn if seen.
   Label any prediction about the viewer as your reading.
3. **Structure.** The beats with their times and share of the film: hook,
   problem, turn, proof or demonstration, payoff, call to action. Say in one
   line what each beat does for the viewer. Separate what the creator
   recommends from what the edit demonstrates. Time the change after the
   opener, the missing detail, viewer consequence, each answer and any
   new question. Mark unresolved promises. Use the blueprint to carry
   those choices into `/bymax-video:script`, `references/retention.md`.
   Only a supplied audience curve can locate an observed drop.
4. **What is said.** For a third party's video: an outline in your own
   words, beat by beat, with at most one short quoted line where the exact
   wording is the point. For the user's own film: the full transcript.
5. **Animation points.** One row each:

   | Time | Triggered by | What happens on screen | Catalogue effect | Needs |
   | --- | --- | --- | --- | --- |
   | 2.7 | the word "wrong" | a red label slams onto the card | `stamp` | local |

   The effect names and the "Needs" column come from `/bymax-video:effects`.
   Something the catalogue does not hold is described and marked as new.
6. **Look.** Layout (where the person, the product and the text sit),
   caption style (words per group, size, colours, position), type, colour,
   how scenes change. The colours come from `--colours`, as hex values with
   their shares, and the accent from the sheet.
7. **Sound, as far as it can be measured.** Whether there is speech, its
   rate, the loudness. Then: "Music, voice tone and sound effects were not
   heard."
8. **Why it probably works, and what would not transfer.** Short, and marked
   as your reading. A pattern that depends on the creator's face, fame or
   niche does not transfer.

## Blueprint

A table the director can start from: the reference's beats in order, each
with its length scaled to the new film, what the user's own product would
show in that beat, the effect, and what it needs. Then:

- which effects are free and which need a cut-out or a paid generation;
- what material the user would have to supply (a recording of this screen, a
  take of that line);
- two or three hooks for the user's product written in the reference's
  pattern, as suggestions for the interview;
- the reference's call to action and last screen: what it asks, in which
  second, spoken or written, and what the screen shows. With one line saying
  whether anything shows the video performed (counts the user gave, or a
  research report that ranked it). When it did, the blueprint recommends
  keeping the kind of hook and the kind of call, and writes both for the
  user's product; when nothing shows it, it says so and offers them as an
  option.

The blueprint is a proposal. `/bymax-video:video` still interviews, asks
permission and writes the brief; nothing is produced from a blueprint alone.

## Saving the pattern

A breakdown is worth more than one film. When the user wants to make more
films this way, or the video came out of a research report that ranked it,
offer to save its pattern: the way it worked, as numbers and a table, with
nothing of the video in it.

Write it to `.claude/video/patterns/<name>.md`, in this order:

1. **Where it comes from.** The link or the file, the account, the date it
   was read, and whether it is someone else's video or the user's own film
   (then the path of its project).
2. **What backs it.** The numbers that show it performed and where they
   come from (a research report, counts the user gave), or "nothing
   measured".
3. **Numbers.** Format and length; shots, cuts per minute and when the
   first cut comes; words a second; how much of the film has a person on
   screen; the colours.
4. **Hook.** Its kind (`/bymax-video:script`, `references/hooks.md`), how
   long it takes to say, how many words are shown, what is on screen at
   frame 0.
5. **Beats.** One row each: the beat, its share of the film, what it does
   for the viewer, what is on screen, the catalogue effect.
6. **Look.** Layout, caption style, how scenes change.
7. **Call.** Its kind, where it falls, what the last screen shows.
8. **What does not transfer.**
9. **Films made from it.** A table that starts empty: the date, the film,
   what was changed, and how it did once the user reports numbers.

A pattern never holds the video's words beyond one short quoted line, its
frames, its art or its music. A pattern of the user's own film may point at
the project to copy.

`/bymax-video:video` reads the folder at intake and offers a saved pattern
as a starting point; after a delivery it adds the film's row. A pattern
whose films did worse than the user's usual is said to be so the next time
it is offered.

## Several references

Break each one down, then add a comparison: what they share (that is the
pattern worth following) and where they differ (that is a choice to offer
the user).
