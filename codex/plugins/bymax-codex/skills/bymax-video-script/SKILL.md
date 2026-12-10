---
name: bymax-video-script
description: "Write the script of a short video, a UGC-style ad or a video sales letter before anything is recorded: several hooks of different kinds, each as the words said and the words shown, the beats in the order the format needs, and every claim with its source. A bundled command times the beats and refuses a missing or misplaced beat, a figure with no sourced claim, a testimonial without permission, or a question the film opens and never answers. Nothing is invented as fact."
---

# Bymax Video Script

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/script/SKILL.md) and, as it routes, [hooks](../../references/upstream/bymax-video/skills/script/references/hooks.md), [retention](../../references/upstream/bymax-video/skills/script/references/retention.md), [the UGC-style ad](../../references/upstream/bymax-video/skills/script/references/ugc.md), [the sales letter](../../references/upstream/bymax-video/skills/script/references/vsl.md) and [what a claim needs](../../references/upstream/bymax-video/skills/script/references/claims.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. Never write a testimonial, a figure, a price or a guarantee the user has not sourced. Where the source names `/bymax-video:<name>`, read the entrypoint `bymax-video-<name>` of this package (`bymax-video` for the director).
