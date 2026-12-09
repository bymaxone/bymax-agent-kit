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
| change what is in an existing clip | `edit_video` |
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
