# bymax-video

Short videos made as a guided procedure: read what was sent, ask what is open,
say what the film will be and what it will cost, then build it, measure it and
hand it over.

```bash
claude plugin install bymax-video@bymax-agent-kit
```

## The one command to remember

```text
/bymax-video:video make a reel about the new workout builder, use recording.mov and take3.mp4
```

`/bymax-video:video` is the entry point and calls the other skills itself:

1. **Reads the material**: probes every file, looks at a frame sheet of each,
   times the words of anything spoken.
2. **Checks the tools**: ffmpeg, the speech model and the render engine on
   this machine; Runway, ElevenLabs and Buzzy among the session's connectors.
3. **Interviews you** about whatever the request left open: goal, platform,
   who is on screen, look, effects, voice, music. Every question comes with
   suggestions written for this film and a recommended one.
4. **Asks permission** before any paid or external tool, with the estimate,
   what leaves the machine and what the film becomes if you say no.
5. **Writes a brief** of the whole film (script, storyboard, sound, tools,
   cost, what was left out and why) and waits for your approval.
6. **Produces and delivers** a file that passed a measured check, with a
   report of what was verified and what was not.

Nothing you asked for is dropped silently: an effect that needs a tool you do
not have, or a paid one, is shown with its options.

## Skills

| Skill | What it does |
| --- | --- |
| `/bymax-video:video [init \| status] [request]` | The director above. `init` writes the brand kit (`.claude/video/brand.json`), `status` lists the films and what each has spent. |
| `/bymax-video:compose` | Builds the film as HTML scenes on a timeline, renders it with a pinned local engine, joins the audio mix, runs the layout checks, draws every frame of a canvas scene to refuse an unfinished one or a text over another, and runs the delivery check, with every frame of a mascot and every enlarged shot reviewed by number: a mascot or a person is placed by what it shows and never sits under a card or a caption, and nothing crowds the brand mark. Holds the house-style starter. |
| `/bymax-video:edit` | Cuts a recording of someone talking: a cut list from the word timings for approval, then cuts on word boundaries, punch-ins and a 9:16 reframe. Never modifies the source. |
| `/bymax-video:clips [find \| cut] <recording>` | Finds the short clips a long recording holds: measures every run of whole sentences that fits the length asked for (opening, pace, pauses), reads the best ones for meaning, shows a shortlist with the reason for each, and cuts only the clips you pick. Each clip then goes through `edit` and `compose`. |
| `/bymax-video:condense [plan \| cut \| batch] <recording, folder or link>` | Condenses a long teaching recording (a masterclass, a course module, a webinar) into the shortest videos that still teach everything it taught, one per topic, together no longer than the length asked for (20 minutes by default). It writes an outline of every teaching point, cuts whole sentences on the transcript, places each cut inside a measured silence where there is one, checks what the rendered video says against what the plan kept, and delivers chapters and subtitles. A plan that drops a point with no stated reason is refused. A long recording is timed in chunks of at most 25 s cut at its silences, each alone, so a speech model that loops or loses its timing spoils one chunk and is caught there. One recording, a folder as a batch that resumes where it stopped, or a direct link to a file. |
| `/bymax-video:setup` | Checks prerequisites for recording, animation or audio and guides installation with approval. |
| `/bymax-video:doctor` | Diagnoses a failed project, source or caption file and prepares a redacted support summary. |
| `/bymax-video:course` | Plans and revises a course, checks Canvas text and panels on every frame, then validates the encoded lesson. |
| `/bymax-video:lesson [record \| plan \| cut \| finish] <recording>` | Edits a screen-recorded lesson into a 16:9 file: a still stretch of dead air is cut and a moving one sped up, the screen zooms on what the voice names, chapters are written for the video page and the file, subtitles are checked for readability, and anything secret on screen is reported. Also gives a recording checklist. |
| `/bymax-video:music [beats \| fit \| snap] <track>` | Fits a track the user may use to the film: tempo, beats and bar starts measured locally, a flat track named so it gets its stops and quiet stretches, the track trimmed so it ends on a bar or repeated bar-exact when it is short, and the cuts outside speech moved onto the nearest beat. |
| `/bymax-video:sound [make \| place] <cue sheet>` | Sound effects from a cue sheet: pop, click, whoosh, riser, hit and ding made locally with no licence question, cues too close together thinned, loud ones over speech flagged, the rest handed to the voice mix. |
| `/bymax-video:transitions [join \| split \| ramp \| shake]` | Transitions in the footage: dissolve, dip, whip, zoom, glitch, slide, wipe, circle and push between two shots; J and L cuts with lip sync kept; eased speed ramps; a camera shake that settles. Every value is bounded before it renders. |
| `/bymax-video:color [measure \| correct \| look \| match \| stabilize]` | Grades from measurements: exposure, contrast, cast and saturation against a phone's range, levels and cast corrected, a LUT the user owns mixed at a strength, a shot matched to another, handheld footage steadied in two passes. |
| `/bymax-video:look [background \| outfit] <take>` | Changes where a person is or what they wear: a cut-out over a new plate (local on a Mac, a key off green, a local model, a provider as the paid fallback), or a generative edit of the take, with the person's agreement, the gate and the audit. |
| `/bymax-video:voice` | Narration in the brand voice (paid, asked first), the time of every spoken word (local), and the mix: voice, ducked music, effects, loudness normalised and measured, with effects that come too close to a word named. |
| `/bymax-video:generate` | Paid generation behind a gate: images, clips, an animated mascot keyed off green, sounds, music, cut-outs. Provider notes for Runway, ElevenLabs and Buzzy. |
| `/bymax-video:reference <video>` | Reads a video sent as a model and writes its breakdown: the hook, the beats, what is said with its times, every cut and on-screen change, the animation points in the catalogue's names, the pacing in numbers. Then maps it onto your product as a blueprint. Local and free. A reference shows a pattern; its words, footage and music are never reused. |
| `/bymax-video:script [reel \| ugc \| vsl]` | Writes the script before anything is recorded: the hook written twice (said and shown) in several kinds, the beats in the order the format needs, every claim with its source, and a check that times the beats and refuses a missing beat, an unsourced figure, a testimonial nobody gave, a list on screen the voice skips or a question the film opens and never answers. A [retention map](skills/script/references/retention.md) ties the opening promise to a benefit for the viewer, a change with a purpose and an answer before the call. Holds the models of a UGC-style ad and of a video sales letter, and the rules on testimonials, disclosure and generated people. |
| `/bymax-video:trends <subject>` | Research of what performs on a subject on TikTok and Instagram: scans sixty videos or more, measures thirty, ranks them by the numbers the pages showed, and reports a shortlist where every video has its link and the measured reason it was chosen; then reads the chosen ones and extracts the patterns. Without a sign-in wherever the platforms allow. Read-only, and a download only when you approve it. |
| `/bymax-video:effects [recommend \| list \| names]` | The catalogue of effects and what each one needs: nothing but the local engine, a cut-out of the person, or a paid generation. |

## The house style

The default film is a vertical reel, 1080×1920 at 30 fps and −14 LUFS: the
presenter's face in a tile beside the app playing inside a phone frame, glass
cards timed to the words, two-word captions with the spoken word lit, and an
end card. Everything a viewer must read sits inside the area Reels, TikTok
and Shorts leave clear, and the picture fills the frame. What a brand keeps
from film to film is kept in the brand kit and followed without asking
again: the brand mark at the top of the clear band, the progress bar under
it, the captions, the end card and how the mascot stands on it. The backdrop is
asked in the interview: a clip generated for the film when a video tool is
reachable (described first, or from your own description), a video you
already have, or the presenter's footage or the brand's artwork, softly
blurred and dimmed so it never draws the eye from the content. It is never a
flat gradient, and never a clip an earlier film used. Any other look or
effect is used when you ask for it.

## Effects

The director recommends effects from the footage, the opening question
and the action to show. It explains what will happen on screen and offers
a quieter edit. Ask `/bymax-video:effects recommend` for suggestions alone.
See the [selection guide](skills/effects/references/selection.md) and
[local motion scenes](skills/compose/references/motion.md) for an offline
comparison and a scene you can build from JSON.

The catalogue groups effects into families. Each row of
the catalogue says what the effect needs (`local`, `matte`, `generated`,
`choice`) and whether it has been rendered with this plugin (`proven`) or is
a build recipe to test-render first (`recipe`).

## What it needs

| Tool | Used for | When missing |
| --- | --- | --- |
| **ffmpeg** with ffprobe | every film | nothing can be made; the tool report prints the install line |
| **whisper.cpp** (`whisper-cli`) and a model | word timings | captions timed by hand, or none; you are asked |
| **Node 22.19+** and **HyperFrames** (Apache-2.0) | scenes, glass, captions, the layout check | asked before install: a pinned release into `.claude/video/engine/`, and a headless browser of about 215 MB on first render |
| **Runway** connector | generated clips and images, the mascot, narration, cut-outs | the effects that need it are listed with their options |
| **ElevenLabs** API, connector or skills | narration, sound effects, music | Runway's speech tools, or your own recording |
| **Buzzy** connector | other video models | optional |

The plugin bundles none of them. Connectors are added and signed in by you;
no key is ever asked for in a chat.

## Helper scripts

The helpers live in `scripts/`. They use the Python 3 standard library,
Node for local motion graphics and, on macOS, Swift for Vision tracking
and cut-outs.

| Script | Does |
| --- | --- |
| `video-tools.py` | reports which local tools are usable |
| `video-eleven.py` | checks a voice, plans narration offline and exports approved speech with timings, a spend record and a reusable cache |
| `video-words.py` | times every spoken word with `whisper-cli`; a prompt file gives it the punctuation and the spelling of names, and an alignment preset times each word by the model's attention |
| `video-motion.cjs` | lists supported effects, makes a local comparison from sample art and compiles an approved scene for HyperFrames, with `motion-scenes.cjs`, `motion-stage.cjs` and `motion-preview.cjs` |
| `video-captions.py` | writes the captions scene from the word timings, in the pop style or the frame style |
| `video-audio.py` | mixes voice, music and effects; joins a mix onto a render; cleans a recorded voice and measures its room noise; measures the effects against the voice and names those that come too close to a word |
| `video-cutout.py` | keys a subject off green to a WebM with alpha; finds foot landings; on macOS cuts a person or an object out of ordinary footage, tracks the body, and audits any cut-out (haze, flicker, old background kept, magnified sheets of head, hands and feet, and with a track the hands through the clip) |
| `video-matte.swift`, `video-track.swift` | the cut-out and the body tracking themselves, run by `video-cutout.py` |
| `video-clips.py` | ranks every run of whole sentences of a long recording that fits a clip length, and cuts the approved clips, one file each |
| `video-transcript.py` | measures the silences of a long recording, times its words chunk by chunk between those silences (with the model's fine alignment when its preset is given), leaves a chunk without words when the speech model only loops in it, and numbers the sentences: a loop is refused, words faster than speech are marked, an unpunctuated stretch is split where the speaker paused, and sound with no words is written into the transcript |
| `video-condense.py` | lists a folder of recordings with the stage of each; turns the kept sentences of a plan into stretches cut inside measured silences on the frame grid, refusing a plan that drops a teaching point unexplained or runs past the target; compares what a rendered video says with what its plan kept |
| `video-health.py` | read-only setup and troubleshooting checks for a selected project and workflow |
| `video-course.py` | renders Canvas lessons with `course-frames.cjs` and `course-layout.js`, then checks the encoded file |
| `video-lesson.py` | finds the dead air of a lesson and whether the screen moves during it, cuts and speeds up the kept segments, eases zooms into the screen, writes chapters for a video page and the file, and checks and rewraps subtitles |
| `video-music.py` | measures a track's tempo, beats and bar starts and how clear the beat is, says when it is as loud from start to end, fits the track to a film so it ends on a bar or repeats bar-exact, and moves cuts onto the beat unless the beat falls inside a spoken word |
| `video-sfx.py` | makes six basic sound effects with ffmpeg, and turns a cue sheet into the effects of the mix plan, thinning cues too close together and flagging loud ones over speech |
| `video-transitions.py` | joins two shots with a bounded transition, makes J and L cuts, eases a speed ramp and adds a settling shake |
| `video-color.py` | measures exposure, contrast, cast and saturation, corrects levels and cast, applies a LUT at a strength, matches a shot to a reference and stabilises in two passes |
| `video-shots.py` | finds the cuts and on-screen changes of a reference video, with a frame per shot and, when asked, the colours that fill its shots |
| `video-script.py` | times the beats of a script and refuses a missing or misplaced beat, a figure with no sourced claim, a testimonial without permission, an item of a list on screen that the voice never names, a question a beat opens and no later beat answers; with `--retention` it also requires the retention map, and checks that the promise is answered before the call |
| `video-layout.py` | measures the visible part of a cut-out over every frame, places it in a lane of the frame, and refuses a layout in which two things of different kinds overlap, something crowds the brand mark or a subject, or a standing mark sits above the clear band |
| `video-frames.cjs` | draws every frame of a film in the engine's browser and refuses one whose canvas drawing stopped at an error or was given a value that is not a number, or that has one text over another |
| `video-trends.py` | ranks a research sample and says in numbers why each video stands out |
| `video-browser.py` | reads platform pages in your own browser on macOS, with a closed set of read-only moves |
| `video-check.py` | measures a finished file, makes a frame sheet, and writes full-size close-ups of neighbouring frames to read before delivery; with a visual plan it prepares and then checks the frame-by-frame review |
| `video-audit.py` | the frame-by-frame review itself, run by `video-check.py`: writes a numbered crop of every planned frame, flags a shot enlarged past its pixels, and refuses a review with a frame undecided or made for another file, plan or set of crops |
| `video-ledger.py` | records approvals and spends of paid tools |

## Limits, stated plainly

- The agent does not hear. Loudness is measured; how a film sounds is yours
  to confirm.
- Effects marked `recipe` have not been rendered by this plugin yet and are
  test-rendered before a film depends on them.
- A real person's face and voice are used only from material you supply, as
  that person. Mocked comments, chats, calls and headlines are never styled
  as real ones.
- Research reads what the platforms' pages showed on one day, in one region:
  it is a measured sample, never "the most viral in the world". Automated
  reading is restricted by the platforms' terms; each run is small, read-only
  and asked for.
- Nothing is published or uploaded for you. Posting the film is your act.

## Codex

The same procedures are in the Codex package as `bymax-video`,
`bymax-video-compose`, `bymax-video-edit`, `bymax-video-clips`, `bymax-video-condense`,
`bymax-video-lesson`, `bymax-video-course`, `bymax-video-setup`, `bymax-video-doctor`, `bymax-video-music`, `bymax-video-sound`,
`bymax-video-transitions`, `bymax-video-color`, `bymax-video-look`,
`bymax-video-voice`,
`bymax-video-generate`, `bymax-video-effects`, `bymax-video-reference`,
`bymax-video-script` and `bymax-video-trends`. Connectors differ by host:
the access check reads whatever the Codex session lists.
