---
name: bymax-video-generate
description: "Paid generation for a video behind a gate: images, clips, an animated mascot keyed off green, sounds, music and cut-outs through the connectors the session has (Runway, ElevenLabs, Buzzy), each call checked, approved and recorded."
---

# Bymax Video Generate

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/generate/SKILL.md) and only the provider reference it routes to. In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. A connector (Runway, ElevenLabs, Buzzy) counts as reachable only when its tools are in this Codex session's own tool list; never reach a provider another way, and never spend without the approval the source requires.
