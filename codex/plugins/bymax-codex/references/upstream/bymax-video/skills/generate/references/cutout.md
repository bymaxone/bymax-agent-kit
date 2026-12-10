# Cutting a subject out of footage

A person, an animal or an object lifted off its background on every frame, as
a WebM with an alpha channel that a scene plays over anything. This page holds
the route, the commands, the audit that decides whether the result may be
used, and what each route cannot do.

## Routes

| Route | Cost and privacy | When |
| --- | --- | --- |
| `video-cutout.py person` (macOS) | free, nothing installed, nothing uploaded; five to six times the footage's length on an Apple-silicon Mac at 1080×1920 | the default on a Mac |
| the render engine's local model (`/bymax-video:compose`, `references/hyperframes.md`) | free and private, with a one-time model download the user approves | a machine that is not a Mac |
| a provider's background removal (`references/runway.md`) | paid, uploads the footage, goes through the gate | the two above failed the audit, or the user asks for it |
| `video-cutout.py key` | free | footage shot or generated on a flat keyable colour: always the cleanest, so prefer it when the footage can still be made that way |

A matting model the user would have to install (a Python package, model
weights) is offered, never installed unasked: say its name, its source, its
size and its licence, and note that a model licensed for non-commercial use
cannot make a film that sells something.

Whatever the route, the result passes the audit below before it enters a
scene. A provider's cut-out is audited exactly like a local one.

## The local cut-out

The footage is upright and has a constant frame rate; re-encode it first when
it does not (`ffmpeg -i in.mov -vf fps=30 -c:v libx264 -crf 16 -an take.mp4`).

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-cutout.py" track <film>/material/take.mp4 --out <film>/material/take-track.json
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-cutout.py" person <film>/material/take.mp4 --out <film>/project/assets/person.webm
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-cutout.py" audit <film>/material/take.mp4 <film>/project/assets/person.webm --track <film>/material/take-track.json --out <film>/material/cutout-audit
```

`person` fuses three sources, because each fails alone: the system's subject
model draws a steady shape but fills the gaps between fingers; its person
model draws detail but leaves haze around a moving foot and its shadow; and
colour, read against the background beside each pixel, settles what the two
disagree on. Around each hand colour decides every pixel, which is what opens
the gaps between fingers; a finger blurred by its own movement is drawn as the
share of body its colour holds, in the body's colour, and not as a hard edge
with the old background on it. A patch of the background's colour that an arm
closes in, such as the sky inside a bent elbow, is opened even when both
models fill it. The pixels along the outline take the colour of the body
beside them, so the old background leaves no fringe.

| Option | Use |
| --- | --- |
| `--subject any` | an object, an animal, a product: keeps whatever stands out in the frame instead of the people |
| `--hands whole` | the hand holds something that has the background's colour (a white cup against a white wall), and colour would carve it |

The last line it prints says how many frames came `from one model alone`
(a coarser cut-out on those frames) and how many are `blank` (no subject
found). Either number above zero is a reason to read those frames in the
audit sheets.

## The audit

`audit` measures three defects and writes the sheets that show the rest. It
exits 1 when a number fails or a sheet could not be written.

| Row | What it is | Limit |
| --- | --- | --- |
| haze away from the body | half-transparent pixels that touch no solid pixel: a smear around a foot, a shadow kept by mistake | 6% of the body in the worst frame |
| change between two frames | how much that haze changes from one frame to the next: the flicker the eye catches | 3% of the body |
| old background inside the cut-out | solid pixels that have the colour of the background beside them and not of the body: a rim of the old scene, a filled gap | 0.4% of the body in the worst frame |

A failed number is never loosened. Cut again another way.

The numbers pass a cut-out that still has a small defect: a filled gap
between two fingers is a few dozen pixels, far below any limit that a clean
cut-out also passes. So the sheets are read, every one, every time:
`audit-head.jpg`, `audit-hands.jpg`, `audit-feet.jpg`. Each row is one moment:
the footage, the cut-out over a saturated blue, the cut-out over near-white,
magnified. Without `--track` the sheets show fixed thirds of the frame, which
miss a hand that moves; pass the track file. A moment the track lost a part
in, or one hand or foot of the two, also shows that part's fixed third.

With `--track` the audit also writes `audit-hands-all-1.jpg` and on: every
hand the track holds, at moments spread evenly over the whole clip, each
cell the footage beside the cut-out over the blue. A hand is wrong for a
frame or two and right in the rest, which the few rows of `audit-hands.jpg`
miss, so these sheets are read in full. The report names each one with the
seconds it covers, which is where to look in the footage. They are written
together or not at all: a cell that could not be cut leaves the audit
incomplete. Without a track the report says the hands were shown at a few
moments only.

Read each row against the footage beside it:

| Look at | The defect | What it looks like on the sheet |
| --- | --- | --- |
| between the fingers, inside a bent arm, between the legs | old background kept | a patch that has the footage's colour instead of the blue |
| finger tips, thumb, toes, a shoe's tip, ears, the nose | a part cut off | the outline is rounder or shorter than in the footage |
| feet and the ground under them | haze, or the contact shadow kept | a grey veil over the blue, a dark patch under the shoe |
| the whole outline, on both backdrops | a fringe of the old background | a line of the footage's colour, light on the blue or dark on the white |
| socks, cuffs, white clothing, anything pale | the body carved | blue showing inside the body where the footage shows cloth |
| hair, a beard, fur | strands lost or a hard helmet edge | a smooth blob where the footage shows texture |
| the same part across rows | a part that comes and goes | present in one row, absent in the next |

Then what to do:

| Found | Do |
| --- | --- |
| background between fingers with `--hands whole` | cut again without it |
| a held object carved | cut again with `--hands whole` |
| the body carved where it has the background's colour | the footage cannot be separated by colour there: use another route, or reframe the scene so that part is off screen or behind a graphic |
| haze or flicker at the feet | another route; or crop the scene above the feet |
| a fringe | another route; a scribble outline or a sticker border drawn over the edge hides a thin one, and the report says so |
| parts cut off | another route |

A cut-out with a defect the user can see is not put into a film on the hope
that it goes unnoticed. When no route passes, say which defect remains, show
the sheet, and offer the choices: reshoot or regenerate on a keyable colour,
a paid route, or a scene that does not need the cut-out.

## What a cut-out does not carry

- **The shadow.** A contact shadow belongs to the old ground and goes with
  it. A scene that needs one draws its own, under the tracked feet.
- **The light.** A runner lit by a low sun stays lit that way on a studio
  backdrop. Grade the cut-out to the new scene, or choose a scene the light
  suits.
- **Sound.** The WebM has no audio stream.

## Tracking

`track` samples the footage ten times a second (`--fps`) and writes, for each
sample, the body's joints, the face box and the index fingertips, as
fractions of the frame from the top left. Graphics that follow the body
(a skeleton, a tag pinned to a hand, a ring around the neck, brackets on the
face) read it; so does `audit`.

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-cutout.py" track <film>/material/take.mp4 --out <film>/material/take-track.json --scene 1080x1920
```

`--scene` also prints the compact form the effect templates embed on their
`// TRACK:` line: pixel positions per sample, a lost joint keeping its last
place. Its first line says in how many samples a body was found; a body found
in few of them is footage the graphics cannot follow.
