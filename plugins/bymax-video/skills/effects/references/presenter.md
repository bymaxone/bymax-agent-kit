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

- **Shows:** the person breaks into particles that drift away, or assembles
  from them.
- **Build:** the cut-out drawn to a canvas and split into a grid of cells;
  each cell's offset, rotation and fade is a function of the timeline's
  progress and of a number derived from the cell's index, so every render is
  identical.
- **Needs:** matte.
- **Watch:** a canvas effect is driven from the timeline's `onUpdate`, never
  from `requestAnimationFrame`.

### scene-swap

- **Shows:** the same person in another place or other clothes from one
  sentence to the next.
- **Build:** a generative edit of the footage, shot by shot.
- **Needs:** generated.
- **Watch:** this alters a real person's likeness: only on the user's
  request, with that person's agreement stated. It is the most expensive and
  least stable effect here; faces drift between shots. Offer `face-tile`
  over a `background-video`, or a cut-out placed over a generated still, as
  the cheaper forms.
