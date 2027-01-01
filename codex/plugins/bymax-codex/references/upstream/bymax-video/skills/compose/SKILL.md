---
name: compose
description: 'Builds and renders a short video from an approved brief: scenes written as HTML and animated on a timeline, rendered by a pinned local engine (HyperFrames), with the audio mix joined afterwards and the result measured. The house style is the default: a 9:16 reel with the presenter''s face in a tile beside the app playing inside a phone frame, glass cards timed to the words, two-word captions with the spoken word lit, and an end card; every element sits inside the area the platforms leave clear. Other looks and effects come from /bymax-video:effects. Runs the engine''s layout check and the delivery check before anything is handed over. Usually invoked by /bymax-video:video; on its own it asks for the brief. Triggers: "compose the video", "render the reel", "build the scenes", "montar o vídeo", "renderizar o reel", "montar as cenas", "/bymax-video:compose".'
user-invocable: true
argument-hint: "[setup | build | check | render] [the film folder]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - Grep
  - AskUserQuestion
  - Skill
---

# Compose — scenes, render, check

A film is a small web project: HTML for what is on screen, a paused timeline
for when, and an engine that seeks that timeline frame by frame in a headless
browser. That makes a film editable (move a card, change a word, re-render)
and checkable (the engine reports text outside the safe area, overlaps and
empty frames before anyone watches).

Two rules hold everywhere in this skill:

- **The brief is the scope.** Build what the approved `brief.md` says. A
  scene, an effect or a line that is not in it goes back to
  `/bymax-video:video` first.
- **Audio never rides the render.** The engine changes the loudness of audio
  it carries (measured: −14.5 LUFS in, −11.6 out). The film is rendered
  silent, or with audio only as a timing guide, and the mix from
  `/bymax-video:voice` is copied onto it afterwards.

## Reference routing

| Doing | Read |
| --- | --- |
| installing or calling the engine, its contract, what it must never be asked to do | `references/hyperframes.md` |
| the house style: geometry, type, cards, captions, the end card | `references/house-style.md` |
| compiling a local motion scene or showing an illustrative effect comparison | `references/motion.md` |
| checking and delivering | `references/delivery.md` |
| an effect that is not in the house style | `/bymax-video:effects` |

A film the brief declares silent is rendered without an audio track and
checked with `video-check.py <file> --silent`, which keeps every picture check
and refuses an audio stream. A film that should have sound and has none is a
failed mix, never a silent film. Before installing the engine, read the
`hyperframes` row of `.claude/video/tools.json`; never search the whole disk.

## Modes

| Invocation | Does |
| --- | --- |
| `setup` | Installs the engine under `.claude/video/engine/` after asking (`references/hyperframes.md`). |
| `build` | Writes the film's `project/` from the brief: starter, assets, scenes, captions. |
| `check` | Runs the engine's check and reads its findings. |
| `render` | Renders, joins the mix, runs the delivery check, delivers. |
| no mode, called by the director | `build` → `check` → `render`, stopping at the first thing only the user can decide. |

## Build

1. **Engine.** The `hyperframes` row of `.claude/video/tools.json` must be
   usable. When it is not, run `setup`: it asks first, because it downloads.
2. **Project.** Copy the starter (`starter/` beside this file) to
   `<film>/project/` and set the brand kit's colours in the `:root` block of
   `index.html`. That block is the only place a brand colour is written.
3. **Assets.** Into `<film>/project/assets/`: the font file as
   `fonts/brand.ttf`, the logo, and every clip, each prepared with ffmpeg so
   the browser plays it without help: H.264, 30 fps, no audio track, and no
   larger than it is shown. A phone recording shown 350 px wide is scaled to
   about 830 px wide (2× for sharpness), not left at its native size. The
   app is a recording of its use wherever something on its screen moves, a
   still only where nothing does, and both go inside the iPhone frame. The
   backdrop is footage or artwork of this film, never a flat gradient
   (`references/house-style.md`, "Backdrop" and "A new look per film").
   A cut-out with transparency is a VP9 WebM with alpha
   (`/bymax-video:generate`).
4. **Scenes.** For catalogue entries with a compiled scene, read
   `references/motion.md` and use the compiler for the approved form.
   One file per scene under `compositions/`, each a `<template>`
   whose timeline covers that scene only. Times come from `words.json` and
   the brief's beats: a card appears on the word that names it, never on a
   round number picked by eye. Follow the engine's contract
   (`references/hyperframes.md`, "The contract") to the letter.
5. **Marks.** When the brand kit's `top_mark.show` is true, copy the kit's
   `wordmark` to `assets/wordmark.png`, fit `compositions/marks.html` to
   the film's beats and mount it for the film without its end card
   (`references/house-style.md`, "Standing marks"). Every scene's first row
   then starts at 412 px.
6. **Layout.** Before a scene's geometry is final, write
   `<film>/material/layout.json`: for each scene, every mark, panel, subject
   and caption band with its box, and the widest tilt of anything that
   rotates. A cut-out goes in by its visible box, never by its file's box:

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-layout.py" box <film>/project/assets/<cut-out>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-layout.py" fit --size <WxH> --box <x1,y1,x2,y2> --lane <top,bottom> --centre-x <x>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-layout.py" check <film>/material/layout.json
   ```

   `box` prints the source size and the visible box; `fit` prints the
   element's box for the scene (`element`) and the box to write into the
   layout file (`visible`). `check` exits 1 when two things of different kinds overlap, when
   something crowds a mark or a subject, or when a mark sits above the
   clear band; the file's shape is in the script's header. A scene is not
   rendered while `check` fails, and the file is checked again after every
   change of geometry. The boxes in the file are the ones in the scene: a
   layout file that passes while the scene differs from it is a false
   report.
7. **Captions.** Generate the captions scene from the film's `words.json`:

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-captions.py" <film>/audio/words.json --out <film>/project/compositions/captions.html --duration <seconds> --font-file assets/fonts/brand.ttf --font-family Brand --centre-y 1170 --size 96
   ```

   It prints the element that mounts the scene; put it in `index.html` above
   every other scene. Colours, group size and position come from the brand
   kit (`--active`, `--base`, `--stroke`, `--max-words`, `--centre-y`,
   `--centre-x`, `--fit`). `--style frame` writes the `frame-captions` of
   the catalogue instead: the sentence builds word by word with a selection
   frame on the spoken word; give it `--max-words 4` and a smaller `--size`.
8. **Durations.** The root's duration, each scene's `data-duration` and the
   `tl.set("#root", {}, <end>)` line of each timeline agree with the brief.

## Check

Run the engine's check (`references/hyperframes.md`, "Commands"), with the
safe area of the brand kit's platform, and read every finding:

| Finding | Meaning | Do |
| --- | --- | --- |
| an error | the film is broken | fix it |
| a failure of `video-layout.py check` | two elements overlap, something crowds a mark or a subject, or a mark is above the clear band | move the element to its lane; a subject the brief stands on a panel names it in `stands_on`; never edit the layout file to pass |
| `outside_safe_zone` | text or the product sits where the platform draws its interface | move it inside; text that is decoration on purpose is marked `data-layout-allow-safe-zone` and named in the report |
| `content_overlap`, `container_overflow` | two things collide, or text runs out of its box | fix the geometry or the timing |
| `first_frame_empty` | frame 0 is the thumbnail and it shows nothing | put the hook's picture or headline on screen at 0 s |
| `text_below_floor` | text under 28 px | enlarge it or cut it |
| `line_unread` | a line leaves before it can be read | hold it longer, or cut words |
| `timeline_track_too_dense` on the captions scene | one timed element per caption group | expected for captions; report it as accepted |

The engine's check looks at a few moments of the film. A film with a scene
drawn in a `<canvas>` is also drawn whole, frame by frame, before it is
rendered:

```text
node "${CLAUDE_PLUGIN_ROOT}/scripts/video-frames.cjs" <film>/project
```

It opens the film in the engine's browser and exits 1 naming each frame whose
drawing stopped at an error (a negative radius, for example) or was given a
value that is not a number, which the canvas drops in silence. Measured: a
31 s film had nine such frames, each missing part of its picture, and passed
the engine's check and the delivery check. Fix the
scene's arithmetic, never by catching the error: a caught error leaves the
frame just as unfinished, and is reported too. Exit 2 means the film was not
checked; the reason is printed, and it is not a pass. A film is not rendered
until this exits 0, and it is run again after every change to a canvas scene.

It also names each text drawn over another on the same canvas, with its
frames: a phrase that enters before the last one has left. Let the old phrase
leave first, or start the new one later; the word still lands on its time.
Measured: in 6 of 10 finished films that write on a canvas, a change of
phrase put two lines on top of each other for one to three frames, and each
had passed its review. Texts on two canvases, or of the page, are not
compared: look at those changes yourself. Texts that overlap because
the brief asks for it go on a canvas of their own that carries
`data-allow-text-overlap`, and the report names them.

Then take snapshots at the middle of every beat and **look at them**: the
check measures boxes, not whether a card covers the face or a caption sits on
the app's button. A problem you can see and the check did not report is still
a problem. Look for these on every sheet, and name in the report the
beats you looked at:

- a subject smaller than the house sizes (the phone, a mascot, the
  headline);
- a third of the frame left to the bare backdrop;
- a mascot or a person with anything over it: a panel on the ears, a
  caption on the feet, a card on a hand, a piece of confetti across the eyes;
- a small ornament of the backdrop (a star, a flake, a petal) between the
  letters of a title or a caption, where it reads as dirt on the type
  (`references/house-style.md`, "Backdrop");
- a panel, a title or a tilted box touching the brand mark or the progress
  bar;
- the brand mark missing from a film whose brand kit turns it on;
- a character whose pose or expression contradicts the word being said at
  that moment (a blink on the word "awake");
- a box that rests tilted when the brief did not ask for a tilt.

A snapshot in the middle of a beat misses what happens while something
enters: take one more inside every entrance that tilts or slides past
another element.

An object the scene draws in code (the prop that carries the idea, a machine,
a vehicle, a fruit) is also looked at enlarged, on the film and on the cover:
`/bymax-video:generate`, `references/picture-audit.md`, "An object the film
draws". A sheet hides an open outline or a sharp corner that a viewer sees on
a phone held close.

## Render and deliver

For each film apply `/bymax-video:script`, `references/retention.md` to the cut.
Include the visual plan, recorded decisions and combined check in delivery
even when invoked directly. Trace reused shots from the timeline.

`references/delivery.md` holds the steps: render, join the mix without
re-encoding, run the delivery check with a frame sheet, read the sheet, and
write the file to `.claude/video/<slug>-<format>.mp4`. The cover the brief
names is written beside it as `.claude/video/<slug>-cover.jpg`
(`references/house-style.md`, "Cover"), and looked at before it is reported.
The film is then added to `.claude/video/films.json` with its wash, accent
and backdrop, so the next film does not repeat them.

A machine shared with other heavy work renders slowly and starves the other
work: when the project documents a lock or a queue for heavy jobs, honour it
before rendering.

## Report

The delivered file and its measured numbers; every engine warning left, each
with the reason it was accepted; the beats you looked at; what you did not
verify (how the audio sounds, whether each caption matches its word by ear);
and the one-line command that re-renders the film after an edit.
