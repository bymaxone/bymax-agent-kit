---
name: voice
description: 'The sound of a video: narration generated in the brand voice (a paid connector, asked first), the time of every spoken word read with a local speech model for captions and cuts, and one mix made in ffmpeg (voice with EQ and compression, music ducked under it, sound effects on their cues, loudness normalised to the target and measured). A recorded voice is measured against its room and cleaned before it is used (rumble, steady noise, sharp s sounds), locally and free. Also times the words of a recording without generating anything. Usually invoked by /bymax-video:video with an approved brief; on its own it asks what it needs. Triggers: "narration", "voice over", "time the words", "mix the audio", "clean the voice", "remove the noise", "limpar a voz", "tirar o ruído", "narração", "locução", "legendar pela fala", "mixar o áudio", "/bymax-video:voice".'
user-invocable: true
argument-hint: "[narrate | words <file> | clean <file> | mix] [the film folder]"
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
| `narrate` | Generates the narration of the brief with a paid provider: one file per section, or one timed file on the API route. |
| `words <file>` | Times every word of a recording or a narration file. Local and free. |
| `clean <file>` | Measures a recorded voice against its room and cleans it. Local and free. |
| `mix` | Builds the film's one audio track from a plan. Local and free. |
| no mode, called by the director | Whatever the brief's Sound section needs, in the order narrate or clean → words → mix. |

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

**On the API route** (`video-eleven.py`, `references/elevenlabs.md` of
`/bymax-video:generate`) some steps change. In step 3 the sections keep the
printed spelling, because the captions come from them, and the spoken forms go
in `pronunciation`. In step 4 the script records the spend. Steps 5 and 6 give
way to one `voz.wav` with its sections laid out and `words.json` with every
word timed; where the brief asks for another gap or pace, cut or retime at the
section starts in `qa.json` and move the word times with the audio.

## The user's own cloned voice

A clone of the user's own voice, made on ElevenLabs by the user, fixes a
sentence without a new recording and reads the script in another language
in their voice.

- **Theirs only.** ElevenLabs checks that the person cloning is the speaker.
  A clone of anyone else's voice is refused, whoever asks
  (`/bymax-video:generate`, "A real person").
- **Made by the user.** The instant clone takes a short clean recording; the
  professional one takes at least 30 minutes and a higher plan. The user
  makes it in their account; the clone's name goes in the brand kit's
  `voice`.
- **Fixing a sentence.** Narrate only the corrected sentence, time its words,
  and replace the old sentence between word boundaries of the recording
  (`words`), with a short crossfade. Clean the recording first so the room
  sounds the same on both sides, and say that the join must be heard.
- **Another language.** Translate the script, read it back to the user, and
  narrate it with the clone on a multilingual model. The captions come from
  the new narration's word timing, never from the original's.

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

A plan with effects is measured before the mix is kept, because the loudness of
the whole track does not show one sound hiding one word:

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" effects .claude/video/<slug>/audio/plan.json
```

It adds the effects up at the levels of the plan, compares them with the voice
as the mix treats it, about a word at a time, and prints one line per effect. It exits
1 when the voice stands less than 3 dB over the effects on some word, and names
the loudest effect there as `LOUD`, with the moment and how much to take off.
Lower the `volume` of that effect, and of any that plays with it, in the plan
(6 dB is half), or move it into the pause beside the word, and run it again. An effect kept that close on purpose is named in the
report with its reason. Exit 2 means nothing was
measured, and it is not a pass.

Then measure the mix:

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-check.py" .claude/video/<slug>/audio/mix.m4a --audio-only
```

It prints the integrated loudness and the true peak against the target.
Report both numbers. Within one unit of the target is a pass.

## A recording instead of narration

When the presenter's own audio is the voice, nothing is generated, and the
recording is **always measured and treated** before words are timed or
pauses are cut. A voice the viewer strains to follow loses the film, and you
cannot hear it: the numbers below stand in for your ears.

1. **Extract** the audio once, untouched, and keep it:

   ```text
   ffmpeg -v error -i <take> -vn -ac 1 -ar 48000 -c:a pcm_s16le .claude/video/<slug>/audio/take.wav
   ```

2. **Measure** it:

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" noise .claude/video/<slug>/audio/take.wav
   ```

   It prints the speech level, the room level between words, and the gap
   between the two. A gap under 25 dB is reported as noisy. Report the three
   numbers to the user.
3. **Ask how to treat it**, with the suggestions of `/bymax-video:video`
   (`references/interview.md`, "Suggesting the voice treatment"). The local
   clean is the recommendation in every case that it can fix.
4. **Clean** it locally:

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" clean .claude/video/<slug>/audio/take.wav --out .claude/video/<slug>/audio/voice.wav --strength medium
   ```

   It measures the room, then runs one ffmpeg pass: a high-pass at 80 Hz, a
   spectral denoiser told where the noise sits, and a de-esser. `--strength`
   is `light`, `medium` or `strong` (6, 10 or 14 dB of steady noise taken
   out). It does not equalise or compress: the mix does that, once. The
   length does not change, so word times stay valid.
5. **Measure again** and compare. The treatment passed when the room level
   fell, the speech level moved by no more than 1 dB, and the length is the
   same to the millisecond (`ffprobe`). Report both sets of numbers.
6. Time the words on the cleaned file and put it in the plan as the one
   voice clip at start 0. Cut pauses after cleaning, never before: a
   denoiser reads the noise from the gaps.

Measured with this script on a 28 s narration with fan-like noise and hum
added at −39 dBFS: the gap went from 23.3 dB to 31.1 (`light`), 33.9
(`medium`) and 36.0 (`strong`); the speech level moved 0.1 dB and the
length did not change. A recording that was already clean (a gap of
45.6 dB) came out of `light` with its speech level 0.1 dB lower.

### When the local clean is not enough

The filter removes steady noise: a fan, hum, hiss, distant traffic. Another
voice, music in the room, sudden sounds and strong echo are beyond it. The
options, each asked first:

| Tool | Where it runs | What it takes | Good for |
| --- | --- | --- | --- |
| `clean --strength strong` | here, ffmpeg | nothing | more of the same steady noise; past it the voice turns watery |
| `clean --model <file.rnnn>` | here, ffmpeg's `arnndn` | a model file the user downloads (the RNNoise model sets are small and free) | noise that changes: street, keyboard, a room with people. The neural pass is blended at 80% so its artefacts stay under the voice. Not run on this plugin's test material: measure before and after |
| DeepFilterNet (`deep-filter <file.wav> -o <folder>`) | here, its own program | an install the user approves (a binary from its releases page, or `pip install deepfilternet`); MIT or Apache-2.0; 48 kHz WAV in and out | the strongest free local denoiser for speech. Compare the length afterwards |
| ElevenLabs voice isolation | the provider | the recording is uploaded; billed by the minute of audio | speech under music, crowd or heavy noise (`/bymax-video:generate`, `references/elevenlabs.md`) |
| Runway `separate_audio` | the provider | the recording is uploaded; billed per minute and per stem | pulling a voice stem out of a recording with music (`/bymax-video:generate`, `references/runway.md`) |
| recording again | the user | a quieter room, the microphone closer | echo, and anything the tools above leave audible |

Buzzy had no audio clean-up when its tools were read in December 2026. A
tool built to separate the instruments of a song is not a speech denoiser
and is not offered as one. A model that works at 16 kHz returns a dull
voice: prefer one that works at 48 kHz.

After any tool but `clean`, compare the length with the original
(`ffprobe`) and time the words again on the returned file: a tool that
regenerates speech can shift it by a few frames, which is enough to break
the captions. Measure it with `noise` like any other result. Keep the
untouched extract: every treatment starts from it, never from a file that
was already treated.

### What you report

The three numbers before and after, the tool and the strength used, whether
the length held, and that you did not listen. Send a short excerpt of the
same seconds before and after, so the user's ear makes the call:

```text
ffmpeg -v error -y -ss 5 -t 8 -i audio/take.wav -ss 5 -t 8 -i audio/voice.wav -filter_complex "[0:a][1:a]concat=n=2:v=0:a=1" audio/before-after.wav
```

## Music and sound effects

Generated music and effects are paid calls with the same gate, and the brand
kit's `rights` field is read first. A track the user supplies is used as
sent. Never take music from a website, a video or a streaming service.
`/bymax-video:music` measures the track's beats and fits it to the film's
length, and `/bymax-video:sound` writes the `effects` list of the plan from
a cue sheet; both hand their files to the mix above.

## Report

The files written, the length of each section, the word count against the
script, the measured loudness and peak, what was spent, and the sentence:
"I did not listen to this; please play it once before it is published."
