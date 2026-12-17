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

- **Local scene:** `edit-timeline` in the compose skill’s `references/motion.md`. The compiled version is a schematic three-clip timeline. Use measured peaks and cut positions for an actual edit.

- **Shows:** an editing timeline: tracks, clips, a waveform, a playhead that
  moves, cut marks that appear.
- **Build:** tracks as rows of coloured blocks, the waveform an SVG path
  built from the mix's real peaks, the playhead a line whose `x` follows the
  film's time, cut marks placed at the edit's real cut times.
- **Needs:** local.

### map-route

- **Local scene:** `map-route` in the compose skill’s `references/motion.md`. Pass the actual path points and a licensed map plate for a real location.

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

- **Local scene:** `isometric-plan` in the compose skill’s `references/motion.md`. The built-in layout is an illustrative four-room plan. Use the recipe below for a specific property.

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

- **Local scene:** `callout-labels` in the compose skill’s `references/motion.md`. The compiled version accepts a still or a transparent overlay and normalised points.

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

### radar-sweep

- **Shows:** a radar whose sweep turns, lighting blips as it passes; a
  card rises on the blip that was being looked for.
- **Build:** rings and a cross in SVG; the sweep is a conic gradient
  rotated at a constant rate, and each blip lights at the time the sweep
  reaches its angle; the found card scales up over the last blip.
- **Needs:** local.
- **Template:** `starter/effects/scan.html` of `/bymax-video:compose`.
- **Watch:** a blip's position and its time are one fact: move both. It
  says "searching", so it belongs to a beat about looking for something.

### grid-scan

- **Shows:** a dashed grid drawn over a picture or a card while a bright
  line passes down it, and labels that name the parts found.
- **Build:** dashed SVG lines revealed with a clip, a line tweened from
  top to bottom, labels entering one after another at its edge.
- **Needs:** local.
- **Template:** `starter/effects/scan.html` of `/bymax-video:compose`.
- **Watch:** the labels are the parts the film really names. Over a
  person's face it reads as surveillance: use a card or a product.

### roster-grid

- **Shows:** a grid of small pills, each a badge and a name, popping in in
  reading order, with a total that counts up under it.
- **Build:** absolutely placed pills entering with a stagger; a `counter`
  that ends on the number of pills.
- **Needs:** local.
- **Template:** `starter/effects/roster.html` of `/bymax-video:compose`.
- **Watch:** twelve to fifteen pills are the most that read at 34 px. The
  total and the pills are one fact.

### loading-bar

- **Shows:** a labelled bar that fills while its percentage counts, and a
  chip that confirms the end.
- **Build:** a rail with a fill scaled from the left, and a `counter`
  driven by a tween of the same length and ease.
- **Needs:** local.
- **Template:** `starter/effects/roster.html` of `/bymax-video:compose`.
- **Watch:** it shows something of the story being installed or made.
  The film's own progress is `progress-bar`.

### template-slot

- **Shows:** someone else's film on one side, an arrow, and an empty
  dashed slot on the other; the outline crosses over and the slot takes
  new content.
- **Build:** a source card, an arrow drawn by its dash offset, a dashed
  SVG rectangle; a bright outline the size of the card travels to the
  slot, the source dims, and a new card scales into the slot.
- **Needs:** local.
- **Template:** `starter/effects/mould.html` of `/bymax-video:compose`.
- **Watch:** the source is a neutral silhouette, never a frame of a real
  creator's video.

### vault

- **Shows:** a safe whose door closes on a tile and whose dial turns: kept
  for later.
- **Build:** a box and a door in a stage with `perspective`; the door
  swings on its left edge, the stage shakes for a few frames, the dial
  rotates.
- **Needs:** local.
- **Template:** `starter/effects/mould.html` of `/bymax-video:compose`.

### offer-stack

- **Shows:** what the buyer gets, row by row with a value each, then the
  sum struck through and the price asked.
- **Build:** rows that slide in with a stagger; the sum fades in, a line
  is drawn through it, and the price pops beside it.
- **Needs:** local, and the offer as it is sold.
- **Template:** `starter/effects/offer.html` of `/bymax-video:compose`.
- **Watch:** every value and the price are lines of the script's claims
  list. A value nobody ever charged is not shown as a price.

### guarantee-badge

- **Shows:** a seal that lands with a tick, and the terms beside it.
- **Build:** an SVG seal scaled down from large with a hard ease, its
  dashed ring turning slowly, a tick drawn by its dash offset; the terms
  fade in beside it and hold long enough to be read.
- **Needs:** local, and the guarantee's written terms.
- **Template:** `starter/effects/offer.html` of `/bymax-video:compose`.
- **Watch:** the words on screen are the terms as written, not a slogan.

### map-locator

- **Shows:** a place found on a map: the streets draw in, the camera comes
  down on one point, the place's name arrives in large letters, a pin
  drops and rings spread from it, corners close on it and a card names the
  exact spot.
- **Build:** streets as SVG paths with `pathLength="1"`, drawn by
  `stroke-dashoffset`, main roads first; the whole map in one box scaled
  about the pin for the length of the scene; the pin falls with an
  accelerating ease and squashes once; three rings scale out and fade; four
  corner marks scale in from large to their place.
- **Needs:** choice. A map drawn for the film (a river, a ring road, a
  grid that suggests the place) is local. Real map imagery needs a source
  the user may use, with its credit on screen where the licence asks.
- **Template:** `starter/effects/locator.html` of `/bymax-video:compose`.
- **Watch:** never a screenshot of a maps product. Coordinates on screen
  are the place's real ones. The pin sits at the centre of the map box, or
  the camera move drifts off it.

### flow-steps

- **Shows:** a process as three or four numbered discs in a row, each
  with one word under it, joined by lines that draw from one to the next.
- **Build:** a disc pops, the line to the next one draws by
  `stroke-dashoffset`, the next disc pops as the line arrives.
- **Needs:** local.
- **Template:** `starter/effects/explain.html` of `/bymax-video:compose`.
- **Watch:** one word a step, four steps at most across a vertical frame.
  The order on screen is the order spoken.

### bar-chart

- **Shows:** a few bars rising from a base line in order, each with its
  number landing as the bar stops, the last or the largest in the accent
  colour, and the source under the chart.
- **Build:** each bar is laid out at its final height and opened by
  `scaleY` from its foot, with a short stagger; the numbers fade in on the
  same stagger a moment later.
- **Needs:** local, and numbers with a source (`/bymax-video:script`,
  `references/claims.md`).
- **Template:** `starter/effects/explain.html` of `/bymax-video:compose`.
- **Watch:** a bar's height is its value on one scale that starts at zero:
  set the heights from the numbers, never by eye. Five bars at most. The
  source line stays as long as the chart does.

### hanging-tag

- **Shows:** a price tag or a sign dropping into frame on two strings and
  swinging to rest.
- **Build:** the strings and the tag are one element that turns about the
  top centre: it tilts as it falls in, then swings through smaller and
  slower turns (about 14, 9, 5, 3 and 1 degrees) to zero. The figure on
  the tag pops as the first swing turns back.
- **Needs:** local.
- **Template:** `starter/effects/promo.html` of `/bymax-video:compose`.
- **Watch:** the offer on it is real, with its end date on the tag
  (`/bymax-video:script`, `references/claims.md`). It hangs from the top
  edge, so its words must still fall inside the clear band.

### recap-grid

- **Shows:** the parts of the film as numbered tiles, each a still of its
  part with a one-word name, visited one by one by a frame; the last tile
  then opens into the film itself.
- **Build:** tiles pop in with a stagger in the order they were shown; one
  border moves from tile to tile by `x` and `y` on the words; a pane laid
  out at its final size scales up from the last tile's corner while the
  tiles fade.
- **Needs:** local. The stills are frames of the film
  (`video-shots.py`, or one `ffmpeg` frame a part).
- **Template:** `starter/effects/recap.html` of `/bymax-video:compose`.
- **Watch:** four tiles read in a vertical frame, six are the limit. The
  number in the headline is the number of tiles.

### chapter-scrubber

- **Shows:** a rail under a clip with one dot per part and a head that
  crosses it as the clip plays.
- **Build:** the head moves by one linear `x` tween that lasts as long as
  the rail is up; the filled part of the rail is the same tween as
  `scaleX`; each dot sits at its part's start divided by the length.
- **Needs:** local.
- **Template:** `starter/effects/recap.html` of `/bymax-video:compose`.
- **Watch:** it is a drawn rail, never a platform's player. The time
  written under it is the take's real length.

### exploded-layers

- **Shows:** Three illustrated plates separate in perspective and reunite. Label the backdrop, subject and title in that order. Use it to explain how a composition works.
- **Needs:** local.
- **Build:** Use `exploded-layers` in the local scene compiler (`references/motion.md` of the compose skill).

### floor-rise

- **Shows:** An illustrated tower builds one floor at a time. The count follows completed floors. Supply the verified total in floors and the unit in the first label.
- **Needs:** local.
- **Build:** Use `floor-rise` in the local scene compiler (`references/motion.md` of the compose skill).

### growth-curve

- **Shows:** A dot draws a line through evenly spaced normalised values. The first label names the measure. Show the scale and source in the accompanying graphic for real data.
- **Needs:** local.
- **Build:** Use `growth-curve` in the local scene compiler (`references/motion.md` of the compose skill).

### sound-trails

- **Shows:** Three bending ribbons of ticks travel across the frame. Supply normalised samples for texture. The looping ribbons are decorative and do not measure loudness.
- **Needs:** local.
- **Build:** Use `sound-trails` in the local scene compiler (`references/motion.md` of the compose skill).
