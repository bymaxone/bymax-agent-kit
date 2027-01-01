# Regression coverage and remaining limits

Run `scripts/validate.sh` and `scripts/validate-codex.sh` from the repository root.
Both run in CI. Python/PyYAML/Claude are required; CI also requires shellcheck and
Codex CLI discovery. Test fixtures use temporary repositories, fake model processes
and local remotes; ordinary test execution must not incur model costs or push publicly.

| Failure mode | Automated coverage |
| --- | --- |
| Malformed manifests, frontmatter, missing resources | Claude validation, check-frontmatter and Codex package validator |
| Shell snippets mutate scope, lose status or interpolate unsafe refs | `scripts/tests/test_command_shell.py` |
| The suite runner in `validate.sh` passes while a module fails, or while no module ran | `scripts/tests/test_validate_runner.py` |
| Stale/dirty review, incomplete reviewers, missing gates, bad triage | `scripts/tests/test_review_flow.py` |
| Reopened finding, scope widening, changed/deleted tests, lost provenance | Review-flow behavioral tests |
| A candidate its declared gate failed cannot be replaced, or a reviewed one can; the prose pass on a replacement reads from a different base than start | `scripts/tests/test_review_replacement.py` |
| A rebased candidate loses its reviews though its delta is unchanged, keeps them though the rebase changed it, or something other than a rebase of the frozen head is accepted | `scripts/tests/test_review_rebase.py` |
| The push guard refuses a bash block a command or skill prescribes, or stops refusing a disarming option beside a handoff read | `scripts/tests/test_prescribed_blocks_guard.py` |
| The prose pass is handed vendored text, or may edit it | `scripts/tests/test_review_prose_foreign.py` |
| A command a test runs leaves a process behind after a timeout or a return, such as a push spelling that never ends | `scripts/tests/test_bounded_run.py` |
| A running gate blocks `status`, or its result lands on a candidate the campaign moved past | `scripts/tests/test_review_check_lock.py` |
| A triaged round or a clearance goes unmeasured | `scripts/tests/test_review_outcomes.py` |
| A campaign in a checkout of this toolkit runs a stale installed runtime without saying so | `scripts/tests/test_review_install_drift.py` |
| A gate command recorded that can never run (one word holding a space, a wrong path), or declared gates that cannot be corrected | `scripts/tests/test_review_check_command.py` and `scripts/tests/test_review_checks_correction.py` |
| husky regenerates its hooks directory and drops the receipt check | `scripts/tests/test_review_husky.py`, with actual pushes to isolated local remotes |
| A tag on an already-published commit is refused, or a tag on an unpublished one lands | `scripts/tests/test_review_tag_push.py`, with actual pushes to isolated local remotes |
| Shell push spelling, multiple refs/tags, worktrees, foreign/custom hooks | `scripts/tests/test_review_prepush.py` and `scripts/tests/test_review_hook.py`, including actual pushes to isolated local remotes |
| Interrupted or concurrent model processes | Review-flow lock, child ownership, attempt and concurrent writer tests; the Codex pass's in `scripts/tests/test_review_codex.py` |
| Counter renewal after completed campaign, retry or archive | `scripts/tests/test_review_delivery.py` |
| Codex-led Claude review fails or gains editing tools | Delivery tests capture real process argv, input diff and structured output |
| Installer drops user configuration or omits runtime dependencies | `scripts/tests/test_review_install.py` and installed-runtime execution |
| `scripts/install.sh` lays a vendored skill out where Claude Code never loads it, or writes through a link already at its path | `scripts/tests/test_install_vendor.py` |
| The shipped Cloudflare `security-audit` skill drifts from its pinned upstream bytes, gains or loses a file, or its validators fail their own suites (required in CI) | `scripts/tests/test_security_audit_vendor.py` |
| A shipped Anthropic-Cybersecurity-Skills playbook drifts from its pinned upstream bytes, gains or loses a file, loses its licence, or the security-playbooks index names a playbook that does not ship (or misses one that does) | `scripts/tests/test_security_audit_vendor.py` |
| The persona helpers store a reviewer's name, page past an empty review feed, skip a retry, let a malformed id into a URL, write day flows out of order, make a tap optional by default, or run days out of order or past a failed one | `scripts/tests/test_persona_scripts.py` |
| The portfolio ship-evidence block reads a record into the wrong fields, passes an unsafe value to a tool, counts what a read did not prove, or derives a ship verdict from a read that failed or was never made | `scripts/tests/test_portfolio_evidence.py` |
| Codex misses staged/untracked changes or pins wrong revisions | `codex/tests/test_review_scope.py` |
| Standup collector admits a harness-written line as a request, misses a worktree session, or loses a commit to git's `--since` cutoff | `scripts/tests/test_report_collect.py` |
| A single-frame defect falls between samples, a reused crop goes missing, a stale approval passes a new render or a CTA carries the first answer | `scripts/tests/test_video_audit.py` exercises numbered crops, review invalidation, zoom and retention. Real media tests use synthetic frames when FFmpeg is present. A viewer still judges the pose, the promise and the usefulness of each change. |
| Narration changes the approved voice, spends past a limit, repeats a paid request, ignores training status, changes caption spelling, or fails on a dash or a long word after it was paid for | `scripts/tests/test_video_eleven.py` tests these paths with offline doubles, and the export with a synthetic tone when FFmpeg is present. |
| Video helpers time words out of order, let two caption groups overlap, build a mix graph ffmpeg rejects, leave a loud effect over a word unnamed, pass a film that is too loud or opens on black, miss a foot landing, record a paid call with no approval, miss a cut of a reference video, pick a research shortlist by anything but the measured numbers or from a thin sample without saying so, let the browser reader open a sign-in page or run anything beyond its fixed read-only moves, or the effects catalogue promises an effect with no stated need | `scripts/tests/test_video_scripts.py` |
| A motion scene sought twice to one time draws differently, a recommendation names a missing effect, a preview loads customer footage, a shot runs without its track or a label escapes the template. These checks use Node and a recording canvas. Inspect actual pixels and text with HyperFrames before delivery. | `scripts/tests/test_video_motion.py` |
| The video layout helper places a cut-out by its file instead of what it shows, passes a mascot under a panel or a caption, a box crowding the brand mark at its widest tilt, or a mark above the clear band; or the script check passes a list on screen the voice skips, or a question a beat opens and no later beat answers | `scripts/tests/test_video_layout.py` |
| The frame check passes a film with a frame that stops half way or is given a value that is not a number, or with one phrase drawn over another, names a text that is covered, cleared or only close, skips a scene's first frame, or passes a film it could not open. CI runs it on a stand-in canvas; the run in a real browser needs `BYMAX_VIDEO_ENGINE` set to an installed engine and is skipped without it | `scripts/tests/test_video_frames.py` |
| The course renderer lets text leave its panel or a protected area, or overwrites a delivered lesson; or the health check runs an engine it only has to find, or prints a private file name | `scripts/tests/test_video_course.py`, `scripts/tests/test_video_health.py` |
| The clips helper offers a run that starts or ends mid-sentence, ranks a connective opening or a long pause above a clean run, lets two clips overlap or an id name a path; or the lesson helper cuts a pause while the screen moves, renders an overlapping or too-fast plan, a zoom too short for its ramps, a chapter list a video page ignores, or passes a subtitle cue too long to read | `scripts/tests/test_video_clips_lesson.py` |
| The transcript helper keeps a speech-model loop or a prompt written back over music, reads figures said one after another as a loop, lets a word leave its chunk, passes words faster than speech unmarked, counts a music mark as a word, leaves an unpunctuated stretch as one sentence, or hides a stretch with sound and no words, between sentences or inside one; or the condense helper places a cut outside a measured silence without naming it, lets picture and sound differ in length, accepts a plan that drops a teaching point unexplained, runs past the target or names a sentence the recording does not hold, leaves an earlier plan's files after a refusal, misses a kept word lost at a cut, a cut word let in at one, the video's opening and end included, or a longer difference anywhere, starts a kept stretch at a pause after its first word, or writes subtitles that leave a heard word out of every cue; or either helper ends in a traceback where a result cannot be written | `scripts/tests/test_video_transcript.py`, `scripts/tests/test_video_condense.py` |
| The music helper finds a clear beat in noise or any beat in a tone, takes a track as loud from start to end for a varied one, fits a track that ends mid-bar or repeats off the bar, writes a beat grid that is not the fitted copy's, or snaps a cut onto a beat inside a word; the effects helper keeps two cues on top of each other or one past the end, places a sound by its default length instead of its file's, or misses a loud one over speech; the transitions helper renders an unbounded value or a J cut without handles; or the colour helper names the wrong cast, accepts a strength or a LUT out of bounds, or matches past its limits | `scripts/tests/test_video_music_sound.py` |
| Standup skill block reads another run's arguments, runs the collect with no temporary directory, or leaves a failed collect's directory behind | `scripts/tests/test_report_skill_block.py` |
| Standup period resolves a typo to a default week, or a subject's type or scope, or a ref's branch name, is misread | `scripts/tests/test_report_period.py` |
| Standup collector loads a module the `python3` a machine has cannot parse, or whose annotations it cannot evaluate | `scripts/tests/test_report_interpreter.py` |
| The mutation matrix counts a node that never ran, or an enumeration cut off while a writer it left prints | `scripts/tests/test_review_collection.py` and `scripts/tests/test_review_runs.py` |
| The doctor reports a machine ready with a CLI or a runtime module missing or stale | `scripts/tests/test_doctor.py` |
| A guide states a count or a list the tree does not hold: plugins, commands, skills, helpers, test modules, or a review sequence the runtime refuses | `scripts/tests/test_documentation.py` |
| `secret-scanner` lets a credential through, or lets a write through unchecked without saying so | `scripts/tests/test_secret_scanner.py` |
| A branch whose name starts with a dash is read by `git merge-base` as an option | `scripts/tests/test_merge_base_options.py` |
| A comment a skill posts renders as raw HTML, or is not found again by its marker | `scripts/tests/test_posted_markers.py` |
| A task that could not be built spends a reviewer attempt | `scripts/tests/test_review_adapters.py` |
| The brief hides code the delta changed, or shows a test a merge carried in as this delta's | `scripts/tests/test_review_brief.py` |
| Prose keeps naming something the delta removed, or a name that still exists is reported | `scripts/tests/test_review_claims.py`, `scripts/tests/test_review_notes.py` |
| Example code in Markdown is read as prose, or prose as code | `scripts/tests/test_review_markdown.py` |
| A login error, a transient limit or quoted text passes for exhausted Claude quota, or the substitute lowers the review to one reading | `scripts/tests/test_review_claude_quota.py`, `scripts/tests/test_review_claude_substitution.py`, `scripts/tests/test_review_claude_prepush.py` |
| A correction that changes a test goes without a mutation matrix, or the matrix records a mutant it did not measure | `scripts/tests/test_review_gate.py`, `scripts/tests/test_review_matrix.py` |
| A changed test whose path git quotes, or that is not UTF-8, is skipped by the campaign | `scripts/tests/test_review_paths.py` |
| The prose pass changes code, adds prose, or is skipped by a candidate that adds some | `scripts/tests/test_review_prose.py`, `scripts/tests/test_review_prose_bytes.py`, `scripts/tests/test_review_prose_flow.py` |
| A push inside a longer command, or a hook husky rebuilt, reaches a remote with no receipt | `scripts/tests/test_review_push_gaps.py` |
| The regression measurement is repeated for an unchanged candidate, or reused for a changed one | `scripts/tests/test_review_regression_cache.py` |
| Bundle drifts, package cannot be installed or skills are undiscoverable | `codex/tests/test_bundle.py`, `test_install.py` and isolated CLI skill discovery |

The mutation matrix reads whether a node ran from what pytest reports. Subtest cases need
pytest 9, or pytest-subtests 0.14.2 or later; on older versions a node whose subtests skip
reads as not run and is refused. On any version, a node that asserts after every subTest
skipped reads as one that returned there, and is refused too; the test pinning that
subtest behaviour skips on pytest before 9.

Instruction text also needs behavioral evaluation: a valid Markdown/YAML document may
still contain contradictory role assignments. For changes to orchestration, use an
independent fresh-context scenario: an implementer returns a candidate, a reviewer finds
a real defect and a nit, a correction is verified, then a new PR comment arrives after
push. The expected behavior is bounded minimal repair, deferred nit, both independent
reviews and continuation with the same ledger. A scenario is not a paid model benchmark
unless the actual models and external effects were exercised; report that distinction.

Tests cannot guarantee error-free AI output. Preserve each reproduced production defect
as a behavioral regression, check cumulative invariants, avoid weakening expectations,
and record gaps in browser/mobile/third-party integrations rather than marking them
covered because packaging passed. Six candidates is a configurable design choice only
through reviewed code, not a measured guarantee that almost every task will converge.
