---
name: music
description: 'Chooses, fits and times the music of a film: takes a track the user owns or a licensed library track (a generated one only after the paid-call gate), finds its tempo, beats and bar starts locally, fits it to the length of the film so it ends on a bar instead of being cut mid-phrase (or repeats it bar-exact when it is short), and moves the cuts that are not inside speech onto the nearest beat. The fitted track goes to the voice mix, which ducks it under the voice. Nothing is taken from a website, a video or a streaming service. Usually invoked by /bymax-video:video; on its own it asks what it needs. Triggers: "add music", "sync the cuts to the beat", "fit this track to the video", "trilha", "música de fundo", "cortar no ritmo da música", "/bymax-video:music".'
user-invocable: true
argument-hint: "[beats | fit | snap] [the track] [the film]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Music: a track that fits the film and a film that moves with the track

Music decides how fast a film feels before a word is heard. This skill picks
the track with the user, measures it, makes it last exactly as long as the
film, and puts the cuts that can move onto its beats.

## Laws

1. **Only music the user may use.** A track the user sends (theirs, or bought
   under a licence they name), a library they subscribe to, or a generated
   track after the gate of `/bymax-video:generate`. The brand kit's `rights`
   field is read first. Never a track downloaded from a website, a video or a
   streaming service, and never "royalty free" on a page's word alone.
2. **The voice wins.** Music sits under speech; the mix of
   `/bymax-video:voice` ducks it. A beat never moves a cut that is inside a
   spoken word or between two words of one sentence.
3. **Measured, not guessed.** Tempo and beats come from the script, with how
   clear the beat is. A track whose beat is not clear is fitted by its bars
   only and no cut is snapped to it.
4. **The source track is never modified.** Every fitted track is a new file.

## Choose

1. Ask what the film should feel like and suggest two or three moods written
   for this film, with a tempo range each (a calm explainer about 70 to 95
   BPM, a product cut 100 to 128, a fast hook 128 to 150), and a recommended
   one (`/bymax-video:video`, `references/interview.md`).
2. Ask where the track comes from: theirs, their library, or generated.
   Generated music is a paid call with the gate (`/bymax-video:generate`,
   "The gate, before every call"), asked for at the film's length plus two
   bars.
3. Save it as `<film>/audio/source-music.<ext>`.

## Measure

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-music.py" beats <film>/audio/source-music.mp3 --out <film>/audio/beats.json
```

`beats.json` holds the length, the tempo (`bpm`), how clear the beat is
(`clarity`, and `clear` from 0.3 up), every beat and every bar start
(`downbeats`, every fourth beat from the strongest phase). Exit 1 means no
beat was found (a pad, a drone, a piano rubato): `beats.json` is still written
with the length and no grid, so `fit` below trims the track from its opening,
and refuses a track shorter than the film. Do not `snap` to it.

A `FLAT` line (`flat` in the file) means the track is as loud from its first
bar to its last: fewer than two seconds of it, before the final fade, are 3 dB
under its loud part. It runs under the film and marks nothing. This is common:
22 of the 36 tracks of one brand's library are flat, among them one generated
from a prompt that asked for a stop and a calm passage. Do not buy another
take for it. Shape the fitted copy instead ("Shape", below).

## Fit

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-music.py" fit <film>/audio/source-music.mp3 <film>/audio/beats.json --duration 35.4 --out <film>/audio/music.wav
```

- A track longer than the film starts on the bar, or at the opening, that
  makes the film end closest to the end of a bar, so the music resolves instead of stopping.
  Say which bar it starts on; offer the opening instead when the track's
  intro matters.
- A shorter track plays up to its last bar start, then repeats from its first
  bar start to its last one, so every joint lands on a bar.
- Fit also writes the beat grid of the fitted copy beside it
  (`music.beats.json` for `music.wav`), in seconds of the film. Snap the cuts
  against that file, not the source `beats.json`.
- `--fade 1.5` adds a fade at the end when the film's last frame is not a
  hit; the mix also fades the music for 1.2 s. `--dry-run` prints the
  command.

### Shape

A flat track gets its stops and its quiet stretches here, at moments of the
film the brief names: a stop where the voice or the picture stops, a muffled
stretch where the film is calm, the full band back on the payoff. Two or three
are enough. Write them to a new file:

```text
ffmpeg -v error -y -i <film>/audio/music.wav -af "lowpass=f=650:enable='between(t,19.4,23.7)',volume='if(between(t,1.9,2.9),0,if(between(t,19.4,23.7),0.5,1))':eval=frame" <film>/audio/music-shaped.wav
```

`volume` at 0 is a stop; `lowpass` with half the volume is a muffled stretch
(the filter alone leaves the bass, and the track stays as loud). The times are
seconds of the film. Put the stops between words and the returns on a bar start of
`music.beats.json` when the beat is clear. Run `beats` on the new file: the
`FLAT` line is gone when the quiet parts add up to two seconds. Then the plan
below names the shaped file.

The fitted file goes into the voice mix plan as `"music": {"file":
"music.wav", "volume": 0.42}` (`/bymax-video:voice`, "Mix"). Sound effects
for the same film come from `/bymax-video:sound` and join the same plan.

## Snap the cuts

Only when `clear` is true. Write the cuts that may move as
`<film>/edit/cuts.json` (`[12.38, 18.02]`, or objects with an `"at"` time), from
the edit plan of `/bymax-video:edit`: cuts between shots, the start of a
B-roll, a title's entrance. Never a cut inside a take of speech.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-music.py" snap <film>/edit/cuts.json <film>/audio/music.beats.json --words <film>/material/words.json --out <film>/edit/cuts-on-beat.json
```

Each cut moves to the nearest beat within 0.15 s (`--tolerance`), unless that
beat falls inside a spoken word. The output says, per cut, where it moved and
why it did not. Apply the moved times in the edit plan, and put the strongest
change (the reveal, the product, the payoff) on a bar start.

## Report

The track and where it came from, its tempo and how clear the beat was,
whether it was flat and where it was shaped, the bar it starts on or how it
was repeated, which cuts moved onto beats and which did not and why, and: "I did not listen to this; please play it once
with the picture before it is published."

## Taste

- Cut on the beat at the changes that matter, not on every beat; a film cut
  on every beat feels like a slideshow.
- A tempo near the pace of the speech feels natural; a much faster track
  under a calm voice reads as an ad.
- When the voice starts, the music drops back; a hook with no voice can let
  the music lead for its first bar.
