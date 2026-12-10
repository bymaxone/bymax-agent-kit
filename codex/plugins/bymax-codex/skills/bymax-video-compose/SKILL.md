---
name: bymax-video-compose
description: "Build and render a short video from an approved brief: HTML scenes on a timeline, a pinned local render engine, the audio mix joined afterwards, the layout checks and the delivery check. Holds the house style: presenter beside the app in a phone frame, glass cards, word captions, end card."
---

# Bymax Video Compose

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/compose/SKILL.md) and only the references it routes to. In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. A connector (Runway, ElevenLabs, Buzzy) counts as reachable only when its tools are in this Codex session's own tool list; never reach a provider another way, and never spend without the approval the source requires. The starter project is the bundled `references/upstream/bymax-video/skills/compose/starter/`. Install the render engine under `.bymax/codex/video/engine/` only after the user agrees, and never run the engine commands the source forbids.
