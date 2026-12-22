---
name: script
description: 'Writes the script of a short video, a UGC-style ad or a video sales letter (VSL) before anything is recorded or generated: the hook written twice (the words said and the words shown), the beats in the order the format needs with the time each takes, several hooks over one body when the film will be tested, and a list of every claim with what backs it. A script written from a saved pattern or a reference keeps the way that video worked and none of its words. The body is written around a question the viewer waits on, so they stay to the end. A command times the beats and refuses a script with a missing beat, a figure nobody can source, a testimonial nobody gave, or a question the film opens and never answers. Usually invoked by /bymax-video:video; on its own it asks what it needs. Triggers: "write the script", "write a VSL", "video sales letter", "UGC ad script", "hooks for this video", "roteiro do vídeo", "roteiro de VSL", "roteiro de anúncio UGC", "ganchos para o vídeo", "/bymax-video:script".'
user-invocable: true
argument-hint: "[reel | ugc | vsl] [what the film sells or shows] [a pattern or a reference to follow]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
---

# Script — the words of a film, checked before they cost anything

A film is decided in its script: a weak hook is not saved by an effect, and
a claim nobody can back is a defect whatever the render looks like. This
skill writes the script as a file, times it, and lists what stands behind
every claim, so the brief of `/bymax-video:video` carries words that were
checked.

## Laws

1. **Nothing is invented as fact.** A number, a result, a price, a
   guarantee, a review: each has a source the user gave, written in the
   claims list. A testimonial is the words of a real person who used the
   product and agreed to appear. When the user has none, the script has no
   testimonial; it shows the product doing the thing instead.
2. **The pattern is kept, the words are new.** A script that follows a
   saved pattern or a reference keeps its kind of hook, its order of beats,
   its pacing and its kind of call. Every sentence is written for this
   product and these viewers (`/bymax-video:reference`).
3. **One viewer, one problem, one action.** A script that speaks to two
   audiences or asks for two actions is split into two films.
4. **Urgency and scarcity are real or absent.** A deadline, a limited
   number, a price that ends: only when the user states it is true and until
   when.
5. **The check runs before the brief.** `video-script.py check --retention` must pass,
   and its `LOOK` lines are answered in a sentence each.

## What you need before writing

Ask only what the request and the material leave open
(`/bymax-video:video`, `references/interview.md`, for how a question is
asked). The format decides the list:

| Always | For an ad in a creator's voice (`references/ugc.md`) | For a sales letter (`references/vsl.md`) |
| --- | --- | --- |
| who it is for, in one line | who speaks, and whether that person used the product | the offer: what is included, how it is delivered, the price |
| the one problem, in the viewer's words | what the brand may and may not claim | the guarantee, with its written terms |
| what the viewer should do, and where it leads | the disclosure line and where it shows | the objections the buyer raises |
| the proof that exists, each item with its source and the right to use it | the rights the brand holds over the footage | where the traffic comes from, which sets the length |
| the voice's pace, measured or the language's usual one | | the one idea that explains why it works |

## Procedure

1. **Pick the format** with the user: a reel (the house film of
   `/bymax-video:compose`), a UGC-style ad, or a VSL. Read its reference.
2. **Write the hook first, three to five ways**, each of a different kind
   (`references/hooks.md`), each as two lines: what is said and what is
   shown. Describe the opening shot beside each pair. When a real
   reversal fits, try the triple hook in `references/hooks.md` on one
   option and keep a direct opening for comparison. Pair each hook with the proposed first sentence of the same
   body and run the two-sentence check there. Show the options with the
   kind named and recommend one, naming the question it earns. When the
   film will run as a paid ad, keep the others as variants.
3. **Lay the loop** before the body (`references/retention.md`): what is
   at stake for the viewer, the question the hook leaves open, the turn
   that answers it, and any question that answer naturally raises.
   Write them as one line each and show them with the hooks. Record
   `retention` with the promise, anchor, basis, change, value beats and payoff from
   that reference, including for direct openings. A subject
   with no true stakes or no surprise gets a shorter film, not an invented
   one.
4. **Write the body once**, beat by beat, in the order the format's
   reference gives. One idea per beat. A beat names the question it `opens`
   and the one it `closes`. Sentences a person says aloud: short,
   with contractions, no greeting, no "in this video".
   A beat that draws a list the voice walks through (the days of a week,
   the steps of a plan, the items of a comparison) says every item the
   screen shows, or the screen shows only the items said. Write the list
   into the beat as `list`: one entry per item on screen with what is
   `shown` and the word `spoken` for it. Measured: a week of seven bars
   whose voice named three days was heard as the film skipping days, and
   the narration was recorded again.
5. **Write the claims list**: every figure, result, price, guarantee and
   quoted person in the script, each with its source. A line you cannot
   source is cut or rewritten without the claim, not softened.
6. **Save and check.**

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-script.py" check <film>/script.json --retention
   ```

   The file's shape is in the command's header. `rate` is the words a
   second of the voice that will read it: measured from a recording of that
   voice when there is one (`/bymax-video:voice`, `words`), otherwise the
   pace `/bymax-video:video` uses for the language. Exit 1 lists what fails:
   a missing beat, a figure without a source, an item of a `list` the voice
   never names, a question opened and never answered.
7. **Read it twice**, as two different viewers: once only the spoken lines
   (someone listening without looking), once only the on-screen lines
   (someone watching muted). Each must make sense alone. Fix what does not.
   Repeat the two-sentence check with the finished body for each kept
   opening. Pass the opening shot to the brief alongside the words.
8. **Hand over** the script, the kept variants and the claims list to
   `/bymax-video:video` for the brief. Nothing is recorded or generated from
   this skill.

## Variants for testing

For short social video, compare three opening ideas over the same body.
Choose one for production. Make other renders only within the agreed scope.
With existing data, vary the part that needs testing. A strong start and
a later exit suggest a test of the middle. Change one thing and compare
like audiences and observation windows (`references/retention.md`).

## Reference routing

| Doing | Read |
| --- | --- |
| choosing and writing the hook | `references/hooks.md` |
| keeping the viewer to the end: stakes, the open question, the turn, the next hook | `references/retention.md` |
| a UGC-style ad: kinds, beats, look, measures | `references/ugc.md` |
| a video sales letter: lengths, beats, variants | `references/vsl.md` |
| testimonials, disclosure, generated people, platform rules | `references/claims.md` |
| a pattern to follow | `/bymax-video:reference`, "Saving the pattern" |
