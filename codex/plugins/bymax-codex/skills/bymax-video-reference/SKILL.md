---
name: bymax-video-reference
description: "Read a video sent as a model and write a breakdown a new film can be built from: the hook, the beats, what is said with its times, every cut and on-screen change, the animation points in the effects catalogue's names, the pacing in numbers; then a blueprint for the user's own product. Local and free. A reference shows a pattern; its words, footage, art and music are never reused."
---

# Bymax Video Reference

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/reference/SKILL.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. Where the source names `/bymax-video:<name>`, read the entrypoint `bymax-video-<name>` of this package (`bymax-video` for the director).
