---
name: bymax-video-condense
description: "Condense a long teaching recording (a masterclass, a course module, a webinar) into the shortest videos that still teach every point, one per topic and together no longer than the length asked for: time the words locally in short chunks cut at measured silences, write an outline of every teaching point, keep whole sentences in order, place each cut inside a measured silence where there is one, check what the result says against the plan, and deliver chapters and subtitles. Works on one recording, a folder as a resumable batch, or a direct link. Never modifies the source and never drops a teaching point without a stated reason."
---

# Bymax Video Condense

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/condense/SKILL.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. Where the source hands a recording of a batch to a subagent, use one only when this Codex session can start one; otherwise process one recording per turn.
