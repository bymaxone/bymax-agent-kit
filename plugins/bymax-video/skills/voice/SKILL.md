---
name: voice
description: 'The sound of a video: narration generated in the brand voice (a paid connector, asked first), the time of every spoken word read with a local speech model for captions and cuts, and one mix made in ffmpeg (voice with EQ and compression, music ducked under it, sound effects on their cues, loudness normalised to the target and measured). Also times the words of a recording without generating anything. Usually invoked by /bymax-video:video with an approved brief; on its own it asks what it needs. Triggers: "narration", "voice over", "time the words", "mix the audio", "narração", "locução", "legendar pela fala", "mixar o áudio", "/bymax-video:voice".'
user-invocable: true
argument-hint: "[narrate | words <file> | mix] [the film folder]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - ToolSearch
---

# Voice — narration, word timings, the mix

Sound is made outside the render engine and joined to the picture at the end:
the engine changes the loudness of audio it carries (measured: a mix at
−14.5 LUFS came out of a render at −11.6), so the mix is produced here and
copied onto the rendered picture by `/bymax-video:compose`.

**You do not hear.** Everything this skill reports about sound is a
measurement: a duration, a loudness, a word time. Whether a voice sounds
natural, a name is pronounced right or the music fits is the user's to
confirm, and the report says so.

## Modes

| Invocation | Does |
| --- | --- |
| `narrate` | Generates the narration of the brief, one file per section, with a paid connector. |
| `words <file>` | Times every word of a recording or a narration file. Local and free. |
| `mix` | Builds the film's one audio track from a plan. Local and free. |
| no mode, called by the director | Whatever the brief's Sound section needs, in the order narrate → words → mix. |

## Narrate

1. **The gate.** Narration is a paid call. It needs an approval line in the
   film's `ledger.json` (`/bymax-video:video` records it). With none, stop
   and ask: what will be generated, on which tool, the estimate, and that the
   script text is sent to the provider.
2. **The voice and its model.** Read `voice` from the brand kit: the voice
   and the model that reads it. When either is empty, ask for it, with the
   suggestions of `/bymax-video:video` (`references/interview.md`,
   "Suggesting the voice and its model"): the newest expressive model the
   session can reach as the recommendation, and three voices for the language
   and the tone with what each is described as. Only the user can judge a
   voice by ear. Save both to the brand kit, and never read on another model
   or voice than the one approved.
3. **The text.** One generation per section of the script, never the whole
   script at once: a section can be redone alone, and its length sets the
   timeline. Write the brand name as `spoken_name` of the brand kit. Numbers,
   units and abbreviations are written the way they are said.
4. **The call.** Which connector and which tool: `/bymax-video:generate`
   holds the providers (`references/elevenlabs.md` there). Record the spend in
   the ledger after each call, failed calls included.
5. **Trim and pace.** Each section loses its leading and trailing silence. A
   tempo change is a decision of the brief, not a default; when the brief asks
   for a brisker read, 1.05 to 1.10 keeps the voice natural.
6. Time the words of each section (below), then lay the sections on the
   timeline with the gaps the brief's beats ask for.

## Words

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-words.py" <audio> --model <ggml model> --out <words.json> --language <code> --offset <seconds> --fixes <spellings.json>
```

- The model path comes from the `whisper` row of `.claude/video/tools.json`.
  Prefer a large model: a small one drops short words.
- `--offset` is where the section starts in the film, so every time in the
  file is film time.
- `--fixes` is the brand kit's `voice.spellings`, written to a file: what the
  model hears, mapped to what the caption shows.
- Read the printed line against the script. A word the model misheard is
  fixed in the spellings file and the script is run again; a word it dropped
  is added to `words.json` by hand, between its neighbours. Never ship a
  caption you did not compare with the script.

One `words.json` per film, the sections concatenated in order, is what the
captions script and every word-timed effect read.

## Mix

Write the plan with the file tool as `.claude/video/<slug>/audio/plan.json`:

```json
{
  "duration": 35.4,
  "voices": [{"file": "v0.wav", "start": 0.35}, {"file": "v1.wav", "start": 4.28}],
  "music": {"file": "music.mp3", "volume": 0.42},
  "effects": [{"file": "pop.wav", "start": 2.73, "volume": 0.8}]
}
```

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" mix .claude/video/<slug>/audio/plan.json --out .claude/video/<slug>/audio/mix.m4a
```

What the mix does, so you can explain it and change it on request: each voice
clip at its start; a high-pass, a presence lift and a gentle compressor on the
voice; the music trimmed to the film, lowered, ducked by the voice through a
sidechain compressor and faded out; effects at their cues; loudness normalised
to −14 LUFS with a −1.5 dBTP ceiling (`--lufs`, `--peak`).

Then measure it:

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-check.py" .claude/video/<slug>/audio/mix.m4a --audio-only
```

It prints the integrated loudness and the true peak against the target.
Report both numbers. Within one unit of the target is a pass.

## A recording instead of narration

When the presenter's own audio is the voice, nothing is generated: extract
the audio, time the words, and put the extracted file in the plan as the one
voice clip at start 0. Noise or room echo is reported, with the options: use
it as it is, clean it with a voice-isolation tool (paid, asked first), or
record again.

## Music and sound effects

Generated music and effects are paid calls with the same gate, and the brand
kit's `rights` field is read first. A track the user supplies is used as
sent. Never take music from a website, a video or a streaming service.

## Report

The files written, the length of each section, the word count against the
script, the measured loudness and peak, what was spent, and the sentence:
"I did not listen to this; please play it once before it is published."
