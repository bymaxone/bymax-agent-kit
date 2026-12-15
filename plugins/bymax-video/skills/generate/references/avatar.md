# Avatar: the user presenting, from their own face and voice

A presenter avatar is the user's own likeness speaking a script they did not
film. Two providers were read on 2026-12-15, each through its own connector.
Prices and limits move: read them from the provider's page before the
estimate, never from this file.

| | HeyGen | Hedra |
| --- | --- | --- |
| What it makes | a digital twin trained on 15 to 600 s of the user's own footage (about 2 min recommended, 1080p, facing the camera, clean audio) | a talking character from one still picture and an audio file |
| Consent | a consent clip recorded by the person filmed, from their own account | the user states the picture is theirs; the provider does not check it |
| Connector | `claude mcp add --transport http -s user heygen https://mcp.heygen.com/mcp/v1/`, then `/mcp` to sign in; in Codex, HeyGen's own plugin | `claude mcp add --transport http hedra https://mcp.hedra.com`; in Codex, `codex mcp add hedra --url https://mcp.hedra.com` |
| Billing | the plan's credits (the connector spends the same credits as the web app) | the plan's credits |
| Portuguese | listed for lip sync; quality not measured here | follows the audio it is given; not measured here |

The user adds and authorizes the connector. This plugin bundles neither and
never reaches either provider another way.

## Rules

- **Only the user's own face and voice, or a person who agreed.** The twin
  is made from footage of the person who records the consent clip. A face or
  a voice taken from someone else's video is refused, whoever asks.
- **The gate holds.** Every avatar render is a paid call: the approval line,
  the estimate read from the tool, what is uploaded (the footage, the
  picture, the script, the audio).
- **The voice comes first.** Narrate the script with the user's approved
  voice (`/bymax-video:voice`, a cloned voice when they have one), time its
  words, then send that audio to the avatar. The captions and the cuts follow
  the same word timing.
- **Disclose.** A film with an avatar presenter says so in its description
  or on screen when the platform asks for AI disclosure; the report reminds
  the user.

## Audit

Read the result like a clip (`picture-audit.md`): full-size close-ups of the
mouth on plosives (p, b, m), of the hands when they move, and of the eyes in
the first and last second. Mouth movement out of step with a word is
measured against the word timing of the audio sent. A defect is shown to the
user with the crop before a second, paid render is asked.
