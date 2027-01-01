# Auditing a picture before it is used

Every image and clip this skill makes or prepares is looked at closely before
it enters a film: generated images, generated clips, cut-outs, upscaled or
edited footage. A frame sheet shrinks each frame,
which hides exactly the defects a viewer notices at full size. The audit is
therefore done on magnified crops, on neighbouring frames, and over
backdrops that contrast with the subject.

## How to look

A clip, whole and close:

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-check.py" <clip> --sheet <film>/material/<name>-sheet.jpg --closeups <film>/material/<name>-closeups --closeup-every 1.5 --json
```

The sheet shows the clip's course. Each close-up shows half the frame at full
size beside the same half one frame later; read every one. For a clip of a few
seconds, `--closeup-every 1` or less.

An image, or one region of a frame, magnified three times:

```text
ffmpeg -v error -y -i <image> -vf "crop=<w>:<h>:<x>:<y>,scale=iw*3:-1:flags=neighbor" <film>/material/<name>-<region>.png
```

Crop the hands, the feet, the face and any text, one file each.

A cut-out has its own command (`references/cutout.md`, "The audit").

## An object the film draws

A prop drawn in code gets no audit from a generator's side, and a snapshot of
the whole frame makes it small. For each object the viewer is meant to look at,
render the frame where it is largest, the frames where it opens, breaks or
changes hands, and the cover, and magnify it with the command above, whole and
then by its joints. Read every crop for:

- an outline that is open, doubled or changes weight where two shapes meet;
- a sharp corner or a flat side on a curve that should be round;
- a sliver of another colour along an edge or in a fold;
- a part that ends in the air, or shows through the part in front of it;
- a line of another weight than the character's beside it.

Fix the drawing and look at the same crops again. Measured: a giant fruit had a
hard corner and a stray line in its fold through every check of its film, and
both were found on the enlarged cover.

## A brand character against its own drawing

A character the brand already has is not redesigned by a film. A generator
redraws it in every still and drifts again in every clip, and a clean
picture passes the rest of this audit while it is no longer the brand's
character. Compare it with the original artwork (`mascot.originals` in the
brand kit) twice: the still, before a clip is made from it, and the clip,
before it enters the film.

1. Put the original and the candidate side by side at the same height, on
   the same background, large enough to see the line work. For a clip use
   the first, the middle and the last frame, and any frame where it turns.
2. Go through what identifies it, one item at a time: the outline (present
   or not, its colour and weight, closed all the way round), the colours of
   each part, the proportions of head and body, the markings, the clothes
   and accessories, the way shadow is drawn.
3. Write one line per item: same, or what changed.

Pose, expression and a prop the scene needs may change. Any other difference
is a defect, however good the picture looks, and is described under "What a
defect means". A style chosen for the film (a scene drawn without outlines,
a softer palette) applies to the scene, not to the character, unless the
user says in this film that the character changes too. Measured: a cat
generated without the dark outline of the app's own drawing passed every
other check and reached the delivered film, because nothing had put the two
side by side.

## Numbered review for animated mascots and enlargements

Use this before placing a source clip and again on the final export. Keep the
ordinary sheet and close-ups too. Extract every used frame of an animated
mascot, including the first and last partial stride. List each timeline use
separately. Include transitions, retiming, mirrors, overlays, both sides of a
split and the loop back. Compare the plan with the edit list for omitted uses.
For keyed footage also check composites over both backdrops as in `cutout.md`.

Create a JSON plan in the film folder. This example shows two uses of the
same take. Each `source` identifies the original and, for a reuse, its source
range. `frames` are inclusive zero-based decoded indices in the file being
checked. `context` adds neighbouring frames on either end (default one).
Use the whole frame or a single `region` in displayed pixels [x,y,width,height]
with an optional pixel `margin`. Include the entire moving silhouette, even
when it crosses the middle. Add tighter regions for details as needed.

```json
{"shots":[
  {"source":"run.mov 0–47","frames":[0,47],"region":[90,320,890,1300],"margin":16},
  {"source":"run.mov 0–47","frames":[240,287],"context":2,"crop":[720,1280],"display":[1080,1920]}
]}
```

For zooms or reframing include `crop` (native pixels still visible at the
tightest crop after rotation and all transforms, before any upscale) and
`display` (destination tile width and height). The larger scale ratio flags
enlargement. Compare motion, hair, face, hands, edges and background at
delivery size against the original. Try less zoom or a better source first.
Compare a local upscale for ringing, invented detail and flicker before use.
Record the limit and choice in `quality` on every enlarged occurrence.

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-check.py" <clip> --visual-only --visual-plan <plan.json> --evidence <new-folder> --prepare-visual
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-check.py" <clip> --visual-only --visual-plan <plan.json> --evidence <same-folder>
```

Between commands, open the numbered PNGs in order at actual size. Compare
matching phases across strides, even if the two sides run at different speeds.
Trace each shoulder through elbow and hand. In a normal run the advancing
arm pairs with the opposite leg. During a gesture such as reading a watch the
arm can stay forward. Check the back for an extra elbow and the far wrist
before painting anything on the near wrist. One watch stays on the same
anatomical side, face up when appropriate. An occluded strap may disappear
but must return with the exposed wrist. Compare head, feet, shadows and the
entry and exit of each gesture. Colour matches are leads requiring inspection.

Preparation only writes evidence. In `review.json` edit only the entries in
`reviews`. Leave `folder` intact. For each use give `notes` with frame numbers
and observations, then set `decision` to `pass`, `fail`, or `accepted` for a
specific defect the user expressly accepted (record that in `user_approval`).
Leave unseen material `pending`. The command checks coverage of declared
ranges and recorded decisions. It cannot judge anatomy or infer missing
scenes. Missing images, a changed plan or changed video invalidate the review.
After a repair, use a fresh folder and recheck all uses, then compare timing,
audio and unaffected regions with the previous cut.

## The frames between two poses

A clip whose first and last frames match the drawing can leave it in
between. Read every frame of three moments on their own: a blink (a
half-closed eye the brand never drew), a hand that opens or lands (fingers
on a character with round hands), and a fast change of pose (smears of a
stronger colour). Leave those frames out and join the good ones: the lid
snaps shut, and dust, a squash or a cut covers the change of pose. That is
free; another take is a spend and can bring the same frames back.

A patch of colour can also leave its place: a piece of the belly's colour on
the thigh, a stripe of the shoe on the ground, for a few frames of a stride.
Each of those frames looks like a drawing of the character, so the comparison
with the original passes. Read the numbered frames once more for the markings
alone: take each colour that belongs to one part (the belly, the inside of an
ear, a stripe, a strap) and follow it frame by frame. It may turn, shrink or
hide behind a limb. It may not appear on another part, split in two, or change
side. Repair it in the cut-out, on the frames that have it: paint the stray
patch and its soft edge with the colour right around it, leave the outline
alone, and read those frames again enlarged. Measured: a run loop had a piece
of the belly on the thigh in 7 of its 20 frames and passed the comparison with
the original; the repair cost nothing.

A clip also shifts the character's flat colours by a few points. Fit them
back to the approved still on the first frame, where the two line up, and
apply the same correction to the whole clip.

## What to look for

| Where | Defect | Typical of |
| --- | --- | --- |
| hands | a wrong number of fingers, fingers fused or bent the wrong way, a hand that changes shape between two frames | generated images and clips |
| hands and arms of a cut-out | background kept between the fingers or inside a bent arm; finger tips cut off | cut-outs |
| feet | a foot that slides on the ground, melts into it or changes side; haze or a kept shadow under a cut-out foot | generated clips, cut-outs |
| the outline of a subject | a fringe of another colour, a hard jagged edge, an edge that shimmers between two frames | cut-outs, keyed footage |
| the face | eyes that do not match, teeth as one band, a face that drifts into another between frames | generated clips |
| hair, fur | a solid helmet, or strands that boil | cut-outs, generated clips |
| text and logos inside the picture | letters that are not letters, a brand's mark redrawn wrong | generated images and clips |
| the product or the app's screen | a screen the generator invented instead of the real one | generated images and clips |
| the markings of a character | a patch of one part's colour on another part, or one that changes side between frames | generated clips |
| a character the brand already has | an outline, a colour, a proportion or an accessory that differs from the original drawing | generated images and clips |
| the first and the last frames of a clip | a pose that jumps, a fade the generator added, a logo or watermark | generated clips |
| the whole frame across the close-ups | flicker, a texture that crawls, an object that appears or vanishes | generated clips, upscaled footage |
| the flat background of footage to be keyed | a gradient, a shadow of the subject, colour spilled on the subject's edge | footage made for a key |
| the framing | the subject cut by an edge it must not be cut by, a subject too small for the house sizes | everything |

## What a defect means

- A defect in a paid result is described to the user with the crop that
  shows it and a recommendation: accept it, hide it (a tighter crop, a
  shorter stretch, a graphic over it), or generate again. Generating again is
  a second spend and goes through the gate.
- A defect in a free local result is fixed before going on, by the route its
  own reference names.
- A picture with a known defect goes into a film only when the user accepted
  that defect by name, and the report repeats it.
- "Looked at the sheet" is not an audit. The report says which crops and
  close-ups were read and what each showed.
