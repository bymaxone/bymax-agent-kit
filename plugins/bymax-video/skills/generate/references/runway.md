# Runway

Reached through the Runway connector (`mcp__runway__*` tools). The tool list
and each tool's own schema are the authority on models, parameters and
prices: they change, and nothing here replaces reading them at the call.

## Adding it

The user adds the Runway connector in the app's connector settings and signs
in there. Nothing is installed by this plugin and no key is typed into a
chat.

## Which tool

| Need | Tool |
| --- | --- |
| who is signed in, the balance, the plans | `whoami`, `show_plans_and_credits` (read-only: the only calls allowed as a probe) |
| send a local file to Runway once and reuse it | `init_upload` then `complete_upload`; pass the returned asset to each later call |
| an image from a prompt or from reference images | `generate_image` |
| a clip from a still or a prompt | `generate_video` |
| change what is in an existing clip (clothes, place, an object) | `edit_video` ("Changing what is in a take") |
| cut the background out of a clip / an image | `remove_video_background` / `remove_image_background` |
| narration, a sound effect, music | `generate_speech`, `generate_sound_effect`, `generate_music` |
| find a voice | `search_voices` |
| split voice from music in a recording | `separate_audio` |
| more pixels | `upscale_video`, `upscale_image` |
| the state and the result of a call | `get_task` |

When the connector's own instructions route a request to a skill of its own
(`get_skill`), follow them.

## A clip from a still

Three inputs have each cost a wasted generation:

| Input | The failure | Do this |
| --- | --- | --- |
| aspect ratio | With the ratio left automatic, a square still came back as a 16:9 clip, cropped. | Pad the still to the film's ratio (9:16) on the flat background colour before uploading, and set the ratio explicitly. |
| background | A character generated on a scene cannot be re-placed or re-timed. | Flat pure green behind the character in the still, and the prompt says the background stays a flat solid green with no shadow, no floor line and no camera move. |
| the pose | A prompt that only says "running" returned a stride that contradicted the script's point. | Describe the pose the script needs in body terms (where the foot lands relative to the hip, the lean, the arm swing) and check the still before paying for the clip. |

Also: ask for the shortest duration the scene needs, a locked camera, and a
motion that can loop when the scene holds longer than the clip.

## Changing what is in a take

`edit_video` redraws a clip that already exists: other clothes, another
place, an object added or removed, while the person and their motion stay.
It is what `scene-swap` is built with. It alters a real person's likeness,
so it runs only on the user's request with that person's agreement stated,
and it uploads the footage, so the permission question says both.

Read the tool's own schema for the models this workspace offers; two kinds
have been seen, and they are asked for differently:

| Kind | How it is asked | Limits and price, as read on 2026-12-09 |
| --- | --- | --- |
| guided by key frames (the tool's default model) | Three stages: candidates for an edited key frame, one of them shown to the user and chosen, then the clip. | Source of 2 to 30 s, up to 1080p and 30 fps, at most ten cuts; billed by the second, with a minimum charge a short clip stays under. |
| guided by a prompt alone | One call: the clip and a sentence. | Source up to 15 s; billed by the second, several times cheaper. |

Those numbers move: the estimate comes from the tool at the call, before the
permission question.

1. **Cut the take first.** Send only the seconds that change, trimmed on the
   frame where the film will cut. A second not sent is a second not paid
   for and not redrawn.
2. **Say what changes and what stays.** One change a call ("the white tank
   top becomes a black leather jacket"), then the list of what must not
   move: the person, the face, the pose and the motion, the other clothes,
   the background, the light.
3. **Read what came back before using it.** One measured run (a 3 s take of
   1080x1920 at 30 fps, the prompt-guided model): the clip returned at
   704x1248 and 24 fps with no sound, the jacket in place on every frame,
   face, background and light kept, and the motion matching the take frame
   for frame (compared at shifts of up to three frames either way, the match
   was best at none). The shorts, which were to stay, came back a shade lighter.
   Expect a smaller frame, another rate and small changes outside the
   request, and look for them.
4. **Bring it back to the take.** Resample to the take's rate and size
   before the cut (`fps=30,scale=1080:1920:flags=lanczos`), or pay for
   `upscale_video` when the softer picture shows beside the original. The
   sound is the take's own: the edited clip's is never used.
5. **Cut on a word, on the same frame.** Because the motion is kept, frame
   N of the take is followed by frame N+1 of the edit and the body does not
   jump. A hard cut on the stressed word, with a sound, reads as the swap;
   a dissolve shows two bodies.
6. **Audit the cut.** Lay the frames each side of every cut, and the same
   frames of both clips one over the other, into a sheet and read it: the
   pose continues, the face is the same person, nothing that was to stay
   has moved. A face that drifted is a failed edit, not a detail.

Several changes in one film (three outfits, three places) are several calls
on separate pieces of the take, each approved with its price. The same
person in every piece is checked piece against piece, not only against the
take.

## Cutting a person out

`remove_video_background` returns the subject with transparency. It uploads
the footage, so the permission question says so. The local alternative is the
render engine's own model (`/bymax-video:compose`, `references/hyperframes.md`):
free, private, and slow on a machine without a GPU. Offer both with the trade.

## Prices and failures

- Read the estimate from the tool before the permission question. When the
  tool gives none, state the balance and say the price is unknown.
- A failed or moderated task is recorded in the ledger. Read its reason
  through `get_task` before changing anything.
- Results are served from signed links. Download each result into the film's
  folder at once: a link copied without its query string does not open, and
  links expire.
