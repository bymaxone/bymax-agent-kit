---
name: bymax-video-music
description: "Fit a track the user may use to a film: measure its tempo, beats and bar starts, trim it to end on a bar or repeat it bar-exact, and move the cuts outside speech onto the beat. Never takes music from a website, a video or a streaming service."
---

# Bymax Video Music

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/music/SKILL.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. A connector (Runway, ElevenLabs, Buzzy) counts as reachable only when its tools are in this Codex session's own tool list; never reach a provider another way, and never spend without the approval the source requires.
