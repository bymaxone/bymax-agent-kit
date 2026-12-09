# Captions and type

### word-captions

- **Shows:** two words at a time, the spoken one lit in the accent colour.
- **Build:** `video-captions.py` writes the whole scene from the word
  timings (`/bymax-video:compose`). Never typed by hand.
- **Needs:** local. Word timings need the local speech model.
- **Watch:** a brand name the model mishears is fixed in the spellings table,
  not in the scene. Captions stop where the end card starts.

### kinetic-title

- **Shows:** a headline of two to five words that lands word by word on the
  beat, large, with a dark outline, sometimes one word in the accent colour.
- **Build:** one element per word, each a `fromTo` from a scale of about 1.4
  and zero opacity to rest with a short overshoot, started on that word's
  time. An outline is `-webkit-text-stroke` with `paint-order: stroke fill`.
- **Needs:** local.
- **Watch:** centre the line with a full-width box and `text-align`, not an
  offset. More than five words is a sentence: use captions.

### stamp

- **Shows:** a rotated label ("WRONG", "DONE") that slams onto a card or the
  picture.
- **Build:** a bordered box rotated a few degrees, scaled from about 2.4 to 1
  in 0.18 s with `power4.in`, then a two-frame shake of its parent.
- **Needs:** local.
- **Watch:** rotate with GSAP, not CSS, when the same element is scaled by
  the timeline.

### strike-through

- **Shows:** a phrase is crossed out by a line drawn across it, then the
  replacement appears.
- **Build:** a line element over the text whose width is tweened from 0;
  then the old text dims and the new text slides in.
- **Needs:** local.
- **Start from:** `strikethrough-replace`.

### title-zoom

- **Shows:** the camera pushes into a word until one letter fills the frame
  and becomes the next scene's background.
- **Build:** scale the title's wrapper around a `transform-origin` set on the
  chosen letter, up to about 40×, while the next scene fades in under it.
- **Needs:** local.
- **Watch:** type scaled that far must be vector text, never an image.

### typed-text

- **Shows:** a line that types itself with a caret, as in a prompt box or a
  search field.
- **Build:** reveal the text by characters with a stepped tween on a
  clip-path or on the text content, the caret a thin box that follows the
  frontier. Cadence is written, not random: chunks of two to four characters.
- **Needs:** local.
- **Start from:** `typed-prompt`, `code-typing`.

### side-list

- **Shows:** a list at one side of the frame, the current item lit while the
  main picture shows it.
- **Build:** a column of rows; a highlight box whose `y` is tweened from row
  to row on each beat, and the row's colour set at the same times.
- **Needs:** local.
- **Watch:** keep the list inside the clear band's width; ten rows at most
  are readable at 28 px or more.

### text-behind-subject

- **Shows:** large text that sits behind the person and in front of their
  background.
- **Build:** three layers: the original footage, the text, and a cut-out of
  the person from the same footage on top, frame-aligned. The cut-out is a
  WebM with alpha playing with the same start as the footage.
- **Needs:** matte.
- **Start from:** `caption-parallax-layers`.
- **Watch:** the cut-out and the footage must come from the same file at the
  same frame rate, or the edge swims. Hair and fast hands are where a matte
  fails: check a snapshot on those frames.
