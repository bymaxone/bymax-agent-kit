---
name: bymax-video-trends
description: "Research what is performing in short video on a subject on TikTok and Instagram: scan a sample large enough to compare, measure it, rank it by the numbers the pages showed, and report a shortlist where every video has its link and the measured reason it was chosen; then read the chosen videos and extract the patterns they share. Without a sign-in wherever the platforms allow. Read-only; a download only when the user approves it."
---

# Bymax Video Trends

Read [the Codex runtime contract](../../references/runtime.md) first.

Then read [the complete source procedure](../../references/upstream/bymax-video/skills/trends/SKILL.md) and [the platform table](../../references/upstream/bymax-video/skills/trends/references/platforms.md). In Codex, use `.bymax/codex/video/` wherever the source names `.claude/video/`. Ask the user with the available question tool, or as numbered options in a plain message, and wait for the answer. Resolve `${CLAUDE_PLUGIN_ROOT}/scripts/` to the bundled `references/upstream/bymax-video/scripts/` by absolute path. Read pages only with a browser tool this Codex session lists, or with the bundled `video-browser.py` on macOS; with neither, follow the source's section for a run without a browser. Never sign in, never work around a challenge, and never download a video without the user's approval of that list. Where the source names `/bymax-video:<name>`, read the entrypoint `bymax-video-<name>` of this package (`bymax-video` for the director).
