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
- **Build:** a bordered box that enters tilted 6 to 8 degrees, scaled from
  about 1.6 to 1 in 0.25 s, shakes for about 0.3 s (the tilt swinging two
  or three degrees and the box a few pixels side to side), then settles
  upright with a short overshoot (`back.out`), aligned with the rest of the
  layout.
- **Needs:** local.
- **Watch:** the box rests at 0 degrees. A box left tilted reads as a
  misplaced element; it stays tilted only when the brief asks for the tilt
  by name, or in a stored scene drawn around a tilted stamp (`press`). Rotate with GSAP, not CSS, when the same element is scaled by
  the timeline. The tilted corners reach further than the upright box: give
  the widest tilt as `rotate` in the layout file so the room to the marks
  and to the subject is measured at that moment.

### strike-through

- **Shows:** a phrase is crossed out by a line drawn across it, then the
  replacement appears.
- **Build:** a line element over the text whose width is tweened from 0;
  then the old text dims and the new text slides in.
- **Needs:** local.
- **Start from:** `strikethrough-replace`.

### title-zoom

- **Local scene:** `title-zoom` in the compose skill’s `references/motion.md`. The compiled version masks a still with the opening word.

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
- **Template:** `starter/effects/text-orbit.html` of `/bymax-video:compose`
  (its last second).
- **Watch:** the cut-out and the footage must come from the same file at the
  same frame rate, or the edge swims. Hair and fast hands are where a matte
  fails: check a snapshot on those frames. Set the text large enough that
  the body covers part of it and leaves the rest readable: a word wholly
  behind the person is lost, and one wholly beside them shows no depth.

### text-orbit

- **Shows:** a band of words that circles the person's body, passing in
  front of the chest and behind the back as it turns.
- **Build:** the band is computed, not a 3D container. For each glyph an
  angle gives `x = centre + sin(angle) × radius`, a small `y` from
  `cos(angle)` for the tilt of the band, and `scaleX = cos(angle)`, which
  narrows the glyph at the sides and mirrors it at the back, as a real band
  would. Every glyph exists twice, in a layer under the cut-out of the
  person and in a layer over it, and only the copy on its side is visible:
  the front copy when `cos(angle)` is positive, the back copy, dimmer,
  otherwise. Characters advance by `+angle` so the front reads left to
  right. The centre follows the body: the midpoint of the neck and hip
  joints from the track file, frame by frame, so the band stays on a person
  who moves.
- **Needs:** choice. Around a product, a card or a logo, or passing only in
  front of the person, it is local. Passing behind a person needs a matte,
  and a track file when the person moves in the frame
  (`/bymax-video:generate`, "A person cut out of footage").
- **Template:** `starter/effects/text-orbit.html` of `/bymax-video:compose`.
- **Watch:** the circumference divided by the number of characters is the
  room each one has: keep it at or above three quarters of the font size,
  or the glyphs pile up at the sides. One short phrase ending in a
  separator reads; a sentence does not. It is a showpiece: one per film.

### depth-words

- **Shows:** small words hanging in the room around the person, at
  different distances, drifting apart as the camera pushes in.
- **Build:** each word gets a place and a depth from a fixed seed; words
  nearer than the person go in a layer over the cut-out, the others under
  it. One slow push moves and scales each word away from the centre in
  proportion to its depth, while the footage scales a few percent.
- **Needs:** choice. Over the footage only, it is local; words that pass
  behind the person need a matte.
- **Template:** `starter/effects/text-orbit.html` of `/bymax-video:compose`.
- **Watch:** they are texture, not text to read: under 28 px they must not
  carry anything the viewer needs. Take the words from the script's own
  vocabulary.

### ransom-letters

- **Shows:** a headline built of cut-out letters, each on its own scrap of
  paper with its own typeface and tilt.
- **Build:** one inline block per letter; paper colour, ink, typeface and
  tilt are drawn from a fixed seed over a short list of each; the tiles
  pop in with a stagger, scaling down onto the page.
- **Needs:** local.
- **Template:** `starter/effects/collage.html` of `/bymax-video:compose`.
- **Watch:** two short lines at most. Typefaces outside the engine's
  bundled list need their files under `assets/fonts/`.

### frame-captions

- **Shows:** the sentence building as it is spoken:
  each word enters on its own time, the words that carry the sentence at
  full weight and the rest lighter, the spoken word inside a thin frame
  with four square handles.
- **Build:** `video-captions.py --style frame` writes the whole scene from
  the word timings (`/bymax-video:compose`). A word is strong when the
  word list marks it `"strong": true`; when no word is marked, the long
  ones are. Never typed by hand.
- **Needs:** local. Word timings need the local speech model.
- **Watch:** it reads as a sentence, so give it three or four words a
  group and a smaller size than `word-captions`, and keep it clear of the
  cards below. Mark the strong words yourself when the film's language has
  long function words. The frame is generic: never the look of a real
  design product.

### beat-label

- **Shows:** a tilted pill at the foot of the band that restates the beat
  in two to four capital words, replaced when the beat changes.
- **Build:** one element per label on the same spot, each popping in with
  a small overshoot and a tilt of a few degrees, and dropping out as the
  next one enters.
- **Needs:** local.
- **Template:** `starter/effects/scan.html` of `/bymax-video:compose`.
- **Watch:** it is not a caption: it says the idea, not the words. One at
  a time, inside the band, and held about half a second plus a third of a
  second per word.

### marquee-band

- **Shows:** one or two rows of very large words crossing the frame without
  stopping, in opposite directions, the second row drawn as an outline.
- **Build:** each row is one line holding its phrase several times, wider
  than the frame for the whole of its travel, moved by one linear `x` tween
  that lasts the scene. Behind a person it sits between the take and the
  cut-out of the same take.
- **Needs:** choice. Over a backdrop, a card or a product it is local.
  Passing behind a person needs a matte.
- **Template:** `starter/effects/promo.html` of `/bymax-video:compose`.
- **Watch:** it is texture, not reading: three words at most, and never the
  only place a fact is stated. A longer scene takes more copies of the
  phrase, never a faster row. Dim it when something else must be read.

### highlighter

- **Shows:** a marker crossing a phrase of a text on screen, line by line,
  at the speed it is read.
- **Build:** one bar per line of the phrase, under the words, with the
  left and the width of the words it marks, each opened by `scaleX` from
  its left edge; the second line starts as the first one ends.
- **Needs:** local.
- **Template:** `starter/effects/press.html` of `/bymax-video:compose`.
- **Watch:** it marks words that are already there and already true. One
  phrase a card. Measure the bars on a snapshot: a bar that runs into the
  next word is seen before anything else.

### headline-rain

- **Shows:** Alternating tilted strips slide across the backdrop behind the subject. Use short original headlines and leave time to read the key one.
- **Needs:** local.
- **Build:** Use `headline-rain` in the local scene compiler (`references/motion.md` of the compose skill).

### magazine-cover

- **Shows:** A masthead, editorial portrait, strap and stamp settle into a printed cover. Give three labels and a subject. Use original branding.
- **Needs:** local.
- **Build:** Use `magazine-cover` in the local scene compiler (`references/motion.md` of the compose skill).
