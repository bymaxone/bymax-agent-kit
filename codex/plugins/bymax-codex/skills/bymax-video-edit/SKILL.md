---
name: bymax-video-edit
description: "Cut a recording of someone talking: time every word locally, propose a cut list for approval, cut on word boundaries with short audio fades, add punch-ins, reframe to 9:16, then hand over for captions and cards. Never modifies the source file."
---

# Bymax Video Edit

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/edit/SKILL.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. A connector (Runway, ElevenLabs, Buzzy) counts as reachable only when its tools are in this Codex session's own tool list; never reach a provider another way, and never spend without the approval the source requires.
