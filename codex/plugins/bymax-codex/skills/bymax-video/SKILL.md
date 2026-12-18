---
name: bymax-video
description: "The one entry point for making a short video: read the material, check which tools the session can reach, recommend visual effects for the footage with plain-language alternatives, interview the user about whatever is open, ask permission before any paid or external tool, write a brief of the whole film for approval, then route to the other video skills and deliver a measured file. Default film: a 9:16 reel with the presenter beside the app, glass cards, word captions and an end card."
---

# Bymax Video

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/video/SKILL.md) and only the references it routes to. In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. A connector (Runway, ElevenLabs, Buzzy) counts as reachable only when its tools are in this Codex session's own tool list; never reach a provider another way, and never spend without the approval the source requires. Where the source invokes `/bymax-video:<name>`, read the entrypoint `bymax-video-<name>` of this package.
