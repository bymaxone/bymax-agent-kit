---
name: bymax-video-voice
description: "The sound of a video: narration in the brand voice through a paid connector (asked first), the time of every spoken word with a local speech model, and one ffmpeg mix with ducked music, normalised and measured."
---

# Bymax Video Voice

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/voice/SKILL.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. A connector (Runway, ElevenLabs, Buzzy) counts as reachable only when its tools are in this Codex session's own tool list; never reach a provider another way, and never spend without the approval the source requires. State in the report that the audio was measured and not listened to.
