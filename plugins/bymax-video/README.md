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
| `/bymax-video:compose` | Builds the film as HTML scenes on a timeline, renders it with a pinned local engine, joins the audio mix, runs the layout checks and the delivery check: a mascot or a person is placed by what it shows and never sits under a card or a caption, and nothing crowds the brand mark. Holds the house-style starter. |
| `/bymax-video:edit` | Cuts a recording of someone talking: a cut list from the word timings for approval, then cuts on word boundaries, punch-ins and a 9:16 reframe. Never modifies the source. |
| `/bymax-video:voice` | Narration in the brand voice (paid, asked first), the time of every spoken word (local), and the mix: voice, ducked music, effects, loudness normalised and measured. |
| `/bymax-video:generate` | Paid generation behind a gate: images, clips, an animated mascot keyed off green, sounds, music, cut-outs. Provider notes for Runway, ElevenLabs and Buzzy. |
| `/bymax-video:reference <video>` | Reads a video sent as a model and writes its breakdown: the hook, the beats, what is said with its times, every cut and on-screen change, the animation points in the catalogue's names, the pacing in numbers. Then maps it onto your product as a blueprint. Local and free. A reference shows a pattern; its words, footage and music are never reused. |
| `/bymax-video:script [reel \| ugc \| vsl]` | Writes the script before anything is recorded: the hook written twice (said and shown) in several kinds, the beats in the order the format needs, every claim with its source, and a check that times the beats and refuses a missing beat, an unsourced figure, a testimonial nobody gave or a list on screen the voice skips. Holds the models of a UGC-style ad and of a video sales letter, and the rules on testimonials, disclosure and generated people. |
| `/bymax-video:trends <subject>` | Research of what performs on a subject on TikTok and Instagram: scans sixty videos or more, measures thirty, ranks them by the numbers the pages showed, and reports a shortlist where every video has its link and the measured reason it was chosen; then reads the chosen ones and extracts the patterns. Without a sign-in wherever the platforms allow. Read-only, and a download only when you approve it. |
| `/bymax-video:effects [list \| names]` | The catalogue of effects and what each one needs: nothing but the local engine, a cut-out of the person, or a paid generation. |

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
| **ElevenLabs** connector or skills | narration, sound effects, music | Runway's speech tools, or your own recording |
| **Buzzy** connector | other video models | optional |

The plugin bundles none of them. Connectors are added and signed in by you;
no key is ever asked for in a chat.

## Helper scripts

Python 3, standard library only, in `scripts/`, and Swift programs that
`video-cutout.py` runs on macOS with the system's own Vision models:

| Script | Does |
| --- | --- |
| `video-tools.py` | reports which local tools are usable |
| `video-words.py` | times every spoken word with `whisper-cli` |
| `video-captions.py` | writes the captions scene from the word timings, in the pop style or the frame style |
| `video-audio.py` | mixes voice, music and effects; joins a mix onto a render; cleans a recorded voice and measures its room noise |
| `video-cutout.py` | keys a subject off green to a WebM with alpha; finds foot landings; on macOS cuts a person or an object out of ordinary footage, tracks the body, and audits any cut-out (haze, flicker, old background kept, magnified sheets of head, hands and feet, and with a track the hands through the clip) |
| `video-matte.swift`, `video-track.swift` | the cut-out and the body tracking themselves, run by `video-cutout.py` |
| `video-shots.py` | finds the cuts and on-screen changes of a reference video, with a frame per shot and, when asked, the colours that fill its shots |
| `video-script.py` | times the beats of a script and refuses a missing or misplaced beat, a figure with no sourced claim, a testimonial without permission, an item of a list on screen that the voice never names, a question a beat opens and no later beat answers |
| `video-layout.py` | measures the visible part of a cut-out over every frame, places it in a lane of the frame, and refuses a layout in which two things of different kinds overlap, something crowds the brand mark or a subject, or a standing mark sits above the clear band |
| `video-trends.py` | ranks a research sample and says in numbers why each video stands out |
| `video-browser.py` | reads platform pages in your own browser on macOS, with a closed set of read-only moves |
| `video-check.py` | measures a finished file, makes a frame sheet, and writes full-size close-ups of neighbouring frames to read before delivery |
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
`bymax-video-compose`, `bymax-video-edit`, `bymax-video-voice`,
`bymax-video-generate`, `bymax-video-effects`, `bymax-video-reference`,
`bymax-video-script` and `bymax-video-trends`. Connectors differ by host:
the access check reads whatever the Codex session lists.
