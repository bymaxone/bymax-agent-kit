# Retention — why a viewer stays to the end

A hook earns the first seconds. What keeps the viewer after it is a
question they want answered and have not been given yet. This file is how a
script carries that question from the hook to the call, and where the idea
stops being honest.

Use it when the film has room for it and the subject is true to it. A
ten-second film with one image and one line needs a hook and a call, not a
plot.

## Every finished video

Carry one line of reasoning from the brief to the export. Apply it even
when a user supplies the words or enters through edit, clips or compose.

1. **Opening.** Read the first image and title muted, then the first two
   sentences alone. What does this person already know, what specific detail
   is missing and why would the answer change their next decision? Establish
   that benefit early. A result shown immediately can leave the method open.
2. **First likely exit.** If the owner supplied a comparable retention curve,
   name the post, time and visible drop. Otherwise label the first point
   where the example stalls as a hypothesis. A creator's graph, public likes
   or a three-second view cannot tell us our own exit time.
3. **Change with a purpose.** At that point let the viewer see something
   new. Cut from a claim to its test, switch from a character to the real
   product, reveal a second value, or hold still so the result can be read.
   Write which detail the viewer can now understand. Drop a decorative
   switch that competes with the answer. There is no fixed cut interval.
4. **Reason to stay.** Pair the information gap with a real consequence or
   useful action for this viewer (the attention anchor). Give an answer
   along the way. When another question genuinely follows, open it as the
   preceding one closes. If the answer ends the story, finish. Never invent
   a threat, testimonial or countdown, hide urgent advice or require a
   comment to unlock the promised answer.
5. **Check the cut.** Locate the promise, change, payoff and any call in the
   actual render. Compare the subtitle, speech timing and picture. If the
   viewer has to wait through branding or unrelated footage, shorten it or
   move the proof earlier. Keep one earned next action after the answer.
   Report the cue times and what they show. After publication, compare
   retention near the change, average watch time and completion against
   comparable posts when available. Test one change at a time.

For a lesson or a fixed recording, identify the task, the obstacle, the
worked step and the visible result. Keep the speaker's meaning, steps,
qualifiers and reading time intact. Neither a teaser nor a sales call is
required. With a locked cut, report a gap and suggest the smallest change
for approval. Do not rewrite an approved film silently.

## Designing a short social video

For a Reel, Short or TikTok, choose one viewer and one outcome. State the
benefit separately from the opening device. Show the clearest evidence
you have early enough that a stranger can understand what is missing.
Compare these forms before writing.

| Form | What to show | Where to stop |
| --- | --- | --- |
| Direct result | Show the result, then the one move that explains it | Once the viewer could repeat or recognise the move |
| Story | Recognisable moment, concrete consequence, turning point, usable takeaway | When the consequence is resolved |
| Demonstration or list | Hook, clear promise, first useful answer, a natural bridge to each next answer | After every promised item, then one relevant action if needed |
| Entertainment | Set up a visual expectation, complicate it, pay it off with a reaction or reveal | Hold the payoff for recognition, let a callback earn a replay |

For instance, a baker cuts two identical loaves. One collapses. The first
slice shows the cost, the next shot compares the two cooling times, and
the final shot shows what to check before cutting. Use actual test results
and keep conditions visible. A paid promotion must still give the promised
answer in the film. Use a real destination for any offer.

## The narrative loop

Context makes a question possible. Answer it with evidence. Where the
answer raises a useful next question, carry that forward. Answer the main
promise before the first call and every other question before the last one:
a sales letter may handle objections between two calls. A countdown or a fixed number of questions is
never required.

### Stakes

A viewer who cannot tell what is at risk has no reason to wait. Stakes have
three parts, and a script that lacks one names which:

- **someone to side with:** the viewer themselves in most films of this
  kit ("you train five days a week"), or a person the film follows;
- **something to lose or to gain:** the time already spent, the money, the
  result they came for. It need not be large; it has to matter to this
  viewer;
- **a limit:** a date, a count, a distance, the end of the week.

The limit is real or absent (law 4 of the skill). A deadline invented to
hold attention is the defect that law names.

### Question

One question at a time, in the viewer's words: "which of these runs makes
me faster?", "does she sell the hundred?". The beat that opens it shows
enough to ask it and stops. Three ways a question fails:

- it is answered in the same breath, so nobody waited;
- it needs context the film has not given, so nobody asks it;
- it is the brand's question ("why is our app different?") and not the
  viewer's.

A question can be opened by the picture alone: something on screen that
the voice has not explained yet.

### Turn

The answer the viewer predicted is the weakest one the film can give. The
turn is the true answer when it is not the expected one: the slow run is
the one that makes the viewer faster; the app does in one tap what the
viewer does by hand. A subject with no surprise in it does not get a false
one: the answer is then given early and plainly, and the film is short.

### Next hook

After “which file is safe to send?” show the clean copy. “What did the
recipient actually get?” now motivates opening the attachment. End when
the last useful answer lands. A numbered list can use visible progress
instead of repeated rhetorical questions.

### Replay loop

This is a different decision. A repeated gesture, matching composition,
sound or a line with a second meaning can connect the end to the opening.
The first viewing must stand alone. Check two cycles as described in
`/bymax-video:transitions`. Prefer a readable ending when the return
competes with a result, disclaimer or action.

## In the script file

A beat names the questions it opens and the ones it answers, in a few
words each, the same words both times:

```json
[{"kind": "hook", "spoken": "...", "on_screen": "...", "opens": "which lap was faster"},
{"kind": "value", "spoken": "...", "on_screen": "...", "opens": "were the routes equal", "closes": "which lap was faster"},
{"kind": "demo", "spoken": "...", "on_screen": "...", "closes": "were the routes equal"}]
```

`video-script.py check` reads them:

| It prints | Meaning |
| --- | --- |
| `FAIL  beat N opens "…" and no later beat answers it` | a promise the film never pays |
| `FAIL  beat N answers "…" and no earlier beat opened it` | the two labels differ, or the answer comes in the beat that asks |
| `LOOK  no question is open from beat N to beat M (… s)` | a stretch before the last beat that neither waits on an answer nor opens a question; the thresholds are in the command |

A `LOOK` line is answered in a sentence (law 5 of the skill): the stretch
is shortened, a question is opened across it, or it is kept and the reason
is said. A draft can omit the map. For production, use `video-script.py check
<script.json> --retention`. Add this top-level object alongside `beats`.
Beat numbers start at one. Here the second beat answers the hook and opens
the next question, which the third answers before the call.

```json
{"retention":{
  "promise":"Identify the faster lap", "value_beats":[2,3],
  "anchor":"Read a fair comparison of two times",
  "basis":"Hypothesis: a second spoken statistic could lose the viewer",
  "change_beat":2, "change":"Show the clocks side by side",
  "payoff_beat":2, "payoff":"Show both finish times"
}}
```

Name the promised benefit in `promise`. List useful results in `value_beats`
in order, including the payoff. Each needs `spoken`, `on_screen` or a
visible `action`. Open the question for the next result at the preceding
one or in between, then close it at the next result. For an ordered list
or a procedure, `sequence` can explain how the steps build instead. Any
explicit questions must still close. Use one entry for a direct result.

For a non-promotional Reel that ends on a reveal or a demonstration,
explain the intentional stop in `retention.ending` to omit the call beat.
Keep a requested call. UGC ads and sales letters still require it.

Use the first hook question as the main promise. Mark its answer on
`payoff_beat`. For an immediate result without a question put the reason
in `retention.direct` and mark the result beat. Cite real data in `basis`
when available. Use `change_beat` for the purposeful change or hold. The
check requires these fields, verifies the answer link and refuses questions
left for the last call. Judge the truth and usefulness from the source yourself.
For fixed material map the same cues in the brief and visual plan without
forcing new lines or inventing an offer.

## By format

| Format | How much of the loop |
| --- | --- |
| reel under 20 s | one question from the hook, answered with the turn, then the call or a clean stop |
| reel of 20 to 45 s | the hook's question and one more, opened as the first is answered |
| list or how-to reel, about 45 to 90 s | hook, promise, first value, bridge, second value, bridge, third value, call. The promise is the second line and says what the viewer will have at the end; each bridge is one true line that makes the next value matter |
| story reel | a moment the viewer recognises, what it cost, what changed, one action to try today |
| UGC-style ad | the problem beat carries the stakes; the question is whether the fix works for someone like the viewer; the proof beat is the answer |
| VSL | a chain: each section answers the question of the one before and opens its own; each objection after the first call is a short loop closed before the last call |

Before handing over a story, ask four things of it: does it start on a
moment and not on a topic, does it say why the moment matters, does it show
what changed, and does it leave one thing to do. A "no" names the beat to
rewrite.

## Review after publication

Compare similar topics, lengths, audiences, placements and observation
windows on the same platform. Keep the metric definition and denominator.
Write one observation, two possible explanations, one edit to test and
one measure of success. If there are no owner metrics, propose a test.

| Signal, if available | Next check |
| --- | --- |
| Early swipes | Test the opening image or first line with the body fixed |
| Strong start, drop before the answer | Remove repeated setup or bring the first demonstration forward |
| Peak at a small control or subtitle | Check for confusion at phone size before treating a replay as enthusiasm |
| Late peak | Preview the proof earlier, preserving the full explanation |
| Good completion, little intended action | Check that the action follows from the benefit and that the destination works |

Read [YouTube's curve guide](https://support.google.com/youtube/answer/9314415?hl=en)
and [Shorts definitions](https://support.google.com/youtube/answer/12220281?hl=en-uk).
[Instagram watch time](https://about.fb.com/news/2023/04/instagram-reels-trending-audio-and-gifts-updates/)
includes replays. [Trial Reels](https://about.fb.com/news/2024/12/trial-reels-try-content-non-followers-first/)
can try a concept with non-followers. Separate distribution from controlled
testing. Do not post or change sharing settings without permission.

## Evidence and limits

- [Curiosity experiments](https://pubmed.ncbi.nlm.nih.gov/42112151/) studied
  information seeking in learners. Try making the missing detail visible.
- [Eye tracking across 42 public service films](https://link.springer.com/article/10.1007/s11747-025-01137-x)
  links simpler frames and shorter scenes with attention. Keep one focus,
  preserving reading time. Neither study sets a viral threshold.
- [TikTok Creative Codes](https://ads.tiktok.com/business/en/creative-codes)
  describes ads. [Jenny Hoyos](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/)
  discusses very short stories. [Sydney Morgan](https://blog.youtube/creator-and-artist-stories/how-sydney-morgan-creates-the-smoothest-makeup-transformations/)
  demonstrates a verbal loop. Test these ideas against the film's goal.

- **What Reels ranks.** Instagram's head named watch time, likes per reach
  and sends per reach as the signals that weigh most (January 2025, as
  reported by Social Media Today). The weights are not published.
- **The dopamine claim.** Films that teach this loop say dopamine rises on
  expecting a reward. The finding behind it (Schultz, reviewed 2016) is
  narrower: midbrain dopamine neurons signal the difference between the
  reward received and the one predicted. It was not measured on people
  watching short videos, and a script does not quote it as a fact about its
  viewer.

## Examples to study

[Iván Pulgarino](https://www.instagram.com/reel/DhA41jOPg2c/) turns each
answer into the cause of a new question in a medal story. Resolve the
actual film's promises even where a teaching example leaves its story open.
[Lace](https://www.instagram.com/reel/DgZIiVPR4U-/) puts a change of
scene, missing information and personal stakes in sequence, starting where
the creator's own graph falls, after three to four seconds. Treat these
as editing options. Neither example establishes a universal drop time,
causal effect or guaranteed reach.

[@iamhoniakader](https://www.instagram.com/reel/DfzI2HWtCA7/) names the
list structure above and draws it beside the speaker as it is said. Three
answers suit that example.
[Hilary Zuckerman](https://www.instagram.com/reel/DfWHPChtG_d/) develops one
case from a familiar situation through its cost and turning point to a
specific next step. Reuse one example across the beats so the viewer
can see the difference. Treat illustrated scores as illustrations.

## Where it stops

- A question the film does not answer is bait. The check refuses it.
- Stakes, deadlines and surprises are true (laws 1 and 4).
- The mechanics this loop is compared to, a machine that pays at random so
  the player keeps pulling, are not a model for a film: the viewer is paid
  every time, with the answer they stayed for.
