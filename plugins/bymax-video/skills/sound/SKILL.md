---
name: sound
description: 'Designs the sound effects of a film: writes a cue sheet from the edit and the captions (a pop when a word lands, a whoosh into a transition, a riser into a reveal, a hit on it, a click on a tap, a ding on a result), makes the six basic sounds locally with no download and no licence question, checks the sheet for clutter (cues too close together, loud sounds over speech, a cue past the end) and hands the kept cues to the voice mix. Library or generated effects take the same places, generated ones only after the paid-call gate. Usually invoked by /bymax-video:video; on its own it asks what it needs. Triggers: "add sound effects", "sfx", "whoosh on the transitions", "pop on the captions", "efeitos sonoros", "som de transição", "/bymax-video:sound".'
user-invocable: true
argument-hint: "[make | place] [the cue sheet] [the film]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Sound: the effects that make a cut feel finished

Sound effects carry the eye: the viewer hears a transition before they read
it. Too many make a film tiring, so this skill places them from a sheet,
measures the sheet, and keeps the voice clear.

## Laws

1. **Only sounds the user may use.** The six sounds this skill makes, a
   library the user owns, or a generated sound after the gate of
   `/bymax-video:generate`. Never a sound taken from a website or a video.
2. **Speech stays clear.** A loud effect (whoosh, riser, hit) over a spoken
   word is flagged and moved or lowered; soft ones (pop, click, ding) may sit
   on a word.
3. **One cue per moment.** Cues closer than 0.8 s are thinned, except a hit
   that lands where a riser ends.
4. **Every cue has a reason** in the sheet: the event in the edit it
   belongs to.

## Make the sounds

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-sfx.py" make all --outdir <film>/audio/sfx
```

| Kind | Default length | Use it for |
| --- | --- | --- |
| `pop` | 0.14 s | a caption word, an icon, a number appearing |
| `click` | 0.04 s | a tap, a cursor, a toggle |
| `whoosh` | 0.5 s | into a transition or a slide; it peaks at its middle |
| `riser` | 1.6 s | the build into a reveal; it ends on the cue |
| `hit` | 0.7 s | the reveal, the logo, the payoff |
| `ding` | 0.9 s | a result, a checklist item, a correct answer |

`make <kind> --out <file> --length <s>` makes one at another length. The
sounds are synthesised by ffmpeg, so they are the user's to use; a library
or generated sound of the same kind replaces the file under the same name.

## Write the cue sheet

Read the edit plan, the transitions (`/bymax-video:transitions`), the effects
the film uses and the caption words, then write `<film>/audio/cues.json`:

```json
[
  {"at": 2.73, "kind": "pop", "why": "first caption word"},
  {"at": 8.4, "kind": "whoosh", "why": "whip into the demo"},
  {"at": 21.0, "kind": "riser", "why": "build to the price"},
  {"at": 21.0, "kind": "hit", "why": "the price"}
]
```

`at` is the moment the sound belongs to: the cut for a whoosh (it is placed
so its peak lands there), the reveal for a riser (it ends there), the event
for the rest. `volume` per cue overrides the kind's level.

## Place

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-sfx.py" place <film>/audio/cues.json --words <film>/material/words.json --duration 35.4 --out <film>/audio/effects.json
```

The script measures each sound file in the `--folder` (named as the mix plan
beside the output reads it, `sfx` by default), so a sound made at another
length or replaced by a library one still lands on its cue. It sorts the cues,
drops the ones too close together or past the end, flags loud ones over speech, and writes the `effects` list of the voice
mix plan (`/bymax-video:voice`, "Mix"). Copy that list into
`<film>/audio/plan.json` beside the music from `/bymax-video:music`. Read what
was dropped and flagged and fix the sheet rather than forcing it.

The flag goes by the kind of sound, not by how loud the file is. With the voice
in the plan, measure the effects against it, then run the mix:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" effects <film>/audio/plan.json
```

Each `LOUD` line is an effect that comes within 3 dB of a spoken word: lower it
by what the line says, move it into a pause, or keep it and say why in the
report (`/bymax-video:voice`, "Mix"). A generated or library sound needs this
most: its level is whatever its maker gave it. Measured: four lamps lighting up
one after another stood over the words beside them, each word was still timed
correctly, and the finished mix passed its loudness check.

## Report

How many cues were kept, which were dropped or flagged and why, the smallest
margin the voice keeps over an effect and any effect kept closer than 3 dB,
where the sounds came from, and: "I did not listen to this; please play it once with
the picture before it is published."

## Taste

- A short film rarely needs more than one effect every two or three
  seconds; a calm explainer needs a few, at the transitions.
- Pop every caption word only in a fast hook; after it, keep pops for the
  words that carry the point.
- The same whoosh on every transition becomes noise; vary the length or
  leave some cuts dry.
