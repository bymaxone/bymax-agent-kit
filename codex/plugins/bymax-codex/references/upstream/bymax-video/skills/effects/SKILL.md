---
name: effects
description: 'The catalogue of video effects the bymax-video skills can build, with what each one needs before it can be promised: nothing but the local engine, a cut-out of the person from their background, or a paid generation. Covers captions and type (word captions, kinetic titles, strike-through, text behind the person), the presenter (jump cuts, punch-ins, face tile, split screen, glass box, panel rail, background swap, icon ring, parallax, rack focus, dolly zoom), product and interface (phone frame, tap marker, cursor, chat, voice message, checklist, keyboard, incoming call, file drop, comment, post wall), data and explainers (counters, gauge, receipt, audio meter, timeline, map, isometric plan, callouts, before and after, 3D logo) and texture (glass, silent film, newspaper, torn paper, shockwave, ASCII). Invoke it to recommend effects from a script or recording, to list the catalogue, to look up effects by name, or to learn how to build one. Triggers: "suggest effects", "sugira efeitos para meu vídeo", "escolha as animações", "which effects", "list the video effects", "how do I do text behind the person", "quais efeitos", "lista de efeitos", "efeito de texto atrás", "/bymax-video:effects".'
user-invocable: true
argument-hint: "[recommend | list | <effect name> ...]"
allowed-tools:
  - Read
  - Glob
  - Grep
  - Write
  - Bash
  - AskUserQuestion
---

# Effects — the catalogue, and what each one needs

An effect is promised in a brief only after its row here was read: the
"Needs" column decides whether it is free, needs a cut-out, or costs money,
and the user is told before, never after.

## What "Needs" means

| Needs | Meaning | Before promising it |
| --- | --- | --- |
| `local` | Built in the render engine or with ffmpeg from material already in the film. Free. | Nothing to ask beyond the effect itself. |
| `matte` | Needs the person separated from their background on every frame. | Ask which way (`/bymax-video:generate`, "A person cut out of footage"): on a Mac, the kit's own cut-out (free, private, nothing to install); elsewhere the engine's local model (free, private, slow, with a one-time download of about 170 MB); or a provider's background removal (paid, uploads the footage). Whichever is used, the cut-out passes its audit (numbers and the head, hands and feet sheets) before a scene uses it. |
| `generated` | Needs an image, a clip, a voice or a sound made by a paid provider. | The connector must be reachable, and the use approved with its estimate (`/bymax-video:video`, `references/tool-access.md`). |
| `choice` | Has a free form and a richer form that needs a cut-out or a generation. The entry says which is which. | Ask which form, with what the richer one needs. |

When what an effect needs is not available, it is **not** dropped: the user is
told which effect, why, and offered the options (grant or add the tool,
approve the cost, take the free form or a named substitute, or leave it out).

## What "State" means

| State | Meaning |
| --- | --- |
| `proven` | Built and rendered with this plugin's starter and scripts, and passed the engine's check. |
| `recipe` | A build recipe on the engine's documented features, not yet rendered here. Promise it in the brief as "test-rendered first": build the effect alone as a two-second scene, snapshot it, look at it, and show the user the still before the film depends on it. |

## The catalogue

| Effect | Family | Needs | State |
| --- | --- | --- | --- |
| `word-captions` | type | local | proven |
| `kinetic-title` | type | local | proven |
| `stamp` | type | local | proven |
| `strike-through` | type | local | recipe |
| `title-zoom` | type | local | proven |
| `typed-text` | type | local | recipe |
| `side-list` | type | local | recipe |
| `text-behind-subject` | type | matte | proven |
| `text-orbit` | type | choice | proven |
| `depth-words` | type | choice | proven |
| `ransom-letters` | type | local | proven |
| `frame-captions` | type | local | proven |
| `beat-label` | type | local | proven |
| `marquee-band` | type | choice | proven |
| `highlighter` | type | local | proven |
| `headline-rain` | type | local | proven |
| `magazine-cover` | type | local | proven |
| `jump-cut` | presenter | local | recipe |
| `punch-in` | presenter | local | recipe |
| `face-tile` | presenter | local | proven |
| `split-screen` | presenter | local | recipe |
| `hud-panel` | presenter | local | recipe |
| `background-video` | presenter | choice | recipe |
| `layered-video` | presenter | matte | recipe |
| `rack-focus` | presenter | matte | recipe |
| `dolly-zoom` | presenter | matte | proven |
| `orbit` | presenter | choice | recipe |
| `disintegration` | presenter | matte | proven |
| `glass-box` | presenter | local | proven |
| `panel-rail` | presenter | local | proven |
| `split-compare` | presenter | local | proven |
| `background-swap` | presenter | matte | proven |
| `icon-ring` | presenter | choice | proven |
| `scribble-outline` | presenter | matte | proven |
| `poster-band` | presenter | matte | proven |
| `halo` | presenter | matte | proven |
| `pose-skeleton` | presenter | local | proven |
| `face-brackets` | presenter | local | proven |
| `tracked-lenses` | presenter | local | proven |
| `pinned-tag` | presenter | local | proven |
| `object-burst` | presenter | choice | proven |
| `hologram-panel` | presenter | matte | recipe |
| `scene-swap` | presenter | generated | recipe |
| `floating-screen` | presenter | local | proven |
| `pull-back-reveal` | presenter | local | proven |
| `shrink-explain` | presenter | local | proven |
| `grade-wipe` | presenter | local | proven |
| `card-orbit` | presenter | choice | recipe |
| `clone-line` | presenter | choice | proven |
| `double-orbit` | presenter | choice | proven |
| `studio-live` | presenter | local | proven |
| `camera-hud` | presenter | local | proven |
| `phone-frame` | interface | local | proven |
| `tap-marker` | interface | local | proven |
| `magnifier` | interface | local | proven |
| `vertical-carousel` | interface | choice | proven |
| `agent-cursor` | interface | local | recipe |
| `chat-thread` | interface | local | recipe |
| `phone-keyboard` | interface | local | recipe |
| `incoming-call` | interface | local | recipe |
| `file-drop` | interface | local | recipe |
| `comment-card` | interface | local | recipe |
| `post-wall` | interface | local | recipe |
| `app-icons` | interface | local | recipe |
| `voice-message` | interface | local | proven |
| `task-checklist` | interface | local | proven |
| `prompt-chip` | interface | local | proven |
| `image-stack` | interface | local | proven |
| `video-card` | interface | local | proven |
| `icon-badge` | interface | local | proven |
| `selection-box` | interface | local | proven |
| `cta-button` | interface | local | recipe |
| `status-card` | interface | local | proven |
| `testimonial-card` | interface | local | proven |
| `disclosure-tag` | interface | local | proven |
| `step-pill` | interface | local | proven |
| `search-results` | interface | local | proven |
| `press-clip` | interface | local | proven |
| `social-rail` | interface | local | proven |
| `comment-rain` | interface | local | proven |
| `cover-carousel` | interface | local | proven |
| `video-tunnel` | interface | local | proven |
| `split-three` | interface | local | proven |
| `counter` | data | local | recipe |
| `gauge` | data | local | recipe |
| `receipt` | data | local | recipe |
| `audio-meter` | data | local | recipe |
| `edit-timeline` | data | local | proven |
| `map-route` | data | choice | proven |
| `isometric-plan` | data | choice | proven |
| `callout-labels` | data | choice | proven |
| `before-after` | data | local | recipe |
| `info-cards` | data | local | recipe |
| `gears` | data | local | recipe |
| `storyboard-cards` | data | local | recipe |
| `script-page` | data | local | recipe |
| `logo-3d` | data | local | recipe |
| `sound-ring` | data | choice | proven |
| `radar-sweep` | data | local | proven |
| `grid-scan` | data | local | proven |
| `roster-grid` | data | local | proven |
| `loading-bar` | data | local | proven |
| `template-slot` | data | local | proven |
| `vault` | data | local | proven |
| `offer-stack` | data | local | proven |
| `guarantee-badge` | data | local | proven |
| `map-locator` | data | choice | proven |
| `flow-steps` | data | local | proven |
| `bar-chart` | data | local | proven |
| `hanging-tag` | data | local | proven |
| `recap-grid` | data | local | proven |
| `chapter-scrubber` | data | local | proven |
| `exploded-layers` | data | local | proven |
| `floor-rise` | data | local | proven |
| `growth-curve` | data | local | proven |
| `sound-trails` | data | local | proven |
| `glass-card` | texture | local | proven |
| `progress-bar` | texture | local | proven |
| `end-card` | texture | local | proven |
| `mascot` | texture | generated | proven |
| `strike-marker` | texture | local | proven |
| `silent-film` | texture | local | recipe |
| `newspaper` | texture | local | recipe |
| `torn-paper` | texture | local | recipe |
| `shockwave` | texture | local | recipe |
| `ascii-portrait` | texture | local | proven |
| `halftone-collage` | texture | matte | proven |
| `neon-sign` | texture | choice | proven |
| `accent-swap` | texture | local | proven |
| `projected-text` | texture | local | recipe |
| `time-marker` | texture | local | proven |
| `grid-floor` | texture | local | proven |
| `grid-paper` | texture | local | proven |
| `paper-shapes` | texture | matte | proven |
| `diagonal-compare` | texture | local | proven |
| `blade-cut` | texture | local | proven |
| `glass-crack` | texture | local | proven |
| `liquid-glass` | texture | local | proven |
| `portal-zoom` | texture | local | proven |

Each effect is described in `references/<family>.md` under a heading with its
name: what the viewer sees, how it is built, what it needs, a registry item
to start from when one exists, and what goes wrong.

## Compiled scenes

For an entry that names the local scene compiler, read the compose skill's
`references/motion.md`. The tested form uses stills, drawn graphics or
overlays. A shot needing live tracking, a custom model or moving footage
inside the effect still needs its own test render.

## Templates

An entry with a **Template** line has a scene that was rendered and checked,
kept in the starter of `/bymax-video:compose` under `starter/effects/`. A
film that uses the effect starts from that file and changes its words, its
times, its colours and its assets, never its motion or its layering: that
is what makes the effect come out the same in every film. One file often
holds several effects that are used together.

Effects that follow the person (a band around the body, a skeleton, a tag
on the hand) read positions from a **track file** made once from the
footage before the render (`/bymax-video:generate`, "Tracking a person").

## Using the catalogue

| Asked | Do |
| --- | --- |
| `recommend` or a film request without named effects | Read `references/selection.md`, choose from the material and propose the best moments in plain language. |
| `list` | Show the table grouped by family, in the user's language, with one line per effect. |
| effect names | Read those entries and answer for each: what it needs, whether this session has it, and what it adds to the film's cost and time. |
| an effect seen in a reference video | Name the closest entries. A reference video shows what is wanted; its art, text and layout are not copied. |
| an effect that is not here | Say so, then describe how it would be built from the engine's features and what it would need, as a `recipe`. Absence from the table is not a refusal. |

## Registry items

Many entries name a block or a component of the engine's registry to start
from. Those names were read from the registry at the pinned release; the
catalogue command of `/bymax-video:compose` (`references/hyperframes.md`) is
the authority. A registry item is restyled with the brand kit before it is
used, and one that needs WebGL or WebGPU renders slower: test it alone first.

## Rules that hold for every effect

- Everything a viewer must read stays in the clear band of the platform.
- An effect serves a line of the script. One showpiece effect per film is a
  feature; one on every beat is noise. Say so when the request asks for
  many, and build what the user decides.
- A mocked interface (a comment, a chat, a call, a headline, a post) carries
  the brand's own name or an obviously generic one. Never a real person's
  handle or a real publication's masthead, and never a testimonial, a review
  or a quote nobody gave.
- Motion that repeats is a finite number of tweens; anything that looks
  random is computed from a fixed seed, so two renders are identical.
