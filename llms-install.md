# llms-install.md — AI-agent installation runbook

> **Audience:** AI coding agents (Claude Code, Cline, Cursor, Codex, …) installing the **Bymax Agent Kit** toolkit for a user.
> **Scope:** the PUBLIC toolkit only. This is **not** the author's machine-restore flow — **never run `scripts/install.sh`, never copy `personal/` or `vendor/`** unless the human explicitly states they are the repo author restoring their own machine.
>
> **This runbook installs the CLAUDE CODE package.** To install the **Codex** package instead (or
> as well), follow [`CODEX.md`](./CODEX.md): clone the repo to a persistent path and run
> `./scripts/install-codex.sh`, then `--check`. The two are independent — neither installer touches
> the other's configuration. `scripts/install.sh` is neither of them.
>
> Name mapping (the most common command-construction error):
> - GitHub slug: `bymaxone/bymax-agent-kit`
> - Marketplace name (used after `@` in install commands): `bymax-agent-kit`
> - Codex plugin: `bymax-codex@bymax-codex`, from the local `codex/` directory — not from a Git URL.

Every step is idempotent — re-running is safe. After each step, run the **Verify** command; do not proceed on failure (see [Failure guidance](#failure-guidance)).

---

## Step 0 — Prerequisites

```bash
claude --version   # Claude Code CLI must exist
jq --version       # any recent version — the credential and audit hooks read tool calls with it
node --version     # ≥ 18 — npx-based tools and the security-audit validators
git --version      # any recent version
python3 --version  # ≥ 3.10 — only needed if Step 4.5 will run
```

Missing item → STOP and report to the human:

| Missing | Human action |
|---|---|
| `claude` | `npm install -g @anthropic-ai/claude-code` (or the native installer from docs.claude.com) |
| `jq` | `brew install jq` / `apt-get install jq` — must be on the non-interactive shell PATH. Without it `secret-scanner` lets every write through **unchecked** and only warns |
| `node` | `brew install node` (macOS) / nvm — must be on the non-interactive shell PATH |
| `git` | `xcode-select --install` (macOS) or the platform package manager |
| `python3` ≥ 3.10 | Only blocks Step 4.5 (the review runtime), never Steps 1–4 — [python.org](https://www.python.org/downloads/) or the platform package manager |

## Step 1 — Add the marketplace

```bash
claude plugin marketplace add bymaxone/bymax-agent-kit
```

**Verify:** `claude plugin marketplace list` shows `bymax-agent-kit`.

## Step 2 — Choose and install plugins (decision point)

Default when the human didn't specify: install the **core pair** plus whatever the project type needs.

| Plugin | Install when | Command |
|---|---|---|
| `bymax-workflow` | always (core) | `claude plugin install bymax-workflow@bymax-agent-kit` |
| `bymax-quality` | always (core — ships the hooks + sub-agents) | `claude plugin install bymax-quality@bymax-agent-kit` |
| `bymax-bootstrap` | the human will scaffold new projects | `claude plugin install bymax-bootstrap@bymax-agent-kit` |
| `bymax-mobile` | Expo / React Native projects only | `claude plugin install bymax-mobile@bymax-agent-kit` |
| `bymax-web-verify` | web projects only (needs Step 4's `agent-browser`) | `claude plugin install bymax-web-verify@bymax-agent-kit` |
| `bymax-pr` | only if `gh` will be authenticated (Step 4) | `claude plugin install bymax-pr@bymax-agent-kit` |
| `bymax-pm` | the human coordinates multiple Claude Code sessions, or wants a weekly portfolio focus and review across many repositories (the review also needs `bymax-report`) | `claude plugin install bymax-pm@bymax-agent-kit` |
| `bymax-qa` | the human wants a whole-system QA / security audit, persona-based usability testing on a simulator or browser, Cloudflare's source-first `security-audit` skill (included unchanged, MIT), or defensive hardening playbooks from Anthropic-Cybersecurity-Skills (included unchanged, Apache-2.0) | `claude plugin install bymax-qa@bymax-agent-kit` |
| `bymax-report` | the human writes a weekly standup or progress report | `claude plugin install bymax-report@bymax-agent-kit` |
| `bymax-video` | the human makes short videos (reels, app demos, talking-head edits) | `claude plugin install bymax-video@bymax-agent-kit` |

⚠️ **Do NOT install `bymax-all`** — it is a documentation index; it installs no commands.

**Verify:** `claude plugin list` shows each installed plugin.

Scope note: plugins install user-wide by default. Only pin to a single project (via `enabledPlugins` in that project's `.claude/settings.json`) if the human asks for it.

## Step 3 — Restart Claude Code (HUMAN HANDOFF)

Commands and hooks are only picked up on a fresh session. **An agent running inside Claude Code cannot restart its own session** — tell the human:

> "Please restart Claude Code (close and reopen the session), then tell me to continue."

**Verify (after restart):** `claude plugin list` still shows the plugins, and typing `/` inside Claude Code lists `bymax-workflow:*` commands. Use the **namespaced** names (`/bymax-workflow:standards`), not bare `/standards`.

## Step 4 — External CLIs (conditional — only for plugins installed in Step 2)

Each row: check → install → verify. Skip rows whose plugin wasn't installed.

**The Codex row is the exception to that rule.** `bymax-quality` is always installed, which would
make it eligible on every default install — but it installs external software and spends a billed
Codex turn, so being eligible is not the same as being wanted. **Default to skipping it.** Run it
only if the human has asked for the Codex second opinion; if they have not said, ask, and skip on
no answer.

Nothing is blocked without it: where the review runtime finds no Codex on the machine, or a Codex
account with nothing left to spend, it records that and a second fresh-context Claude pass reviews
the candidate instead. Two states still leave a review *incomplete*, never approved: a Codex that
is **installed but signed out**, and a run that fails for any other reason. So do not install the
CLI and leave it without a login. Tell the human which second reviewer they will get.

| Tool | Check | Install | Verify |
|---|---|---|---|
| `gh` (for `bymax-pr`, `bymax-qa` and `bymax-report`) | `command -v gh` | `brew install gh` | `gh auth status` |
| `ffmpeg` (for `bymax-video`) | `command -v ffmpeg ffprobe` | `brew install ffmpeg` | `ffmpeg -version` |
| Security scanners — **all optional** (for `bymax-qa`) | `bash ${CLAUDE_PLUGIN_ROOT}/scripts/qa-tools.sh` inside an audit | install per tool as needed, e.g. `brew install semgrep gitleaks osv-scanner trivy` | `/bymax-qa:audit` records any absent tool as a coverage gap — none is required |
| `gh` auth | `gh auth status` | **HUMAN HANDOFF:** `gh auth login` is an interactive OAuth flow — the human must run it | `gh auth status` exits 0 |
| pnpm (pnpm repos) | `command -v pnpm` | `corepack enable pnpm` | `pnpm --version` |
| Xcode (`/sim-ios`) | `xcrun simctl help` | **HUMAN HANDOFF:** Xcode via App Store + `xcode-select --install` | `xcrun simctl list devices` |
| Android SDK (`/sim-android`) | `command -v adb` | **HUMAN HANDOFF:** Android Studio GUI installer + PATH setup | `adb --version` |
| Rust extras (Rust repos) | `command -v cargo` | `cargo install cargo-llvm-cov cargo-mutants cargo-deny cargo-audit cargo-vet` | `cargo llvm-cov --version` |
| `agent-browser` (for `bymax-web-verify`) | `command -v agent-browser` | run `/bymax-web-verify:setup` **inside Claude Code, after Step 3's restart** (downloads Chrome for Testing — tell the human first) | the setup command ends with its own smoke test |
| `codex` CLI — **opt-in, ask first** (for `bymax-quality`'s independent second review) | `command -v codex` | run `/bymax-quality:codex-setup` **inside Claude Code, after Step 3's restart** — it installs the CLI, then hands off: `codex login` is interactive, so **only the human can finish it** | **HUMAN HANDOFF for the whole command**, not just the login: `/bymax-quality:codex-setup` ends with a real review run rather than an exit code — one billed Codex turn. The human runs it; this row passes when it reports a real review |

Do not install the separate OpenAI plugin `codex@openai-codex` for this toolkit:
`/bymax-quality:code-review` calls the Codex CLI directly and never uses it. If the human already
has it, leave it alone, keep its Stop review gate disabled, and let `/bymax-quality:codex-setup`
ask them before its optional, billed adversarial run.

## Step 4.5 — The bounded dual review runtime (only if the human wants certified pushes)

`/bymax-quality:code-review` runs without this. The **pre-push receipt**, the shared campaign state
and the global push handoff do not: they live in a runtime installed from a checkout, not from the
marketplace. Install it only when the human has said they want dual-review certification. A receipt
needs two independent reviews: Claude and Codex, or two Claude passes where the runtime finds no
Codex to run. If the human chose Codex, finish Step 4's `codex` row first.

```bash
git clone https://github.com/bymaxone/bymax-agent-kit.git   # persistent path; keep it
cd bymax-agent-kit
python3 scripts/install-review-flow.py
```

It writes `~/.claude/bymax-review/`, registers one `PreToolUse` Bash guard, and merges a managed
block into `~/.claude/CLAUDE.md`. **It backs up every file it touches** under `~/.claude/backups/`
and prints that directory — report the path to the human. It preserves unrelated settings and
unrelated hooks; it refuses (nonzero, no writes) when a legacy hook is chained to another command,
which needs a hand migration.

**Verify:** `python3 scripts/doctor.py --auth` prints one `ok` per prerequisite and reports no
credentials. It requires `gh` and its login too, so on an install that skipped Step 4's `gh` row it
exits nonzero on `gh` alone, and the same holds for a `codex` the human declined — read the named
entries, not the exit code. Every entry except those the human declined must be `ok` before
proceeding.

Do **not** pass `--local-plugin-overlay` for a user install: it copies this checkout over the
installed plugin caches and is a repo-development flag. Prerequisites: macOS or Linux (the
runtime's file locks use `fcntl`; on Windows the human needs WSL) and Python ≥ 3.10.

## Step 5 — MCP servers (optional — ask the human, default: context7 only)

Use the `claude mcp add` one-liners (do **not** use the `personal/mcp.template.json` copy method — that is the author-restore path):

```bash
claude mcp add context7 -- npx -y @upstash/context7-mcp
claude mcp add sequential-thinking -- npx -y @modelcontextprotocol/server-sequential-thinking
```

Obsidian knowledge vault — **only if the human has a vault**; the path is theirs to provide (ask, never guess):

```bash
claude mcp add obsidian -- npx -y @bitbonsai/mcpvault@latest /path/the/human/provides
```

**Verify:** `claude mcp list` shows each added server. Restart handoff applies again (Step 3).

## Step 6 — graphify (optional — ask the human; default: skip unless they want token-optimized reuse scans)

Prerequisite: Python ≥ 3.10 plus `uv` (or `pipx`). The PyPI package is **`graphifyy`** (double-y) — other `graphify*` names on PyPI are NOT affiliated.

```bash
uv tool install graphifyy      # or: pipx install graphifyy
graphify install               # registers the /graphify skill with Claude Code
# then, inside Claude Code, in each project to map:   /graphify .
graphify hook install          # post-commit graph refresh
```

**Verify:** `command -v graphify`, and after `/graphify .` the file `graphify-out/graph.json` exists in the project.

## Final verification checklist

```bash
claude plugin marketplace list   # bymax-agent-kit present
claude plugin list               # every chosen plugin present
claude mcp list                  # every chosen MCP present (if Step 5 ran)
gh auth status                   # exit 0 (only if bymax-pr, bymax-qa or bymax-report installed)
python3 scripts/doctor.py --auth # only if Step 4.5 ran; a declined gh or codex is the only allowed failure
```

Report a pass/fail summary per step to the human. Done.

---

## DO-NOT list

- ❌ **Never run `scripts/install.sh`** — it symlinks the author's personal config and vendor skills into `~/.claude/` (author-restore only).
- ❌ **Never copy or edit `personal/` or `vendor/`** — author backup and third-party content respectively.
- ❌ **Never install `bymax-all`** expecting functionality — it is a docs-only index.
- ❌ **Never run `graphify claude install`** (the "always use the graph" mode) — its always-on `PreToolUse` hooks add per-prompt overhead and conflict with the `bymax-quality` hooks. The toolkit's integration is presence-gated and needs no hooks.
- ❌ **Never add a GitHub MCP server** — GitHub access in this toolkit is `gh` CLI only (short-lived OAuth; org policies often reject long-lived PATs).
- ❌ **Never guess the Obsidian vault path** — ask the human.
- ❌ **Never run `scripts/install-review-flow.py --local-plugin-overlay`** for a user install — it overwrites the installed plugin caches with this checkout. Repo development only.
- ❌ **Never edit `codex/plugins/bymax-codex/references/upstream/`** — generated copies of `plugins/`, regenerated by the bundler and compared in CI.
- ❌ **Never report a review as passed when a reviewer failed or was skipped by hand** — only the runtime's own probe can replace a reviewer, and it prints the replacement; anything else is *incomplete review*, never approval, and never a product defect.

## Failure guidance

| Symptom | Likely cause → action |
|---|---|
| `marketplace add` fails | Network/auth → retry once; still failing → report to human with the exact error |
| `plugin install` fails | Marketplace-name typo — it is `@bymax-agent-kit` (hyphens), never `@bymax.agent-kit` |
| `install-review-flow.py` exits nonzero naming another hook | A legacy guard chained to somebody else's command. It refuses rather than deleting it — **hand the exact stderr to the human**; do not edit `settings.json` yourself |
| `doctor.py --auth` nonzero | It names the CLI/runtime that is missing, outdated or unauthenticated; `gh` and `codex` count, so declining either is a nonzero exit with nothing wrong. `codex login` and `claude auth login` are interactive → HUMAN HANDOFF |
| `install-codex.sh` stops on the marketplace name | A `bymax-codex` marketplace already points at another checkout. It refuses to replace it — ask the human which checkout is current |
| Commands missing after install | Step 3 restart not done → hand off to the human again |
| MCP server missing from `claude mcp list` | Re-run the `claude mcp add` line; if listed but inactive, check `enabledMcpjsonServers` in `~/.claude/settings.local.json` |
| Hooks not firing (`secret-scanner` etc.) | Plugin disabled or restart pending → `claude plugin list`, then restart handoff |
| "secret-scanner did not check this write" | `jq` is missing from the hook's PATH → Step 0 |
| `graphify: command not found` after install | Tool bin dir not on PATH → `uv tool update-shell` (or `pipx ensurepath`), new terminal |
