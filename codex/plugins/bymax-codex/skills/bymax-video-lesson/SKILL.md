---
name: bymax-video-lesson
description: "Edit a screen-recorded lesson or tutorial into a 16:9 file: cut still dead air, speed up moving dead air, zoom into what the voice names, write chapters for a video page and the file, check and rewrap subtitles, and report anything secret on screen. Every plan is approved before it is cut, and the source is never modified."
---

# Bymax Video Lesson

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/lesson/SKILL.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. A connector (Runway, ElevenLabs, Buzzy) counts as reachable only when its tools are in this Codex session's own tool list; never reach a provider another way, and never spend without the approval the source requires.
