# 🎁 Bymax All — Reference Index

> **Docs-only marketplace entry.** Claude Code's plugin manifest does not auto-install dependencies, so this plugin does nothing on its own. Install the ten sibling plugins individually for the complete toolkit.

## Install

```bash
claude plugin marketplace add bymaxone/bymax-agent-kit
claude plugin install bymax-workflow@bymax-agent-kit
claude plugin install bymax-quality@bymax-agent-kit
claude plugin install bymax-bootstrap@bymax-agent-kit
claude plugin install bymax-mobile@bymax-agent-kit
claude plugin install bymax-web-verify@bymax-agent-kit
claude plugin install bymax-pr@bymax-agent-kit
claude plugin install bymax-pm@bymax-agent-kit
claude plugin install bymax-qa@bymax-agent-kit
claude plugin install bymax-report@bymax-agent-kit
claude plugin install bymax-video@bymax-agent-kit
```

## What you get

The complete bymax toolkit (after installing the ten siblings above):

- 🧭 [`bymax-workflow`](../bymax-workflow/) — phased planning + execution (`/bymax-workflow:spec`, `/bymax-workflow:roadmap`, `/bymax-workflow:phase-tasks`, `/bymax-workflow:task`, `/bymax-workflow:brainstorm`, `/bymax-workflow:plan`, `/bymax-workflow:verify`, `/bymax-workflow:checkpoint`, the `/bymax-workflow:standards` skill), and `/bymax-workflow:autopilot`, which drives an approved roadmap to done, one merge-gated PR per phase.
- 🛡️ [`bymax-quality`](../bymax-quality/) — `/bymax-quality:code-review` (bounded dual review with a pre-push receipt), `/bymax-quality:tdd`, the `/bymax-quality:tester` skill (TypeScript + Rust), `/bymax-quality:review-md` for the cloud reviewers, `/bymax-quality:codex-setup`, sub-agents (incl. a Rust reviewer), secret-scanner + console-log-scan hooks.
- 🏗️ [`bymax-bootstrap`](../bymax-bootstrap/) — `/bymax-bootstrap:bootstrap` and `/bymax-bootstrap:upgrade-standards` with 20 templates.
- 📱 [`bymax-mobile`](../bymax-mobile/) — `/bymax-mobile:sim-ios` and `/bymax-mobile:sim-android` for Expo / React Native projects.
- 🌐 [`bymax-web-verify`](../bymax-web-verify/) — `/bymax-web-verify:verify` for real-browser verification, `/bymax-web-verify:test` for assisted testing with the stack up, `/bymax-web-verify:record` for video evidence of a flow, and `/bymax-web-verify:setup` (depends on the `agent-browser` CLI).
- 🤖 [`bymax-pr`](../bymax-pr/) — `/bymax-pr:push` ships your work on a feature branch and can open the PR; `/bymax-pr:babysit-pr` autonomously drives an open PR to merge-readiness (depends on the `gh` CLI).
- 📋 [`bymax-pm`](../bymax-pm/) — `/bymax-pm:pm`, the Engineering Project Manager that coordinates independent Claude Code peer sessions with task contracts, quality gates, and a persistent board, plus `/bymax-pm:portfolio`, the layer above it that keeps a WIP-limited focus across products and reports weekly what actually shipped.
- 🔎 [`bymax-qa`](../bymax-qa/) — `/bymax-qa:audit`, the Security QA engineer that audits the whole system against a signed scope, verifies every finding independently, and hands each to the owning agent or a GitHub issue, then re-tests it, and `/bymax-qa:personas`, which researches who would use an app, writes personas and uses the app as each of them for weeks on a simulator or browser to find bugs, broken flows and design and accessibility failures. It also ships `/bymax-qa:security-audit`, the [security-audit skill](https://github.com/cloudflare/security-audit-skill) by Cloudflare, Inc. (MIT), included unchanged, and `/bymax-qa:security-playbooks`, defensive playbooks from [Anthropic-Cybersecurity-Skills](https://github.com/mukul975/Anthropic-Cybersecurity-Skills) by mukul975 (Apache-2.0), included unchanged and loaded on demand.
- 📝 [`bymax-report`](../bymax-report/) — `/bymax-report:standup`, the weekly standup written from evidence: the asks of the period (from your Claude Code and Codex sessions) as a PROGRESS checklist, what shipped (`gh` PRs, `git` commits) as UPDATES by product area, plain text to paste, no Markdown, no files left behind.
- 🎬 [`bymax-video`](../bymax-video/) — `/bymax-video:video`, the one entry point for making a short video: it reads your material, checks the tools, interviews you with suggested answers, asks before any paid tool, writes a brief for approval, then routes to `/bymax-video:script`, `/bymax-video:compose`, `/bymax-video:edit`, `/bymax-video:voice`, `/bymax-video:generate` and `/bymax-video:effects` and delivers a measured file. `/bymax-video:reference` breaks down a video sent as a model and `/bymax-video:trends` researches what performs on a subject. Long recordings go to `/bymax-video:clips`, `/bymax-video:condense` and `/bymax-video:lesson`, a course to `/bymax-video:course`; the finish is `/bymax-video:music`, `/bymax-video:sound`, `/bymax-video:transitions`, `/bymax-video:color` and `/bymax-video:look`; `/bymax-video:setup` prepares the machine and `/bymax-video:doctor` diagnoses a failed project (depends on `ffmpeg`; HyperFrames, whisper.cpp and the Runway, ElevenLabs and Buzzy connectors are used when present).

## When to use this vs picking individual plugins

- **Just starting** → install all ten. Easier mental model, all tools available.
- **Already have your own equivalents** for some areas → install only what you're missing (`bymax-workflow` if you don't have a planning chain, `bymax-quality` if you don't have review/TDD, `bymax-bootstrap` if you don't have project scaffolding, `bymax-web-verify` for browser checks, `bymax-pr` for PR automation, `bymax-pm` for multi-agent coordination, `bymax-qa` for security/QA auditing, `bymax-report` for the weekly standup, `bymax-video` for short videos).

## License

MIT — see [root LICENSE](../../LICENSE).
