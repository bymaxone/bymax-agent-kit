---
name: transitions
description: 'Builds the transitions of a cut in the footage itself: joins two shots with a measured transition (dissolve, dip to black, whip, zoom, glitch, slide, wipe, circle, push), makes J and L cuts so the next shot''s sound starts early or the last shot''s sound runs on under the new picture with lip sync kept, ramps the speed of a span with eased steps, and adds a camera shake that settles on an impact. Every value is bounded before it renders, inputs of different sizes and rates are matched, and the source shots are never modified. Graphic transitions over a composed scene stay with /bymax-video:compose. Usually invoked by /bymax-video:video or /bymax-video:edit; on its own it asks what it needs. Triggers: "add a transition", "J cut", "L cut", "speed ramp", "whip transition", "camera shake", "transição", "corte J", "rampa de velocidade", "/bymax-video:transitions".'
user-invocable: true
argument-hint: "[join | split | ramp | shake] [the shots] [the kind or the span]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Transitions: how one shot hands over to the next

A plain cut is the default and usually the right one. This skill is for the
places where the hand-over says something: a change of place, a change of
pace, a jump in time, an impact.

## Laws

1. **A cut until a transition earns its place.** Every transition in the
   plan has a reason: a change of place or time (dissolve, dip), energy
   (whip, zoom, push), a reveal (wipe, circle), a break (glitch).
2. **Sound and picture stay in sync.** A J or L cut offsets the sound by the
   shift and keeps each shot's sound under its own lips; a ramp makes the
   sped span silent rather than chipmunked.
3. **Bounded before rendering.** The scripts refuse a length, speed, shift or
   strength outside the range that reads well, and a split that runs past
   either shot's footage.
4. **The sources are never touched.** Every result is a new file.

## Join two shots

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transitions.py" join <a.mp4> <b.mp4> --kind dissolve --length 0.4 --out <film>/edit/a-b.mp4
```

| Kind | Reads as | Length |
| --- | --- | --- |
| `dissolve` | time passing, a soft change of place | 0.5 to 1.0 s |
| `dip` | an ending, a chapter, a jump in time | 0.6 to 1.2 s |
| `whip` | energy, "meanwhile", a fast change | 0.2 to 0.35 s |
| `zoom` | going into a detail, a hook | 0.25 to 0.4 s |
| `glitch` | a tech beat, a break | 0.2 to 0.3 s |
| `slide`, `push` | the next step of a list, a carousel | 0.3 to 0.5 s |
| `wipe`, `circle` | a reveal, a before and after | 0.4 to 0.7 s |

The second shot is scaled to the first one's size and rate, and the sound
crossfades over the same length. A whip or a slide pairs with a whoosh from
`/bymax-video:sound`, placed at the join.

## J and L cuts

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transitions.py" split <source> --a 10.0 14.0 --b 30.0 34.0 --shift -0.6 --out <film>/edit/jcut.mp4
```

`--a` and `--b` are the two spans of the source (or of one long take). A
negative `--shift` is a J cut: the second span's sound starts that much
before its picture, so the viewer hears the answer before seeing who says
it. A positive one is an L cut: the first span's sound runs on under the
second picture, as in a reaction shot. Both need footage beyond the span
(the handle); the script refuses when there is none. Use them in
interviews, podcasts and lessons, where hard cuts on every sentence feel
choppy.

## Speed ramp

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transitions.py" ramp <shot.mp4> --span 2.0 4.0 --speed 3 --steps 3 --out <film>/edit/ramp.mp4
```

The span plays `--speed` times faster, eased in and out over `--steps`
pieces at each edge so it does not jump. Its sound is silent; put music or a
whoosh under it. Never ramp a span with speech the viewer must hear.

## Shake

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transitions.py" shake <shot.mp4> --strength 0.03 --settle 0.6 --out <film>/edit/shake.mp4
```

A crop that moves and settles in `--settle` seconds, then scaled back to the
frame. Use it on a hit, a drop or a reveal, once or twice a film.

## Optional return to the opening

For a short social cut, compare a clean stop and a return on the same
motion, prop, composition, sound or phrase. Keep the answer and reading
time intact. Watch two cycles at normal speed, then muted. Step through
the join for a doubled pose, wrong character side, flash, clipped syllable
or a caption that appears to change the meaning. Listen for clicks and
beat drift. Keep a plain ending if a second pass is needed to understand.

## Report

Each transition: the two shots, the kind, the length and its reason; the J
and L cuts with their shifts; the ramps and shakes. Say which joins carry a
sound effect, and that you did not watch the result.

## Taste

- Most short films are hard cuts with two or three transitions where the
  story turns.
- One family per film: whips and zooms for a fast edit, dissolves and dips
  for a calm one. Mixing all nine reads as a template.
- A J cut into a new speaker is the cheapest way to make an interview feel
  edited by a person.
