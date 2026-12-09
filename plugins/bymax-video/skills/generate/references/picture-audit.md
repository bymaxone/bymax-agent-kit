# Auditing a picture before it is used

Every image and clip this skill makes or prepares is looked at closely before
it enters a film: generated images, generated clips, cut-outs, upscaled or
edited footage. A frame sheet shrinks each frame to a quarter of its width,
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
