# Tool access — what this session can reach, and asking before it spends

Two kinds of tool make a film. Local tools are programs on this machine; a
shell can see them. Connectors are tools the session was given (Runway,
ElevenLabs, Buzzy); no shell can see them, and only the session's own tool
list says whether they exist.

## Local tools

```bash
mkdir -p .claude/video && python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-tools.py" --project .claude/video/engine --out .claude/video/tools.json
```

Read `.claude/video/tools.json`. Each row says whether the tool is usable,
what was seen, what needs it and how to install it.

| Row | Blocks when missing | Substitute |
| --- | --- | --- |
| `ffmpeg` | everything | none: the film cannot be made |
| `whisper` | word-by-word captions timed to speech, cuts placed on words | captions typed from the script and timed by hand on the frame sheet (slower, less exact), or no captions |
| `node`, `hyperframes` | animated scenes, glass cards, the layout check | none for the house style; a cut-only edit of footage needs ffmpeg alone |

Installing the engine downloads a package and, on the first render, a headless
browser of about 215 MB into `~/.cache/hyperframes`. Say so and ask before
installing (`/bymax-video:compose` holds the install line and the rules).

## Connectors

A connector is reachable when its tools are in this session's tool list,
loaded or deferred. Look for the names below; when the tool list is searched
by a tool, search it rather than assume.

| Connector | Its tools look like | Used for |
| --- | --- | --- |
| Runway | `mcp__runway__generate_video`, `mcp__runway__generate_image`, `mcp__runway__generate_speech`, `mcp__runway__remove_video_background` | generated clips and images, the mascot, narration and sound through its speech models, cutting a person out of footage |
| ElevenLabs | tools of a server named `elevenlabs`, or the skills `text-to-speech`, `speech-to-text`, `sound-effects`, `music` | narration, sound effects, music, cleaning a voice |
| Buzzy | tools of a server named `buzzy` | generated clips on other video models |

Three states, and what each means:

| State | How you know | What you do |
| --- | --- | --- |
| Reachable | a tool of the connector is in the list, and a read-only call answers (an account or credits tool such as `whoami` or `show_plans_and_credits`) | Read the balance. It goes into the permission question. |
| Listed but not signed in | the tools exist and the read-only call answers with a sign-in or authorization error | Tell the user the connector needs authorizing in the app's connector settings. Never ask for a key, a token or a code in the chat. |
| Absent | no tool of that name | Tell the user which effects depend on it, and how they add it (`/bymax-video:generate` holds the lines). Never reach the provider another way, except narration through `video-eleven.py` with a key the user configured (`references/elevenlabs.md` there); its `status` call says whether it is reachable. |

Run the read-only call only. A generation call is never a probe.

## The permission question

Asked once per film, after the interview and before the brief, and again
whenever production needs something the brief did not have. One question lists
every paid or external use. For each:

- what it is for, in the film's own terms ("the narration, about 80 words");
- the tool and the estimate, read from the tool's own price answer or its
  plans tool, never quoted from memory; when no price can be read, say so and
  give the balance instead;
- what leaves this machine ("uploads your 40 s recording to Runway");
- what the film becomes when it is refused: the substitute by name, or the
  effect left out.

Suggested answers: approve all (recommended only when the estimate fits the
balance), approve some, use the free substitutes, leave those effects out.

Record every approved line before its call. The user's words are data, so
they never go on a command line: write the approval with the file tool as
`.claude/video/<slug>/approval.json`,

```json
{"tool": "runway", "purpose": "narration, 80 words", "estimate": 5, "unit": "credits", "answer": "the words the user answered with"}
```

then record it:

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-ledger.py" approve .claude/video/<slug>/ledger.json --request .claude/video/<slug>/approval.json
```

After each paid call, record what it cost, failed calls included:

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-ledger.py" spend .claude/video/<slug>/ledger.json --id 1 --actual 5 --task <the provider's task id>
```

`spend` refuses a line that does not exist and an amount past the approved
estimate. A refusal is the signal to ask the user again, not to raise the
estimate yourself.

## When the balance runs out

Some connectors report no price and no balance, so an approved plan can
still run dry. Order the approved calls so the ones every scene depends on
(the narration, the subject) run first and the ones with a local substitute
(a backdrop, a second pose) run last. At the first refusal for lack of
credit: record it as failed, send no further paid call, and tell the user
at once what was made, what was not, and the substitute for each, before
building the film on a substitute. Measured: a backdrop refused twice for
credit was replaced by a drawn one, and the user learned of it at delivery.

## What is never a probe and never a workaround

- Calling a generation tool "to see if it works".
- Reading a key from a file or the environment to call a provider's API
  directly when its connector is absent.
- Driving a provider's website in a browser to spend the user's balance.
- Retrying a failed paid call without reading why it failed.
