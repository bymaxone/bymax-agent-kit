---
name: color
description: 'Grades the picture of a film from measurements: reads each shot''s exposure, contrast, colour cast and saturation against the range a phone screen shows well, corrects levels and cast at a strength that keeps skin natural, applies a look from a .cube LUT the user owns mixed at a strength, matches one shot to another so two cameras or two days cut together, and steadies handheld footage with two-pass stabilisation. Every output is measured again and reported. The source is never modified. Usually invoked by /bymax-video:video or /bymax-video:edit; on its own it asks what it needs. Triggers: "color grade", "fix the colors", "apply a LUT", "match these shots", "stabilize this video", "corrigir cor", "aplicar LUT", "estabilizar o vídeo", "/bymax-video:color".'
user-invocable: true
argument-hint: "[measure | correct | look | match | stabilize] [the shot]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Color: a picture that looks deliberate

The agent cannot judge colour by eye, so every step starts and ends with
numbers, and the user sees a frame before and after.

## Laws

1. **Measure before and after.** No correction is applied without a
   measurement that shows what is wrong, and every result is measured again.
2. **Skin first.** A correction or look that turns skin grey, orange or
   green is wrong whatever the numbers say; check a frame with the person.
3. **Only LUTs the user may use.** A .cube file they own, bought or made.
   Never one taken from a website on a page's word alone.
4. **The source is never touched.** Every result is a new file.
5. **Grade before the composition.** Colour goes on the footage, before
   captions, cards and graphics, which keep the brand's exact colours.

## Measure

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-color.py" measure <shot.mp4>
```

| Measure | Range that reads well | Off means |
| --- | --- | --- |
| exposure (mean luma) | 95 to 150 | dark or bright |
| contrast (bright tenth minus dark tenth) | 110 to 210 | flat or harsh |
| cast (distance of the chroma from neutral) | up to 6 | warm, cool, red or green |
| saturation | 25 to 75 | washed out or oversaturated |

`--json` writes the raw numbers too. A screen recording or a graphic is
judged by its own design, not by these ranges.

## Correct

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-color.py" correct <shot.mp4> --out <film>/edit/shot-graded.mp4 --strength 0.6
```

Stretches the levels and pulls the cast toward neutral, frame by frame with
a smoothing window so the picture does not pump. Raise the strength for a
flat phone take, lower it for a shot with a deliberate warm light.

## Look

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-color.py" look <shot.mp4> --lut <brand.cube> --out <film>/edit/shot-look.mp4 --strength 0.8
```

Correct first, then the look. The brand kit may name its LUT; otherwise ask,
and offer no look rather than a borrowed one. A strength between 0.5 and 0.8
keeps a look from reading as a filter.

## Match

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-color.py" match <shot.mp4> --reference <hero.mp4> --out <film>/edit/shot-matched.mp4
```

Moves exposure, saturation and cast toward the reference shot, within
bounds. Pick the best-lit shot as the reference and match the rest to it.

## Stabilize

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-color.py" stabilize <shot.mp4> --out <film>/edit/shot-steady.mp4 --smoothing 15 --zoom 4
```

Two passes: one measures the shake, the next moves each frame against it and
crops `--zoom` percent so no moving edge shows. Stabilize before the reframe
of `/bymax-video:edit`. A walking shot that is meant to move keeps a lower
smoothing.

## Report

Per shot, the measures before and after, what was applied and at what
strength, and a frame before and after for the user to look at. Say that
you judged by numbers and a frame, not by watching it.

## Taste

- A clean, true picture beats a strong look; most short films need only
  correct and match.
- One look for the whole film; two looks read as two films.
- Contrast and saturation can sit at the top of the range for a phone; the
  feed is bright.
