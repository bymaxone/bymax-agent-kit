# Texture, brand elements and transitions

### glass-card

- **Shows:** a translucent card that blurs what is behind it.
- **Build:** `.glass` of the starter: a light border, a top sheen, a
  `backdrop-filter` blur, a soft shadow.
- **Needs:** local.
- **Watch:** the blur reads only over a backdrop with some detail; over a
  flat colour raise the fill's opacity instead.

### progress-bar

- **Shows:** a thin bar or a row of segments at the top of the band that
  fills as the film moves through its parts.
- **Build:** one segment per section of the script, each filled by a linear
  tween across that section's time.
- **Needs:** local.
- **Watch:** it sits inside the clear band, below the status area.

### end-card

- **Shows:** the logo, a headline, one line and the link.
- **Build:** the starter's `end-card.html`
  (`/bymax-video:compose`, `references/house-style.md`).
- **Needs:** local.

### mascot

- **Shows:** the brand's character moving over the film's own scenes.
- **Build:** generated on a flat green background and keyed to a WebM with
  alpha (`/bymax-video:generate`), then placed as a video clip. Position it
  from its feet: scale by the height wanted, put the ground line at the
  clip's lowest opaque row.
- **Needs:** generated, once per pose. A clip already keyed is reused for
  free.
- **Watch:** only the brand's own character, from its own reference art. At
  least 420 px tall beside other things and 540 px when it is the subject:
  a mascot the size of an icon is decoration nobody sees.

### strike-marker

- **Shows:** a dot or a ring that pulses exactly when and where the mascot's
  foot meets the ground.
- **Build:** the landing times and positions from the cut-out script's
  `strikes` file drive one pulse per landing: the marker's `x` is the
  landing's position within the clip's drawn box.
- **Needs:** local, and a confirmed strikes file.
- **Watch:** a marker on a fixed rhythm drifts off the feet within a second.
  Confirm the strikes against a frame sheet before trusting them.

### silent-film

- **Shows:** a stretch of the film in black and white with grain, a
  vignette, a flicker and an intertitle card.
- **Build:** a greyscale and contrast filter on the footage, a grain layer,
  a brightness flicker written as a finite list of small tweens, and a title
  card in a serif face with an ornate border.
- **Needs:** local.
- **Start from:** `grain-overlay`.
- **Watch:** the grain is a seeded texture stepped by the timeline, not a
  CSS animation.

### newspaper

- **Shows:** a front page with a masthead, a headline and a picture, often
  spinning in.
- **Build:** a paper-coloured card in a serif face laid out in columns, the
  headline the script's line, the picture a frame of the film in halftone or
  greyscale; a spin and a scale from small to rest.
- **Needs:** local.
- **Watch:** an invented masthead. Never a real publication's name or look,
  and never a headline presented as real coverage.

### torn-paper

- **Shows:** the frame tears like paper to reveal the next scene.
- **Build:** the outgoing scene clipped by an irregular edge that travels
  across the frame, a white fibrous strip along the edge.
- **Needs:** local.
- **Start from:** `torn-paper-rip`, `paper-collage-reveal`.

### shockwave

- **Shows:** a ring of distortion that expands from a point, as on an
  impact.
- **Build:** an expanding ring element with a bright edge, plus a short
  scale pulse of the scene from the same origin; a true refraction uses an
  SVG displacement filter whose scale is tweened.
- **Needs:** local.
- **Watch:** a displacement filter over full-frame video is slow to render:
  limit it to a few frames, or use the ring and the pulse alone.

### ascii-portrait

- **Shows:** the picture redrawn as characters.
- **Build:** sample the source's brightness on a grid and draw one character
  per cell on a canvas, updated from the timeline.
- **Needs:** local.
- **Start from:** `ascii-render-pass`, `ascii-trail-reveal`.
- **Watch:** on footage of a person keep the cell small enough that the face
  reads, and hold it under two seconds.

### halftone-collage

- **Shows:** the room replaced by printed paper: a dot screen over a warm
  stock with flat blocks of colour, the person standing on it in black and
  white.
- **Build:** the paper is one element: a `radial-gradient` repeated with
  `background-size` for the dots over a flat colour, with absolutely placed
  blocks. It is revealed between the footage and the cut-out by a
  `clip-path: circle()` that grows from behind the person.
- **Needs:** matte.
- **Template:** `starter/effects/collage.html` of `/bymax-video:compose`.
- **Watch:** it pairs with `scribble-outline` and `ransom-letters`; on its
  own it is a `background-swap` with paper for a plate.

### neon-sign

- **Shows:** glowing words on the wall behind the person, switching on
  with a flicker, and a call to action inside a hand-drawn glowing outline.
- **Build:** the sign is text in a stage with `perspective`, turned to the
  wall's angle (`rotateY`), with three stacked `text-shadow` glows; it sits
  under the cut-out so the person covers part of it. Switching on is five
  short opacity tweens, written out. The outline is one SVG path, slightly
  uneven, drawn with `stroke-dashoffset`.
- **Needs:** choice. Over the footage it is local; behind the person it
  needs a matte.
- **Template:** `starter/effects/neon-sound.html` of `/bymax-video:compose`.
- **Watch:** the sign stays on the wall only while the camera does not
  move: on a locked shot. Dim the footage so the glow has something to
  light.

### accent-swap

- **Shows:** every accent on screen changing colour at once, on one word.
- **Build:** one tween at one time over each accented property (`color`,
  `stroke`, the glow), all to the second colour.
- **Needs:** local.
- **Template:** `starter/effects/neon-sound.html` of `/bymax-video:compose`.
- **Watch:** both colours come from the brand kit. Black-and-white footage
  makes the swap read; over colour footage it is lost.

### projected-text

- **Shows:** lines of text lying on a surface of the shot (a desk, a
  floor, a wall), scrolling along it.
- **Build:** a block of lines in a stage with `perspective`, tilted to the
  surface's plane (`rotateX` for a floor or a desk), moved along its own
  axis; a mask fades the far edge.
- **Needs:** local.
- **Watch:** it holds only on a locked shot whose surface is clear. Hands
  that cross it need a matte, or keep the text beside them.
