# The brief — what the film will be, before any of it is made

Written to `.claude/video/<slug>/brief.md` and shown to the user whole, in the
language of the conversation. It is the contract of the production: a skill
downstream builds what the brief says and nothing else.

## Sections, in this order

1. **What you asked.** The request in the user's own words, then what you took
   as given and what the interview decided, one line each.
2. **What I read.** The intake table: file, what it is, length, what will be
   used from it, what has to be fixed.
3. **The film.** Format (size, rate, length with where the number came
   from: the example, the script or the kind of film), platform, language,
   the goal, the look (the backdrop, where it comes from and how soft it is, the wash and
   the accent, and what the last two films in `.claude/video/films.json`
   used, so this one differs). Then three things in a line each: **the call to action** (the
   words, and the time it falls on), **the last screen** (every element on
   it and how long it holds), and **the cover** (its source: which frame,
   which assets or which tool; the text on it). When the film starts from a
   reference or a research report, a fourth line says what was kept from it
   (the kind of hook, the kind of call) and the number that backs keeping it.
4. **Script.** Every word that will be spoken or shown, beat by beat, with
   start and end times. For a script cut from a recording, the kept sentences
   with their source times and what is cut. A script written for the film
   passed `video-script.py check --retention` (`/bymax-video:script`): say so, with the
   spoken seconds it printed. Under it, **the claims**: one row per figure,
   result, price, guarantee and quoted person, with its source and, for a
   person, the permission. For an ad: who speaks, whether they used the
   product, and the disclosure line with where it shows. For a film that
   will be tested: the other hooks kept as variants.
5. **Storyboard.** One row per beat:

   | Beat | Time | On screen | Effect | Needs |
   | --- | --- | --- | --- | --- |
   | Hook | 0.0–4.3 | presenter full screen, headline "…" | `kinetic-title`, `punch-in` | local |

   For every film, map the initial promise, the viewer's reason to care,
   each useful result, the first likely exit and the change there, the answer and any call
   to their actual rows. Identify the source of any retention data. Mark a
   predicted exit as a hypothesis. For each repeated asset list all uses,
   including split screens, the end card, transitions and loop returns.
   Under the table, one line for what stays through the film: the brand
   mark and the progress bar, on or off, as the brand kit says. A row whose
   screen lists items (days, steps) names how many, and the script speaks
   each one. A row that shows the app names the screen and the data on it,
   and that screen was reached before the brief was written
   (`intake.md`, "What the app can do").

   In each row name the actual cue and asset, explain the visible change
   in the user's language and keep the catalogue id beside it. Quiet beats
   explicitly say what stays on screen. Mark the frame that answers the
   opening question. When the user delegated the creative choice, the
   proposed rows are approved with this brief.

   The "Needs" column uses the catalogue's words: `local`, `matte`,
   `generated`. The "Effect" column is the selected plan, row for row.
   Every effect the user asked for appears in a row, or in section 7.
6. **Sound.** Whose voice and how it is produced, music, sound effects, the
   loudness target. For recorded speech: the measured speech level, room
   level and gap, the treatment chosen, and the same three numbers after it.
7. **Tools and cost.** One row per tool: reachable or not, what it does in
   this film, the estimate and the balance, what was approved. Then **every
   effect that will not be made as asked**, with the reason and what replaces
   it. This list is never empty by omission: when everything asked for is in
   the storyboard, write "Nothing was left out."
8. **How it will be checked.** The delivery target and what a person has to
   confirm by watching: how the audio sounds, whether each caption matches the
   word, whether text sits where it reads well.
9. **Open points.** Anything still undecided, with your recommendation.

## Rules

- State only what you can back: a time comes from a transcript or a probe, a
  price from the tool's own answer, a capability from the catalogue.
- No row promises an effect whose tool is unreachable or unapproved.
- The brief names what leaves the machine and to which provider.
- Keep it to what the user needs to say yes: the storyboard is a table, not
  prose.

## A preview of a new idea

A storyboard row describes a known effect well enough to be approved. It does
not describe an idea the user has never seen: a device invented for this film,
a `recipe` of the catalogue, a camera move that carries several beats. Build
that idea alone before the brief and show it moving with the brief:

- made only from what is free and already here: the engine, the brand's own
  art, the app's screens, a still of the character where a clip will go;
- silent and short, covering only the beats the idea carries, at the times the
  script's check printed;
- looked at first by you, one frame per beat, for overlaps, crowded text and
  empty areas, and corrected;
- sent as a preview, naming what in it is temporary.

It spends nothing and uploads nothing. It is never the delivered film, and an
idea that does not read in the preview is replaced before anything is paid.

## Approval

Ask one question: approve the brief, or change something. Production starts
only on an approval. A change request edits the brief and asks again. When a
change adds a paid use, the permission question comes first.

During production, anything that would make the film differ from the brief (a
generation that failed twice, an effect that does not read on screen, a line
that runs long) is brought to the user with a recommendation before the film
changes. The brief is updated in the same step.
