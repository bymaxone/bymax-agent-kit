---
name: look
description: 'Changes where a person is or what they wear in their own footage, by the cheapest route that passes the audit: a new background behind a cut-out of the person (local on a Mac, local model elsewhere, a clean key when the take is on green, a provider''s removal as the paid fallback), or new clothes or a new place by a generative edit of the take (Runway Aleph by key frames or by prompt), or a cheaper still of the new look driven by the take''s motion with its original sound kept. It asks the person''s agreement first, gates every paid call, audits every cut-out, and warns about matting models whose licence forbids commercial use. Usually invoked by /bymax-video:video; on its own it asks what it needs. Triggers: "change the background", "remove the background", "put me in another place", "change my clothes", "change the outfit", "trocar o fundo", "remover o fundo", "trocar de roupa", "mudar a roupa", "/bymax-video:look".'
user-invocable: true
argument-hint: "[background | outfit] [the take] [the new place or the new clothes]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Look: another place or other clothes, with the same person

Two requests sound alike and are built very differently. A new background is
a composite: the person cut out and placed over a new plate, cheap and
local. New clothes, or a place the person moves through, is a generative
edit of the take: paid, uploaded, and unstable on faces. This skill picks
the route, says what it costs, and checks the result.

## Laws

1. **The person agrees.** Changing a real person's surroundings by a
   composite needs the user's request. Changing their clothes, or their
   place by a generative model, alters their likeness: only on the user's
   request with that person's agreement stated (`/bymax-video:generate`, "A
   real person").
2. **The cheapest route that passes.** Local and free first; a paid call
   only when the local route failed its audit or cannot do the change, and
   always through the gate (`/bymax-video:generate`, "The gate, before
   every call"), which says the footage will be uploaded.
3. **Audited before it is used.** A cut-out passes `video-cutout.py audit`
   and its sheets are read; a generated clip is compared with the take
   (size, frame rate, length, the face) before it is cut in.
4. **Licences are read.** A matting model the user would have to install is
   offered with its name, source, size and licence, never installed unasked.
   A model licensed for non-commercial use (several popular video matting
   models are) cannot make a film that sells something; a GPL or AGPL model
   is used as a separate program, never copied into the kit or the user's
   product.
5. **The take is never touched.** Every result is a new file.

## Ask

Which change (background, clothes, both), on which shots, and from what: a
photo or clip of the new place the user owns, a generated plate (paid), or
a description. Suggest the route below with its cost before anything runs.

## A new background

| Route | Cost | When |
| --- | --- | --- |
| `video-cutout.py key` | free | the take is on green or blue; the cleanest edge, prefer it when the take can still be shot that way |
| `video-cutout.py person` | free, local, a Mac | the default on a Mac |
| the render engine's local model | free after a one-time download the user approves | a machine that is not a Mac |
| a provider's background removal | paid, uploads the take | the local routes failed the audit |

The commands, the audit and what a cut-out does not carry are in
`/bymax-video:generate`, `references/cutout.md`. Then:

1. Make or get the plate. A generated plate is a paid still or clip with
   the gate, asked for at the take's size, with the light coming from the
   same side as in the take.
2. Measure both with `/bymax-video:color` and match the plate to the take
   (exposure and cast), not the other way around.
3. Compose with the `background-swap` effect (`/bymax-video:effects`), or as
   a static backdrop: plate, then the cut-out, a soft shadow under the
   feet, the plate a little blurred like a real backdrop.

## New clothes, or a place the person moves through

| Route | Cost | Keeps | When |
| --- | --- | --- | --- |
| a generative edit of the take, guided by key frames | the highest; billed by the second, source 2 to 30 s | the person, the motion, the camera | clothes or place must change while the person moves and talks |
| a generative edit guided by a prompt alone | several times cheaper; source up to 15 s | the same, less control | a short shot, a simple change |
| a still of the new look driven by the take's motion | cheaper; keeps the take's sound | the gestures and the voice | a talking head that stays in frame |

The first two are `edit_video` (`/bymax-video:generate`,
`references/runway.md`, "Changing what is in a take"). The third makes a
still of the person in the new clothes or place (a generated image from a
frame of the take, paid), then animates it with a motion-control video
model driven by the take, keeping its original sound; read the provider's
model list for one that offers this (on 2026-12-14, Buzzy listed
`kling-motion-control`). Lip sync and hands are where it fails: watch a
frame sheet of the mouth and the hands before it is used.

For every generated route: one shot first, shown to the user, before the
rest; read the result's size and frame rate before cutting it in; cut back
to the original on a word, as `scene-swap` does (`/bymax-video:effects`).

## Report

The route chosen and why, what was uploaded and to which provider, what the
ledger says was approved and spent, the audit numbers and what the sheets
showed, and what was not checked by eye.

## Taste

- A background change that the viewer notices should be part of the story
  (a reveal, a before and after); a quiet one should match the light so
  well that nobody notices.
- The cheapest convincing outfit change is often a real second take in the
  other clothes, cut on a word. Say so before spending on a generation.
