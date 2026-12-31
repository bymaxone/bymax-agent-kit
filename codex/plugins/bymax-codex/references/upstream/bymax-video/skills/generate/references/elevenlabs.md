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
the chat, never print one, and never read one from a file. The one direct
route to the API is `video-eleven.py` below, which reads the key from where
the user stored it.

When the connector answers an estimate before spending, read it into the
permission question. Ask for one take when one take was approved, never repeat
a job that is still running, and read the price of the finished generation
into the ledger.

## Narration through the API

`video-eleven.py` narrates reviewed sections and returns the time of each word
in the same reply, so the words are not timed again. It needs Python 3.10+,
ffmpeg and a key the user configured: on macOS the Keychain item
`one.bymax.video.elevenlabs` of the current user, elsewhere the variable
`ELEVENLABS_API_KEY`. The key needs only Voices (read) and Text to Speech.
The connector and the API can be billed differently: compare the cost of the
same text and model before choosing one, and never generate a section on both
unless the user asked for the comparison.

The job is a JSON file outside the product's source:

| Field | Holds |
| --- | --- |
| `voice_id`, `model_id` | the approved voice and `eleven_v4` or `eleven_multilingual_v2` |
| `sections` | one string per reviewed section, written as the captions show it |
| `pronunciation` | optional: a printed phrase and the form that is sent to be spoken |
| `dictionaries`, `dictionary_language` | optional, `eleven_v4` only: ElevenLabs pronunciation dictionaries, each with `pronunciation_dictionary_id`, `version_id` and the `terms` that call for it, and the text's language as an ISO 639-1 code |
| `voice_settings`, `take` | optional: the provider's settings, and a number raised only when the user approved another performance of the same text |

Captions come from `sections` as written, so an audio tag such as `[whispers]`
would show in them.

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-eleven.py" <action> <job.json> --work <film>
```

`<film>` is the film's folder: approvals and spends go to its `ledger.json`
and the paid replies to its `cache/`. Write nothing else to that
ledger while a render runs.

1. `status` says whether the voice can read on the model. When it cannot, ask
   the user; never substitute a voice.
2. `plan` runs offline. It prints the purpose, how many sections the cache
   already holds, the ones with an unsettled earlier charge, and an estimate
   of one credit per character, which is a spending limit and not a quote.
3. After the user's yes, record it with `video-ledger.py approve
   <film>/ledger.json --request <approval.json>`: tool `elevenlabs`, the
   printed purpose, unit `credits`, the estimate and the words of the answer.
   A change to the job changes the purpose and needs a new approval.
4. `render`, with `--approval <line> --out <new folder>` added, buys
   only what the cache lacks and saves each reply before processing it. A
   call with no saved reply leaves a reserved spend, and the script refuses
   to buy that section again under any approval. Read the account's history,
   tell the user what it shows, and pass `--checked <key>` with the key the
   refusal prints once they agree to buy it. The lost call counts against
   its approval, so an estimate with no room for it needs a new one. Remove
   a leftover `.eleven.lock` folder only when no render is running.
5. Read `qa.json` and its warnings, compare long gaps with the script and
   check the last word. `voz.wav` is the narration (decoded from MP3),
   `words.json` its word times and `aula.srt` its subtitles.

## Choosing

| Need | Use |
| --- | --- |
| narration in a voice already saved in the brand kit | the provider and model saved with it, so the voice stays the same between films |
| a new voice | search by language and tone, offer three, the user listens and picks |
| word timings | those `video-eleven.py` returned with the narration; for any other audio, the local speech model first (free, private); ElevenLabs speech-to-text when the local model is missing and the user approves sending the audio |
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
