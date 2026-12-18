# The presenter

Footage of a real person. `/bymax-video:generate` holds the rule on a real
person's likeness; it applies to every entry here.

### jump-cut

- **Shows:** pauses and mistakes removed, the speech running tight.
- **Build:** `/bymax-video:edit`: a cut list from the word timings, approved,
  then cut on word boundaries with short audio fades.
- **Needs:** local.

### punch-in

- **Shows:** the frame jumps or eases closer to the face on the words that
  carry the point.
- **Build:** scale the footage's wrapper by 1.12 to 1.18 around the face,
  cut in on the first word of the line and out at its end.
- **Needs:** local.
- **Watch:** the source must have the pixels: a 480 px wide recording
  punched in on a 1080 px frame goes soft. Say so at intake.

### face-tile

- **Shows:** the presenter in a rounded tile beside the app.
- **Build:** the house style's default layout (`/bymax-video:compose`,
  `references/house-style.md`).
- **Needs:** local.

### split-screen

- **Shows:** the presenter in the lower part of the frame, and above them
  the thing they are explaining, built piece by piece as they speak.
- **Build:** two regions inside the clear band, the presenter cropped to the
  lower one; the upper one is a sequence of explainer scenes
  (`data.md`), each entering on its word.
- **Needs:** local.
- **Watch:** the band is 980 px tall: give the explanation at least half.

### hud-panel

- **Shows:** the presenter's video inside the window of a mock tool: a
  panel with layer rows, a timeline, readouts that change as they speak.
- **Build:** the footage clipped in a bordered panel; rows and readouts are
  ordinary elements whose text and highlight are set on word times; the
  timeline strip is `edit-timeline` (`data.md`).
- **Needs:** local.
- **Watch:** the interface is invented for the brand; never the look or the
  name of a real product.

### background-video

- **Shows:** moving footage behind a title or behind the presenter's tile.
- **Build:** a muted clip as the lowest layer, darkened so text reads.
- **Needs:** choice. The user's own footage is local. Footage that does not
  exist is generated (`/bymax-video:generate`), or licensed by the user.
- **Watch:** never footage taken from someone else's video.

### layered-video

- **Shows:** the person and their background as separate planes that move at
  different speeds, with graphics passing between them.
- **Build:** the cut-out over the original footage, both in a container with
  CSS `perspective`; the planes get different `translateZ` and a small
  shared camera move. The background plate needs the hole behind the person
  hidden: scale it up slightly and keep the move small.
- **Needs:** matte.
- **Start from:** `camera-rig-depth-stack`.

### rack-focus

- **Shows:** focus moves from the background to the person, or back.
- **Build:** blur the background plate while the cut-out sharpens, crossing
  over 0.4 to 0.6 s. Blur values are tweened on small pre-scaled copies, not
  on full-frame video.
- **Needs:** matte. Between two cards or two stills it is local
  (`focus-rack`).
- **Start from:** `rack-focus`, `focus-rack`.

### dolly-zoom

- **Local scene:** `dolly-zoom` in the compose skill’s `references/motion.md`. The compiled version moves the camera over a still with card layers.

- **Shows:** the person stays the same size while the background rushes away
  or closes in.
- **Build:** scale the background plate one way and the cut-out slightly the
  other over one to two seconds.
- **Needs:** matte.
- **Start from:** `camera-dolly-zoom`.
- **Watch:** the plate has a hole where the person was; it shows when the
  plate shrinks. Only scale the plate up.

### orbit

- **Shows:** the camera circles a card, a logo or a stack of screens.
- **Build:** the objects on a ring in a 3D container (`rotateY` plus
  `translateZ`), the ring rotated by the timeline.
- **Needs:** choice. Cards, screens and logos are local. Orbiting a real
  person needs a generated clip, with the rule on likeness.
- **Start from:** `orbit-card`, `carousel-orbit-1`.

### disintegration

- **Local scene:** `disintegration` in the compose skill’s `references/motion.md`. The compiled version disperses a single cut-out frame.

- **Shows:** the person breaks into particles that drift away, or assembles
  from them.
- **Build:** the cut-out drawn to a canvas and split into a grid of cells;
  each cell's offset, rotation and fade is a function of the timeline's
  progress and of a number derived from the cell's index, so every render is
  identical.
- **Needs:** matte.
- **Watch:** a canvas effect is driven from the timeline's `onUpdate`, never
  from `requestAnimationFrame`.

### glass-box

- **Shows:** the footage inside a glass box that turns in space, the title
  standing on its front; the box then comes at the camera and the footage
  becomes the whole frame. An opening.
- **Build:** a stage with CSS `perspective` holding a box with
  `transform-style: preserve-3d`. Six faces are placed with `translateZ`,
  `rotateY(90deg)` and `rotateX(90deg)`: the footage is the back face, the
  others are thin bright borders over a faint fill, and the title words sit
  on the front plane, each entering on its word. One timeline turns the box
  a few degrees, fades the five glass faces, then brings the back face to
  the camera: the box moves forward by the face's own depth and scales by
  frame width over face width, so the next scene starts on the same footage
  full frame.
- **Needs:** local.
- **Start from:** `ui-3d-reveal`, `transitions-3d`.
- **Template:** `starter/effects/glass-box.html` of `/bymax-video:compose`.
- **Watch:** `overflow` other than visible, `opacity` under 1, `filter`,
  `clip-path` and `mask` flatten an element's children into one plane: the
  stage and the box carry none of them, the faces may. Move the box, never
  the `<video>` itself. At the pinned release the engine's check reported
  a dead stretch over this scene while its snapshots showed it moving:
  judge the motion by the snapshots.

### panel-rail

- **Shows:** while the presenter names things one after another, a card for
  each slides past above their head, tilted in space; at the end the cards
  give way to a short stacked list under one big word.
- **Build:** the footage full frame under a top shade; above it a rail of
  cards inside a stage with `perspective`, the rail tilted (`rotateY` near
  −14°, `rotateX` near 7°) and moved along `x` by one card per item, each
  move starting on that item's word. A card draws its item with a few
  shapes: clip blocks and a cut line, caption chips, a curve drawn with
  `stroke-dashoffset`. For the list, the rail fades while a heading, an
  underline bar and one pill per item enter with a stagger.
- **Needs:** local.
- **Start from:** `state-chip-rail`, `keyframe-scrub-stack`, `tilt-card`.
- **Template:** `starter/effects/panel-rail.html` of `/bymax-video:compose`.
- **Watch:** cards waiting outside the frame are reported by the engine's
  check as outside the safe area; a card that is meant to wait there
  carries `data-layout-allow-safe-zone`. Three or four items: more is a
  list, use `side-list`.

### split-compare

- **Shows:** the same take twice, one above the other: the losing version
  drained of colour with its label and a question mark, the winning one in
  colour with an accent border. The winner then straightens and takes the
  frame while the loser drops back.
- **Build:** two panes in a stage with `perspective`, tilted in mirrored
  directions, each holding its own `<video>` of the same file on its own
  track. The loser's video carries `filter: grayscale(1) brightness(0.72)`.
  The winner is laid out at its final size and cropped to its starting
  window with `clip-path: inset(...)`; the timeline opens the inset, so the
  pane grows without tweening `top` or `height`, which the engine's check
  refuses as motion that snaps to whole pixels.
- **Needs:** local.
- **Start from:** `split-tilt-cards`, `comparison-split`,
  `grade-split-reveal`.
- **Template:** `starter/effects/split-compare.html` of `/bymax-video:compose`.
- **Watch:** the two sides must be the same moment of the same take, or the
  comparison is of two performances. Two videos of one file with the same
  start draw a `duplicate_media_discovery_risk` warning: give each its own
  id and track and check both play in a snapshot. Never label the losing
  side with a competitor's name.

### background-swap

- **Shows:** the room behind the presenter changes while they keep talking:
  a line sweeps across and a new place is behind them.
- **Build:** three layers. The original footage at the bottom; the new
  plate above it, hidden by `clip-path: inset(0 100% 0 0)` and revealed by
  moving that inset; the cut-out of the person on top, so the sweep passes
  behind them. A bright vertical edge rides the sweep, and a soft blurred
  ellipse under the feet ties the person to the new floor. The new plate
  is blurred and dimmed a little, as a backdrop is (`/bymax-video:compose`,
  `references/house-style.md`). Pair it with `prompt-chip` when the film
  says the change was asked for in words.
- **Needs:** matte, and a new plate: a photo or clip the user owns, or a
  generated one (paid, asked first).
- **Start from:** `directional-wipe` for the sweep.
- **Template:** `starter/effects/background-swap.html` of `/bymax-video:compose`.
- **Watch:** the cut-out decides the result. Hair, hands in fast motion and
  a held dark object are where a local matte fails: run the cut on three
  seconds first and look at it over the new plate. Match the light: a
  person lit from a window over a night plate reads as pasted. This is the
  composite; `scene-swap` is the generative edit.

### icon-ring

- **Shows:** icons circling the presenter on a tilted ring, passing in
  front of them and behind them.
- **Build:** the ring is computed, not a 3D container: for each icon an
  angle gives `x = sin(angle) × radius`, a small `y` from `cos(angle)` for
  the tilt, and a scale between about 0.6 at the back and 1 at the front.
  Every icon exists twice, in a layer under the cut-out and in a layer over
  it, and only the copy on its side is visible: front when `cos(angle)` is
  positive, back otherwise. The timeline tweens one angle.
- **Needs:** choice. Without a cut-out the ring passes in front of the
  person only, or circles a card or a logo (local). Passing behind a
  person needs a matte.
- **Start from:** `radial-surround`, `locked-nucleus-orbit`.
- **Template:** `starter/effects/background-swap.html` of `/bymax-video:compose`.
- **Watch:** the icon rules of `app-icons` apply. Keep the ring narrower
  than the frame so no icon is cut at the edge, and slow enough to read:
  under half a turn a second.

### scribble-outline

- **Shows:** the person in black and white with a coloured line drawn
  around their silhouette, and small drawn marks (a crown, stars, a
  squiggle) that follow them.
- **Build:** the outline is four `drop-shadow` filters on the layer that
  holds the cut-out, one in each direction, with no blur, their distance
  one CSS variable that the timeline tweens from 0, so the line grows on.
  `grayscale` comes before them in the same `filter`, so the person loses
  colour and the line keeps it. Drawn marks are SVG paths revealed with
  `stroke-dashoffset`, positioned from the head joint of the track file.
- **Needs:** matte, and a track file for marks that follow the person.
- **Template:** `starter/effects/collage.html` of `/bymax-video:compose`.
- **Watch:** the line follows the matte exactly, so every matte error is
  outlined: look at the feet and the hands first. A reflection or a shadow
  the matte kept gets a line too.

### poster-band

- **Shows:** the person cut out over flat paper, with one bold band of
  colour drawn behind them and a line of type riding on the band.
- **Build:** a flat backdrop, one SVG path with a very thick stroke drawn
  by `stroke-dashoffset`, the type rotated to the band's direction, and the
  cut-out on top. A rotated element that is also moved by the timeline
  takes its rotation from the timeline (`rotation: -90` in both ends of the
  `fromTo`), never from a CSS `transform`, which the tween would replace.
- **Needs:** matte.
- **Template:** `starter/effects/poster-halo.html` of `/bymax-video:compose`.
- **Watch:** on flat paper nothing hides a rough matte: this is the scene
  that shows its edges most. Keep it short, or give the paper a grain.

### halo

- **Shows:** a quiet version of the same shot: the person in black and
  white over a plain gradient, a soft disc of light behind the head, one
  small line of italic type.
- **Build:** a gradient backdrop, a radial-gradient disc that follows the
  head joint, the cut-out with `grayscale`, and a caption that fades in.
- **Needs:** matte, and a track file when the head moves.
- **Template:** `starter/effects/poster-halo.html` of `/bymax-video:compose`.

### pose-skeleton

- **Shows:** lines joining the person's joints and a dot on each, following
  the body as it moves, with a small label.
- **Build:** the joints are read from the footage once, before the render
  (`/bymax-video:generate`, "Tracking a person"), and embedded in the scene
  as numbers. One tween drives the scene's clock; on every update each SVG
  line and circle is set from the two samples around that time. Nothing is
  detected during the render, so two renders are identical.
- **Needs:** local, and a track file of the footage.
- **Template:** `starter/effects/tracking.html` of `/bymax-video:compose`.
- **Watch:** a joint the tracker lost keeps its last place, so a limb can
  lag for a moment: sample at 10 a second or more for fast movement, and
  look at a snapshot where limbs cross.

### face-brackets

- **Shows:** four corner brackets around the face, with a label beside
  them, following the head.
- **Build:** the face box of the track file, padded, with a bracket at each
  corner and the label at its right edge.
- **Needs:** local, and a track file of the footage.
- **Template:** `starter/effects/tracking.html` of `/bymax-video:compose`.
- **Watch:** it reads as surveillance when overdone. A measurement shown
  beside it is a real one or is left out.

### pinned-tag

- **Shows:** a tile or a label that stays attached to the person's hand, or
  to any other joint, as they move.
- **Build:** the element's position is the joint's position plus a fixed
  offset, set on every update; it pops in with one overshoot.
- **Needs:** local, and a track file of the footage. A fingertip needs the
  hand to be clearly visible; the wrist joint is steadier.
- **Template:** `starter/effects/tracking.html` of `/bymax-video:compose`.

### object-burst

- **Shows:** a burst of objects (rings, spheres, like counters, photos,
  toggles, ticks) that fly out from behind the person and settle around
  them, some still partly hidden by the body.
- **Build:** every object starts at the chest in a layer under the
  cut-out and flies to a place drawn from a fixed seed, with a stagger and
  an overshoot; a third of them go in a layer over the cut-out. Those that
  stop near the body stay partly covered by it, which is what places them
  in the room. The objects are drawn in CSS (borders, radial gradients,
  pills) or are pictures the user owns.
- **Needs:** choice. All in front of the person, it is local; coming from
  behind needs a matte.
- **Template:** `starter/effects/object-burst.html` of `/bymax-video:compose`.
- **Watch:** a counter on an object ("2,3 k likes") is invented: use it as
  decoration only where the film does not present it as a result.

### hologram-panel

- **Shows:** a glass interface floating in front of the presenter, which
  their hands seem to hold or move.
- **Build:** a `glass-card` panel with interface rows between two copies of
  the person: the footage below, and above the panel a cut-out limited to
  the hands (the full cut-out masked to the region the hands move in), so
  the fingers pass in front of the glass.
- **Needs:** matte.
- **Watch:** it only reads when the presenter performed the gesture for
  it: ask for a take with the hands held as if around a tablet.

### scene-swap

- **Shows:** the same person in another place or other clothes from one
  sentence to the next.
- **Build:** a generative edit of the take, one shot at a time, cut back
  into the original on a word (`/bymax-video:generate`,
  `references/runway.md`, "Changing what is in a take"). The edit keeps the
  motion of the take, so the cut lands on the same frame of the same
  gesture.
- **Needs:** generated.
- **Watch:** this alters a real person's likeness: only on the user's
  request, with that person's agreement stated. It is the most expensive and
  least stable effect here; faces drift between shots. The edited clip can
  come back smaller and at another frame rate than the take: read both
  before the cut is made. Offer `face-tile` over a `background-video`, or a
  cut-out placed over a generated still, as the cheaper forms.

### floating-screen

- **Shows:** the take filling the frame, then pulling back into a pane of
  glass that hangs, slightly turned, over a floor, with a band of light
  crossing it.
- **Build:** the pane is laid out at its final size inside a stage with
  `perspective` and starts scaled up until it covers the frame, with no
  corner radius and no turn; one tween brings it to its size, its radius
  and its turn. It then rises and falls a little a fixed number of times
  while a soft shadow under it shrinks and grows in step.
- **Needs:** local.
- **Template:** `starter/effects/levels.html` of `/bymax-video:compose`.
- **Watch:** the starting scale must cover the frame from the pane's own
  centre: check the first frame for a strip of background. The speaker
  keeps talking through it, so captions stay where they were.

### pull-back-reveal

- **Shows:** the take filling the frame; the camera backs away and it
  turns out to be a card lying on something larger (a sheet of paper, a
  desk, a wall of other cards).
- **Build:** the card is laid out at its resting size and starts scaled up
  to cover the frame; one tween brings it down with a small rotation and a
  corner radius while what it lies on, already there under it, comes into
  view.
- **Needs:** local.
- **Template:** `starter/effects/explain.html` of `/bymax-video:compose`.
- **Watch:** what is revealed must be worth the move: the next thing the
  film says is drawn on it. Used once a film.

### shrink-explain

- **Shows:** the speaker's picture going to a corner and staying there,
  still talking, while the space it leaves is used to draw what they are
  explaining.
- **Build:** one tween on the card's `x`, `y` and `scale` to the lower
  corner; the diagram (`flow-steps`, `bar-chart`, `info-cards`) builds in
  the freed space on the words.
- **Needs:** local.
- **Template:** `starter/effects/explain.html` of `/bymax-video:compose`.
- **Watch:** the corner picture is never under the app's own buttons: keep
  it left of the action rail's side or above it. The face in it stays
  large enough to read as the same person, about a quarter of the width.

### grade-wipe

- **Shows:** a line crossing the frame with the take as shot on one side
  and the same take with a look on the other, each side named.
- **Build:** two copies of the take with the same start, the upper one
  under a CSS `filter` and cropped by `clip-path: inset(...)`; the line and
  its knob move by `x` with the same times and eases as the inset. Black
  bars slide in from the top and the bottom for the length of the
  comparison.
- **Needs:** local.
- **Template:** `starter/effects/grade.html` of `/bymax-video:compose`.
- **Watch:** the engine warns that two clips share a source and a start:
  here that is the effect. The look shown is one the film can deliver: if
  the grade is sold as a preset or a service, it is that grade and not a
  stronger one.

### card-orbit

- **Shows:** cards (clips, pictures, covers) circling the presenter,
  passing in front of them and behind them.
- **Build:** as `icon-ring`, with cards for icons: one angle is tweened,
  each card's place and size come from it, and each card exists in a layer
  under the cut-out and in one over it, with only the copy on its side
  visible.
- **Needs:** choice. Circling a product, a logo or a card is local.
  Passing behind a person needs a matte.
- **Template:** `starter/effects/background-swap.html` of `/bymax-video:compose`.
- **Watch:** five cards at most, each a still: a moving clip inside a
  moving card is not read. A card is at least a quarter of the frame wide
  when it is at the front.

### clone-line

- **Shows:** Copies fan out behind a central subject and close back into one. Use a transparent product still or a cut-out frame for a person. A full photo repeats its rectangle.
- **Needs:** choice.
- **Build:** Use `clone-line` in the local scene compiler (`references/motion.md` of the compose skill).

### double-orbit

- **Shows:** Two tilted rings of cards counter-rotate, changing depth order around a product or a cut-out portrait. Keep the face and the proof clear of the front arcs.
- **Needs:** choice.
- **Build:** Use `double-orbit` in the local scene compiler (`references/motion.md` of the compose skill).

### studio-live

- **Shows:** Two lit panels slide in beside a subject under a studio sign. Choose a neutral sign for recorded material.
- **Needs:** local.
- **Build:** Use `studio-live` in the local scene compiler (`references/motion.md` of the compose skill).

### camera-hud

- **Shows:** Recording corners and a magnification readout frame a digital push. The overlay alone draws the viewfinder. Pair its indicated zoom with the same move on the take.
- **Needs:** local.
- **Build:** Use `camera-hud` in the local scene compiler (`references/motion.md` of the compose skill).

### tracked-lenses

- **Shows:** two rotating instrument rings follow the face at eye level.
- **Needs:** local, with a face track for an overlay on recorded footage.
- **Build:** Use `tracked-lenses` in the compose skill’s `references/motion.md`.
  Align the eye line from the tracked face box. This estimates the position.
  Check head turns, glasses, occlusion and drift. Prefer `face-brackets` on a
  face seen in profile.
