---
name: bymax-video-clips
description: "Turn one long recording into several short clips: time every word locally, measure every run of whole sentences that fits the length asked for, read the best ones for meaning, show a shortlist with the reason for each, and cut only the clips the user approved. Never modifies the source and never joins two moments without the user's yes."
---

# Bymax Video Clips

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/clips/SKILL.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. A connector (Runway, ElevenLabs, Buzzy) counts as reachable only when its tools are in this Codex session's own tool list; never reach a provider another way, and never spend without the approval the source requires.
