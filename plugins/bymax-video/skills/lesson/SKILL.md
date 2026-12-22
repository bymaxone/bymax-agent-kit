---
name: lesson
description: 'Edits a screen-recorded lesson or tutorial (a course module, a product walkthrough, a coding session) into a 16:9 file ready for a course platform or YouTube: it times every word locally, finds every stretch without speech and measures whether the screen moves during it (a still stretch is cut, a moving one, like a build or an agent typing, is sped up and muted), proposes the cut list, zooms into the part of the screen the voice is talking about, writes the chapters a video page reads and the metadata the file carries, and writes subtitles checked for readability. Everything is approved before it is cut, and the source is never modified. Also says how to record a lesson so it needs little editing. Triggers: "edit this lesson", "edit my screen recording", "edit this tutorial", "course video", "add chapters", "zoom on the screen", "editar essa aula", "editar a gravação de tela", "aula do curso", "capítulos do vídeo", "zoom na tela", "/bymax-video:lesson".'
user-invocable: true
argument-hint: "[record | plan | cut | finish] [the screen recording, and the lesson folder]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Lesson — a screen recording edited so a student can follow it

A lesson is watched to learn, not to be entertained: the student has to see
what is clicked, read what is typed and find the part they need again
later. A tight cut matters less here than in a reel, and hiding what the
screen did matters more. This skill keeps every step the student needs,
removes the waiting, and makes the screen readable.

## Laws

1. **The source is never touched.** Every output is a new file in the
   lesson's folder.
2. **A step the student must repeat is never cut.** A command typed, a
   setting changed, a file opened: when the voice is silent while the
   screen does it, the stretch is sped up, not removed. Only a stretch where
   the screen stays still is cut.
3. **The plan is approved.** The cut list, the zoom list and the chapters
   are shown and approved before anything is rendered.
4. **The screen is readable at the size it is watched.** Code, a terminal or
   a setting the voice names is zoomed until it can be read on a laptop
   screen, and the zoom stays still while the student reads.
5. **Nothing secret is published.** A key, a token, a password, an email
   address or a customer's data visible on the screen is reported with its
   time and is blurred or cut before delivery, after the user says which.

## Record (before the take, when asked)

Tell the user, as a short checklist written for their setup:

| Setting | Why |
| --- | --- |
| 1920×1080 (or 2560×1440 downscaled), constant 30 fps | a variable rate drifts the sound when cut; a larger canvas leaves room to zoom |
| editor and terminal font at 18 to 22 pt, a light or dark theme kept for the whole course | a zoom cannot rescue text that was too small to record |
| notifications off, a clean browser profile, a demo account | nothing personal or secret on screen (law 5) |
| the microphone 10 to 15 cm from the mouth, recorded to its own track | a separate track can be cleaned without touching the screen |
| one lesson, one outcome, 5 to 12 minutes | engagement drops on longer videos; split a long topic into lessons |
| say the step before doing it ("now I open the terminal") | the words time the zooms and the chapters |
| a mistake is fixed by pausing three seconds and saying the sentence again | the cut list finds the repeat; no need to restart the take |

## Plan

For each finished lesson apply the teaching guidance in `/bymax-video:script`,
`references/retention.md`. Identify the task, a useful change of view and the
working result. Preserve the lesson's substance. Before handover include the
visual review from `/bymax-video:compose`, `references/delivery.md`. When
the renderer already checks technical delivery, verify the plan separately
with `--visual-only` and include `story` in the plan.

1. Probe the recording and make a frame sheet (`/bymax-video:video`,
   `references/intake.md`), with one frame every 5 to 10 s: the sheet is how
   you see what the screen did. Note the size, the rate and whether it is
   variable. Normalise a variable rate to a constant 30 fps first.
2. Time the words (`/bymax-video:voice`, `words`) and read the transcript
   whole.
3. Find the stretches without speech and whether the screen moves during
   them:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-lesson.py" gaps <lesson>/material/words.json --duration <seconds> --video <recording> --min 3 --out <lesson>/edit/gaps.json
   ```

   Each stretch comes back with `frozen_share` (how much of it the picture
   is still) and an action: `cut` when the screen is still for 80 % of it or
   more (keep 0.3 s), `speed` with a factor of 2 to 8 when it moves. Read
   the frame sheet over every `speed` row: a stretch where only a cursor
   blinks is a `cut`; a stretch where the student must see an output appear
   keeps its last second at normal speed.
4. Write `<lesson>/edit/plan.md`: the transcript with times, and one table
   of every proposed change, in the edit skill's form (`/bymax-video:edit`,
   "Plan"), with these kinds added:

   | Kind | Rule |
   | --- | --- |
   | dead air, screen still | cut to about 0.3 s |
   | dead air, screen moving | sped up 2 to 8 times, sound muted, the last second kept at normal speed when the result appears in it |
   | a repeated sentence after a pause | the later, complete take is kept |
   | something secret on screen | its time and what it is; blur or cut, the user picks |

5. Propose the zooms: one row per moment the voice names something small on
   the screen ("this line", "here in the settings", "the error says"), with
   the time, the region as the centre of what to show (`x`, `y` as fractions
   of the frame) and a scale (1.4 to 2.0 for a panel, 2.0 to 2.5 for one
   line of code). A zoom lasts while the student reads, at least 2 s, and
   never two in a row closer than 1 s apart. Read the frame at the zoom's
   time to place it.
6. Propose the chapters: a title of a few words for each step of the
   lesson, the first at 0, each at least 10 s long, three or more.
7. Show the plan, the zooms and the chapters with the resulting length, and
   ask: approve, or change lines by number. **Stop.**

## Cut

1. Write the kept segments, in order, to `<lesson>/edit/plan.json`:
   `{"keep": [{"start": 0, "end": 41.2}, {"start": 41.2, "end": 58.0, "speed": 4}]}`.
   A segment with `speed` above 1 has its sound muted.
2. Render the cut:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-lesson.py" cut <recording> <lesson>/edit/plan.json --out <lesson>/edit/cut.mp4 --fps 30
   ```

3. Time the words of the cut file again. Zoom and chapter times come from
   this second pass, never from arithmetic on the first.
4. Write the approved zooms with the new times to `<lesson>/edit/zooms.json`
   and render them:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-lesson.py" zoom <lesson>/edit/cut.mp4 <lesson>/edit/zooms.json --out <lesson>/edit/zoomed.mp4 --ramp 0.4
   ```

   Each zoom eases in and out over `--ramp` seconds. Read the frame sheet of
   the result at every zoom: the named thing is inside the frame and
   readable, and nothing important was pushed out of it.

## Finish

1. Clean and level the voice (`/bymax-video:voice`, "A recording instead of narration", then `mix`
   with the voice alone), normalised to −14 LUFS, and join the mix onto the
   picture as `<lesson>/final.mp4`.
2. A title card or an end card, when the course has one, is made by
   `/bymax-video:compose` at 1920×1080.
3. Chapters, from the times of the finished file:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-lesson.py" chapters <lesson>/chapters.json --duration <seconds> --text <lesson>/chapters.txt --meta <lesson>/chapters.ffmeta
   ffmpeg -i <lesson>/final.mp4 -i <lesson>/chapters.ffmeta -map_metadata 1 -map_chapters 1 -c copy <lesson>/<slug>.mp4
   ```

   `chapters.txt` is what the user pastes into a video page's description;
   the command refuses a list that page would ignore.
4. Subtitles, written by the speech model from the finished file, in the
   spoken language, then checked:

   ```bash
   ffmpeg -y -v error -i <lesson>/final.mp4 -vn -ar 16000 -ac 1 <lesson>/final-16k.wav
   whisper-cli -m <ggml model> -l <code> -f <lesson>/final-16k.wav -osrt -of <lesson>/<slug>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-lesson.py" srt-check <lesson>/<slug>.srt --fix <lesson>/<slug>.srt --chars 42
   ```

   The check refuses a cue of more than two lines or 42 characters a line,
   one on screen for less than 0.8 s or more than 7 s, and one that overlaps
   the next. `--fix` rewraps the lines; a cue still refused is split or
   merged by hand. Read the whole file for words the model misheard (tool
   names, commands) and fix them. A subtitle file in another language is a
   translation the user approves, never published unread.
5. Run the delivery check at 1920×1080 (`/bymax-video:compose`,
   `references/delivery.md`, with `--width 1920 --height 1080`) and read the
   close-ups: text on screen sharp, no frame left from a cut, the zooms
   smooth.
6. Report: the file, its measured numbers, the length before and after,
   what was cut and what was sped up, the chapters, the subtitle file, the
   secrets found and what was done with each, and that you did not listen
   to it.

## Taste

- Speed up what the student needs to see happen; cut what they only wait
  through.
- A zoom is a pointer, not decoration: one per idea, held while it is read.
- Keep the voice's small hesitations when they carry thinking ("let's see
  why this failed"); a lesson that sounds scripted teaches less.
- A chapter title says what the student can do after it, not what the
  section is called in your notes.
