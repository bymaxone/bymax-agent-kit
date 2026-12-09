# ElevenLabs

Voices, sound effects, music and voice clean-up. Two ways reach it, and the
session's tool list says which one this user has.

## Through Runway

Runway's `generate_speech`, `generate_sound_effect` and `generate_music`
offer ElevenLabs models among others, on the Runway balance. Nothing else is
needed when the Runway connector is present. `search_voices` lists voices
with their language and description.

Measured on narration in Brazilian Portuguese: the `eleven_v4` speech model
reads a script naturally; a brand name in another language is pronounced
right only when it is written phonetically in the script (the brand kit's
`spoken_name`), with the caption mapped back to the real spelling by the
word timing script.

## Directly

| What | Where |
| --- | --- |
| ElevenLabs' own connector | a remote MCP server at `https://api.elevenlabs.io/v1/mcp`, added by the user in the app's connector settings or with `claude mcp add --transport http elevenlabs https://api.elevenlabs.io/v1/mcp`, then authorized by them |
| ElevenLabs' own agent skills | the `elevenlabs/skills` repository (MIT): `text-to-speech`, `speech-to-text`, `sound-effects`, `music`, `voice-isolator`. Installed by the user; they read an API key from the environment |

This plugin bundles neither. When the user has them, use them as their own
instructions say. An API key is the user's to configure: never ask for one in
the chat, never read one from a file to call the API yourself.

## Choosing

| Need | Use |
| --- | --- |
| narration in a voice already saved in the brand kit | the provider and model saved with it, so the voice stays the same between films |
| a new voice | search by language and tone, offer three, the user listens and picks |
| word timings | the local speech model first (free, private); ElevenLabs speech-to-text when the local model is missing and the user approves sending the audio |
| a noisy recording | voice isolation, asked first: it uploads the recording |
| a sound effect or a music bed | generate the shortest length the film needs; a bed is instrumental unless the brief says otherwise |

## Rules

- A voice is a real or a designed voice from the provider's library. Cloning
  a person's voice from a recording needs that person's stated agreement, and
  the user is the one who states it.
- The same gate as every paid call: approved and recorded before, spend
  recorded after, result checked (duration, word timing against the script)
  before it enters the mix.
- You do not hear the result. Say so when you hand it over.
