# Local motion scenes

Use Node from the engine setup. The compiler itself has no package
dependencies. It writes a single scene to stdout. The scene uses the
starter's paused GSAP timeline, a 1080×1920 canvas and the project's local
assets. Name the file, the host clip and the scene id consistently.

## Before the brief

`node "${CLAUDE_PLUGIN_ROOT}/scripts/video-motion.cjs" list` prints the
available scene ids. For a visual choice between supported effects, write
`<film>/material/choices.json` in the user's language. This example fits a
lesson on the order of an edit.

```json
{
  "title": "How should the edit come together?",
  "demo": "Illustration only. The final version will use your footage.",
  "play": "Play",
  "pause": "Pause",
  "choices": [
    {"effect":"exploded-layers","name":"Separate the layers","why":"Recommended. See which layer goes above the speaker.","labels":["Backdrop","Speaker","Title"]},
    {"effect":"edit-timeline","name":"Follow the playhead","why":"Better for showing when a title starts.","labels":["Take","Voice","Title"]}
  ]
}
```

```text
node "${CLAUDE_PLUGIN_ROOT}/scripts/video-motion.cjs" preview <film>/material/choices.json > <film>/material/choices.html
```

Share the local HTML link. It runs offline with drawn examples, supports
pause and scrubbing, and starts paused for reduced motion. It never needs
a take, logo or customer image. Use only invented, anonymous demo labels
here. Keep actual client material for the approved scene. Selecting a
sample changes the display locally. Ask the user which plan to keep in
the conversation unless they delegated the choice. A preview does not
communicate a decision to the agent.

## After approval

Write a JSON file for each approved effect. For example:

```json
{"effect":"comment-rain","id":"opening","seconds":3,"overlay":true,"take":"assets/take.mp4","labels":["Which pause matters?","Where do I cut?","Keep the wait?"]}
```

```text
node "${CLAUDE_PLUGIN_ROOT}/scripts/video-motion.cjs" build <film>/material/opening.json > <film>/project/compositions/opening.html
```

Check the exit status before mounting. Create a new output file on each
revision. Match the host's duration and id to the JSON and put it on its
own track at the approved cue. This example embeds the take once, below the overlay.
Do not also mount that recording on the host. The questions here are examples. Only present real comments
as comments. The director's rights and claims checks still apply.

| Field | What to supply |
| --- | --- |
| `effect`, `id`, `seconds` | A name from list, a unique lowercase scene id starting with a letter, and the beat duration. Defaults for id and time are the effect name and three seconds. |
| `labels`, `accent` | Short strings in reading order and the brand accent in six-digit hex. For question rain the first one holds. Use a single short word for title zoom. |
| `subject`, `background`, `cards` | A still fitted inside a central 720×840 box, a full-bleed still and an array of up to 16 cover frames. Use project paths like `assets/hero.png`, with letters, digits, hyphens or underscores in each name. Use PNG, WebP or JPEG. A person separated from the scene requires an audited transparent cut-out frame. Cards repeat to fill a ring or tunnel. |
| `points` | Pairs of x and y from 0 to 1 on the final frame, in route, magnifier or label order. Allow room for the endpoint labels. Read positions from the actual map or picture. |
| `values` | Two to 4096 normalised samples from 0 to 1 for a curve, timeline or ribbon. Preserve the source scale and spacing. |
| `floors` | The verified whole floor count from 1 through 40. The tower and room plan are diagrams. |
| `take` | Optional project path to a muted H.264 MP4 under assets/ for an overlay. Prepare the exact 1080×1920 shot with the scene duration first. The viewfinder adds its zoom automatically with this field. Without a take, mount the footage on a lower host track and time its zoom there. |
| `overlay` | Use true over moving footage for comment rain, a camera viewfinder, glass cracks, callouts, sound trails, headlines, a curve, a route or an edit timeline. Leave it false for standalone scenes. |

For `tracked-lenses`, track the exact reframed shot with
`video-cutout.py track` and `--scene 1080x1920` as in the generate skill.
Copy the compact output's `fps` and `face` into `track` and set
`overlay` to true. Each sample is [left, top, width, height] in scene
pixels. The first sample belongs to time zero of this shot. Missing
detections may repeat an earlier box. Check the fit on a turn. With no
track, the standalone scene demonstrates the movement on the drawn robot.

No input is downloaded. Check that every named asset exists, loads and
matches the project. The default robot, grid, words, points, count and
samples are illustrations. Replace them before delivery. Always use
recorded motion for a moving app. Photographs and cover frames in this
compiler are stills. For moving subjects, use the family's footage recipe
or layer an overlay on the real clip. Run the normal layout, engine and
delivery checks. Inspect text inside the canvas visually at entry, peak
motion and rest, including with captions and standing marks enabled.
