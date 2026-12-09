# Data and explainers

Every number shown is a number the script states and the user supplied. An
explainer never invents a figure, a price, a statistic or a place.

### counter

- **Shows:** a number that counts up to its value and lands with a small
  bounce, with its unit beside it.
- **Build:** tween a plain object's value and write it into the element in
  `onUpdate`, formatted for the language (thousands separator, currency);
  or a column of digits that rolls.
- **Needs:** local.
- **Start from:** `count-up`, `number-wheel`.
- **Watch:** use tabular figures or a fixed width, or the number jitters as
  digits change. The count ends on the word that says the number.

### gauge

- **Shows:** a dial or a ring that fills to a level, with the value in the
  middle.
- **Build:** an SVG arc whose `stroke-dashoffset` is tweened, or a conic
  gradient with an animated angle, in step with a `counter`.
- **Needs:** local.
- **Start from:** `mk-usage-arc`, `conic-progress-ring`.

### receipt

- **Shows:** a paper receipt that prints line by line and ends on a total.
- **Build:** a narrow monospaced card revealed downward by a clip, each line
  appearing on its word; the total is a `counter`.
- **Needs:** local.

### audio-meter

- **Shows:** bars or a level meter that move with the sound.
- **Build:** bars whose heights are tweened between values. For bars that
  must match the real audio, read the levels from the mix with ffmpeg (one
  value per frame) and feed them as data; otherwise a seeded pattern.
- **Needs:** local.
- **Start from:** `waveform`.

### edit-timeline

- **Shows:** an editing timeline: tracks, clips, a waveform, a playhead that
  moves, cut marks that appear.
- **Build:** tracks as rows of coloured blocks, the waveform an SVG path
  built from the mix's real peaks, the playhead a line whose `x` follows the
  film's time, cut marks placed at the edit's real cut times.
- **Needs:** local.

### map-route

- **Shows:** a map with a route drawn from one place to another and a pin
  that lands.
- **Build:** an SVG path drawn by `stroke-dashoffset`, a marker travelling
  along it, a pin with a pop.
- **Needs:** choice. A stylised map drawn for the film (shapes, a few
  labels) is local. Real map imagery needs a source the user may use, with
  its attribution on screen where the licence asks for it.
- **Start from:** `nyc-paris-flight`, `us-map-flow`.
- **Watch:** never a screenshot of a maps product.

### isometric-plan

- **Shows:** a floor plan or a stack of layers seen from above at an angle,
  the parts lifting apart with a label each.
- **Build:** flat plates in a 3D container rotated to an isometric angle,
  separated along one axis by the timeline, each with a `callout-labels`
  line.
- **Needs:** choice. Simple plates and outlines are local. A detailed
  illustrated plan is a supplied or generated image used as the plate's
  texture.
- **Start from:** `exploded-stack`.

### callout-labels

- **Shows:** labels with thin leader lines pointing at parts of a picture
  (a body, a device, a diagram), appearing as each part is named.
- **Build:** the picture, then for each part a dot, a line drawn from it and
  a label, entering on that part's word.
- **Needs:** choice. Over the user's own picture it is local. A picture that
  does not exist is generated or drawn as SVG.
- **Watch:** read each dot's position from the picture, in its coordinates.
  An anatomical or technical picture is checked by the user for accuracy:
  a generated diagram can be wrong in ways you cannot see.

### before-after

- **Shows:** two states side by side, or one wiping over the other behind a
  moving divider.
- **Build:** two layers, the upper one clipped by a width that the timeline
  moves, with a divider line and two small labels.
- **Needs:** local.
- **Start from:** `before-after-wipe`.

### info-cards

- **Shows:** small cards with one fact each: a calendar with days marked, a
  budget with rows, a checklist ticking.
- **Build:** glass cards (`texture.md`) with their content animated in
  place: days filling in order, rows revealing, ticks drawing.
- **Needs:** local.

### gears

- **Shows:** interlocking gears turning, to say "automatic" or "working".
- **Build:** SVG gears rotated by the timeline at speeds in the inverse
  ratio of their tooth counts, alternate directions.
- **Needs:** local.

### storyboard-cards

- **Shows:** a row or a fan of storyboard frames, each lighting up in turn.
- **Build:** cards holding snapshots of the film's own scenes, dealt in with
  a stagger, the current one raised and bordered.
- **Needs:** local.

### script-page

- **Shows:** a page of script with lines being written or highlighted.
- **Build:** a paper-coloured card in a monospaced face, lines revealed as
  `typed-text`, a marker sweep behind the current line.
- **Needs:** local.
- **Start from:** `notes-typing`.

### logo-3d

- **Shows:** the logo turning in space, or its letters extruded and lit.
- **Build:** the logo image on a plane rotated around the vertical axis with
  perspective, a second darker copy offset behind it for thickness; or
  extruded letters when the logo is type.
- **Needs:** local, and the logo file.
- **Start from:** `extruded-logo`, `logo-outro`.
- **Watch:** only the brand's own logo. A flat image seen edge-on vanishes
  at 90°: swing it between about −35° and 35° instead of a full turn.

### sound-ring

- **Shows:** a band of sound bars that circles the person, pulsing, in
  front of the chest and behind the back.
- **Build:** the mechanism of `text-orbit` (`type.md`) with bars for
  glyphs: two copies of each bar, one under the cut-out and one over it,
  shown by the sign of `cos(angle)`; the height of each bar pulses with a
  written wave, or follows the film's real audio levels read with ffmpeg.
- **Needs:** choice. In front of the person only, it is local; passing
  behind needs a matte, and a track file when the person moves.
- **Template:** `starter/effects/neon-sound.html` of `/bymax-video:compose`.
