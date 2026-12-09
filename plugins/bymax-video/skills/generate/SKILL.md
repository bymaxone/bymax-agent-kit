---
name: generate
description: 'Generated media for a video through the connectors this session has (Runway, ElevenLabs, Buzzy): images, clips, an animated mascot on a keyable background, narration, sound effects, music, and cutting a person out of footage. Every call is gated: the connector is checked first, the use and its estimate are approved by the user and recorded before the call, the spend is recorded after it, and a failed call is read before any retry. Holds the provider references and the green-screen cut-out script. Usually invoked by /bymax-video:video or another video skill; on its own it asks what it needs. Triggers: "generate a clip", "generate an image for the video", "animate the mascot", "remove the background of the video", "gerar um clipe", "animar o mascote", "remover o fundo do vídeo", "usar o runway", "/bymax-video:generate".'
user-invocable: true
argument-hint: "[image | clip | mascot | cutout | sound | music] [what to make, and the film folder]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - ToolSearch
---

# Generate — paid media, behind a gate

Generation costs the user money and most providers keep it when a call
fails. This skill exists so that every paid call is one the user chose, with
an input that was checked before it was sent.

The generation tools are deliberately absent from this skill's
pre-approved tools: the session asks the user at the call as well, and that
prompt is part of the gate, not an obstacle to remove.

## The gate, before every call

1. **Reachable.** The connector's tools are in this session and its
   read-only account call answers
   (`/bymax-video:video`, `references/tool-access.md`). An absent connector is
   reported with how the user adds it (the provider reference below); it is
   never reached another way.
2. **Approved.** The film's `ledger.json` has an approval line for this use.
   With none, ask: what will be made, on which tool and model, the estimate
   read from the tool, what is uploaded, and what the film does without it.
3. **Checked input.** The prompt, the start frame, the aspect ratio and the
   duration are read back against the brief before sending
   (`references/runway.md` lists the inputs that have cost a wasted call).
4. **Recorded.** After the call, record the spend, the provider's task id
   and whether it failed.
5. **Looked at.** Download the result into the film's folder and look at it:
   a frame sheet for a clip, the image itself, a word timing for speech. A
   result that misses the brief is described to the user with a
   recommendation; a second generation is a second spend and is asked when it
   would pass the estimate.

## Provider routing

| Need | First choice | Read |
| --- | --- | --- |
| an image, a clip from an image or a prompt, a mascot pose | Runway | `references/runway.md` |
| cutting a person out of footage, frame by frame | the local model of the render engine when time allows, Runway when it does not | `references/runway.md`, and `/bymax-video:compose` for the local command |
| narration, sound effects, music, cleaning a voice | ElevenLabs, directly or through Runway's speech tools | `references/elevenlabs.md` |
| a clip on a video model Runway does not offer | Buzzy | `references/buzzy.md` |

"First choice" is where the references were measured. When the user names a
provider, use that one.

## The mascot on a keyable background

A character that moves over the film's own scenes is generated on a flat
colour and keyed out here, which is free and repeatable; a generated clip
with the film's background baked in cannot be re-timed or re-placed.

1. A still of the pose on a flat pure green background, full body, feet
   visible, nothing green on the character. A character that wears green
   goes on flat pure blue instead, and nothing on it may be that blue.
   Generated or supplied.
2. A clip from that still (`references/runway.md`, "A clip from a still").
3. Key it:

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-cutout.py" key <green clip> --out <film>/project/assets/<name>.webm
   ```

   Pass `--colour` with the background's colour read from a corner of the
   generated clip, not the colour that was asked for: a generator shifts it
   (a still on `0x00B140` came back as `0x04B044`). The spill it removes
   follows that colour, green or blue.

   The result is a WebM with an alpha channel that the render engine plays
   over any scene. Look at a frame over a dark and a light backdrop: a green
   fringe means a lower `--similarity` cut too little or the character
   carries green; a hole in the character means it cut too much. White and
   grey parts (shoes, teeth, eyes) are the first to go half transparent,
   and it only shows over a dark backdrop: when they pick up the backdrop's
   colour, key again with `--similarity 0.13 --blend 0.04`.
4. For a character that runs or walks, find when its feet land:

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-cutout.py" strikes <film>/project/assets/<name>.webm --out <film>/project/assets/<name>-strikes.json
   ```

   Each landing has a time and a horizontal position (a fraction of the
   clip's width). **It is a candidate list.** The script reads the outline's
   contact with the ground and cannot tell two feet apart when they overlap.
   Check the times against a frame sheet of the clip, and where they are
   wrong write the frames you read by eye instead. A marker timed to a
   landing uses this file, never a fixed rhythm.
5. A loop needs a start and an end frame where the pose matches; pick them on
   the frame sheet and cut the clip there before keying.

## Backdrop footage

A film's backdrop is made for that film: footage another film used is not
generated again from the same prompt nor copied over. The scene is the one
the user approved in the interview (`/bymax-video`, `references/interview.md`,
"Suggesting the backdrop"): their own description when they gave one, with
only what the generator needs added.

- The prompt names a subject with no face to get wrong (a silhouette, a
  runner from behind or from above, hands, a place), the light, the camera
  move, and "no text, no captions, no watermark, no logos".
- Look at a frame sheet before using it. A generator asked for 9:16 can
  return a landscape scene turned on its side inside a vertical file: turn
  it with ffmpeg's `transpose` and crop to 9:16.
- One landscape clip gives two vertical framings for free: the subject, and
  the scenery beside it. Slow it to the length of the beats with frame
  blending (`minterpolate=mi_mode=blend`) instead of generating a longer one.
- The softness the interview settled is applied when the clip is prepared
  for the film (`/bymax-video:compose`, `references/house-style.md`,
  "Backdrop"), not asked of the generator: a sharp source can be softened,
  a blurred one cannot be recovered.

## A real person

- Footage of a real person is edited only as that person: cut, framed,
  colour-corrected, cut out from the background.
- Changing what a real person wears, where they stand or what they say with a
  generative model alters their likeness. Do it only when the user asks for it
  and states that the person agreed, say in the brief that the result is
  unstable and costly, and show the result before it goes into the film.
- No generated presenter is passed off as a real one, and no voice is cloned
  from a recording without the speaker's stated agreement.

## Report

What was generated, on which tool and model, the task ids, the files, what
the ledger says was approved and spent, what failed and why, and what was
uploaded to each provider.
