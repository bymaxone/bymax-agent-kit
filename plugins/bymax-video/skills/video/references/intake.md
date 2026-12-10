# Intake — reading what the user sent

Read every file before the first question. The goal is a table the brief can
quote: what each file is, how long, what is usable in it and what is wrong
with it.

## Per file

| Kind | What to do | What to note |
| --- | --- | --- |
| Video | Probe it and make a frame sheet with the delivery check script, then look at the sheet. | Size and orientation, frame rate, length, whether it has audio, what is in frame (a face, a screen recording, b-roll), a recording mark in the status bar, burned-in captions or watermarks, shaky or dark stretches. |
| Video with speech | Also time the words (`/bymax-video:voice`, timing only: it is local and free). | The transcript with times, the language, false starts and repeated takes, long silences, the sentence that would make the hook. |
| Audio | Probe it, measure its loudness, time the words when it is speech. For speech, in a video file too, measure the room against the voice: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" noise <file>`. | Voice or music, length, loudness, and for speech the three numbers of the noise measurement: speech level, room level, gap. |
| Image | Look at it. | What it shows, its size, whether it has transparency, whether it is a logo or a screenshot. |
| A reference video ("make it like this") | Hand it to `/bymax-video:reference`: hook, beats, speech, cuts, animation points in the catalogue's names, and a blueprint for this product. | It shows what is wanted. It is never material: nothing of it goes into the film. |
| A link | Ask before fetching anything; a page is read, not downloaded into the film. | |

The frame sheet of a video, one frame every two seconds:

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-check.py" <file> --sheet .claude/video/<slug>/material/<name>-sheet.jpg --json
```

The check's verdicts compare the file with the delivery target, which source
material is not expected to meet; at intake only the facts and the sheet
matter. Read the sheet as an image. For a long file use `--every` so the
sheet stays readable (about thirty frames).

## What to conclude

- **Who is on screen.** A face talking to the camera makes the default layout
  possible. A screen recording alone makes an app film with narration. Both
  make the face-beside-app film.
- **What the film can say.** When the user gave no script and someone speaks
  in the material, the transcript is the script's first draft. When nobody
  speaks, the script is written and shown in the brief.
- **How the app is shown.** In use, as video: a screen recording of someone
  doing the thing the beat is about (opening the screen, typing, tapping,
  the result arriving). A still capture stands in only where the beat shows
  a screen on which nothing moves, such as a finished summary held for a
  second. A film about an app whose material is only stills is missing its
  recordings: say so and get them (see "Recording the app" below) before the
  brief. Either way the screen is shown inside the iPhone frame.
- **What has to be fixed first.** A horizontal recording, a recording mark in
  the clock, speech that clips, a logo with a background. Each one becomes a
  line of the brief with the fix.
- **What is missing.** A logo, the app's screen for a beat the script
  mentions, a clean take of a sentence. Ask for it in the interview, with the
  alternative when there is one.

## The brand's earlier films

When `.claude/video/films.json` lists films, or the user points at videos
of the brand already published, they are the standard this film is held to.
Make a frame sheet of the most recent two and read, from the sheets:

| Element | What to read | Where it is kept |
| --- | --- | --- |
| brand mark | whether a logo stays at the top, which version, where | `wordmark`, `top_mark` |
| progress bar | whether there is one, and where | `top_mark.progress` |
| captions | words per group, size, height, the lit colour | `captions` |
| end card | background, logo, headline, line, link, and the mascot: which pose, still or moving | `end_card` |

Compare each with `brand.json`. An element those films share and the kit
does not hold is written into the kit after one question that shows what
you saw ("the last two films keep the logo at the top and end on a still
mascot: keep both as the standard?"). From then on it is a default the
film follows without asking. The look that must differ from film to film
(the wash, the accent, the backdrop) is not a standing element
(`/bymax-video:compose`, `references/house-style.md`, "A new look per
film").

A film that leaves out a standing element, or animates what the standard
keeps still, is a change the user asked for by name. Otherwise it is a
defect the user will ask to have fixed.

## What the app can do

A beat that shows the app promises a screen. Before that beat goes into the
brief, open the app on the plan the film is about and reach that screen
with the data the beat names. Measured: a brief promised three saved
workouts on screen, and the free plan the film advertised keeps one; the
scene was rebuilt after approval. A screen the app cannot show is replaced
in the interview, with what it can show instead.

## Recording the app

When the film shows an app and no recording of it came with the request, the
recording is made, not replaced by captures.

| Where the app runs | How it is recorded |
| --- | --- |
| The user's own project, on a simulator or emulator this session can drive | Drive the flow and record the screen as video for the whole flow (iOS Simulator: `xcrun simctl io <device> recordVideo --codec h264 <file>.mov`, stopped with an interrupt; Android emulator: `adb shell screenrecord`). A test runner that taps by identifier gives the same take every time. |
| A phone in the user's hand | Ask for the phone's own screen recording of the flow, vertical, with Do Not Disturb on. |
| Nowhere this session can reach | Ask the user for the recording and say which flow, from which screen to which. |

Before recording: a clean status bar (a fixed time, full battery, no
carrier oddities), no notification, test data with no real person's name,
and whatever the screen needs to look alive (a location feed for a map, a
seeded history for a chart). Walk the flow once without recording to learn
it, then record it in one take from the first screen to the result. Record
longer than the beat needs: the film cuts and re-times it. Captures taken
while learning the flow are notes, not material.

Write the table to `.claude/video/<slug>/material/intake.md`. State only what
you saw on a sheet or read in a transcript: a guess about a file you did not
open is not an intake line.
