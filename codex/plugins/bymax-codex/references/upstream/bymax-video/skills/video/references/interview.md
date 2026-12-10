# Interview — the questions, and when each is asked

Ask with the question tool when the session has one, otherwise as numbered
options in a plain message, and wait for the answer. At most four questions a
message: a round with more open questions is asked in two. Every question carries two to four suggested answers, the recommended
one first and marked, and the user can always answer in their own words.

**Skip a question the request or the material already answered**, and say in
one line what you took as given ("9:16 for Reels, from your message"). Write
the suggestions for this film: name the user's own files, lines and screens in
them. A suggestion that would fit any film is too vague to choose from.

## Round 1 — what the film is

| Question | Asked when | Suggestions to adapt |
| --- | --- | --- |
| What kind of film is it? | the request does not say, or says "ad", "sales video", "VSL" or "UGC" | a reel in the house style (recommended for showing the product in use) · a UGC-style ad: a person talking to the feed, 15 to 30 s · a short sales letter: the whole case for one offer, 60 to 120 s · a sales letter for a page, as long as its traffic calls for. The last three follow `/bymax-video:script` |
| What is the call to action, and what is the last screen? | always, even when the brand kit has an end card: then the kit's card is the recommended answer and the question is whether it stays | the brand kit's end card as it is, quoted: headline, line, link (recommended when the kit has one) · a spoken call before it ("save this", "comment a word", "follow for the next one") plus the end card · the call of the reference video, rewritten for this product (recommended when the film starts from a video that performed, see "Keeping what worked") · no call, the logo alone |
| Where will it be posted? | no platform was given | Instagram Reels, 9:16 (recommended) · Reels, TikTok and Shorts together (narrower safe area, captions sit higher) · Stories, 9:16, up to 15 s · landscape 16:9 |
| How long? | always, unless the request gave a length | one recommended length in seconds with the reason, then a shorter and a longer one, each with what it gains and what it drops. The numbers come from "Suggesting the length", never from habit |
| Who is on screen? | the material allows more than one answer | the presenter beside the app (recommended when there is footage of a face and a screen recording) · the presenter full screen with cards · the app alone with a narrator · a mascot or illustration with a narrator |
| Where does the script come from? | no script was given | cut it from what is said in the recording (recommended when someone speaks) · I write it from your material and show it in the brief · written from a saved pattern (recommended when `.claude/video/patterns/` holds one that fits and has numbers behind it) · you send it |

## Round 2 — how it looks and sounds

| Question | Asked when | Suggestions to adapt |
| --- | --- | --- |
| Which look? | the request names no style | the house style (recommended): face beside the app in a phone frame, glass cards, two-word captions, end card · the same without the face · a split explainer, presenter below and the explanation built above · something else, described. Always with the colours proposed for this film (see "Suggesting the look") |
| Which backdrop, and how soft? | always: the backdrop is never left to a default | a clip generated for this film with the video tool this session reaches, named (Buzzy, Runway or another), and described here before anything is made: what it shows, the place, the light, the camera, the length (recommended when such a tool is reachable; paid, goes into the permission question) · the same, from your own description of the scene · a video you already have, by its path, softened the same way · the presenter's own footage or the brand's artwork (free; recommended when no video tool is reachable). Each with the softness proposed: softly blurred and dimmed, so it never draws the eye from what sits over it (recommended) · sharp and dimmed · heavily blurred, only colour and shape (see "Suggesting the backdrop") |
| Which effects? | always: an effects plan is proposed for this film, beat by beat, with a suggestion and alternatives, and approved before the brief | see "Suggesting effects" below |
| How is the recorded voice treated? | the film uses recorded speech | see "Suggesting the voice treatment" below |
| Whose voice, and on which model? | the film has narration; asked even when the brand kit has a voice, which is then the recommended answer | the presenter's own recorded audio (recommended when it is clean) · the brand kit's voice on its model, both named (recommended when the kit has one) · a voice of an earlier film of this brand, named · three voices found for the language and the tone, each with its description, on the recommended model (see "Suggesting the voice and its model") · you record it and send it |
| Music and sound effects? | not stated | a quiet bed under the voice, generated (paid) · your own track · sound effects on the cuts and cards only · none |
| Captions? | not stated | on, two words at a time in the brand colours (recommended: many viewers watch muted) · on, another style from the catalogue · off |
| Which cover? | always | a frame of the film, named by its beat, usually the hook with its headline (recommended, free) · a cover composed for the grid from the brand kit: the headline large, the mascot or the product, the logo (free) · an image generated with a tool this session can reach, named (Buzzy, Runway or another), from a description shown first (paid, goes into the permission question) · none, the platform picks a frame |

## The call to action, the last screen and the cover

These three are never left to a default the user did not see. For each, say
what the viewer will see and for how long:

- **The call** is one action, in the words that will be spoken or shown, and
  where it falls (the last line before the end card, or on it). Suggest the
  one that fits the goal: "save" for something to come back to, "comment a
  word" to start a conversation, "send to" for something shared, the link or
  the store for an install.
- **The last screen** is described element by element: background, logo,
  headline, line, link, mascot. When the brand's earlier films end on the
  same card, propose that card and say it keeps the series recognisable.
  The mascot's line says which pose and whether it moves, from the kit's
  `end_card.mascot`; a mascot that moves where the earlier films keep it
  still is offered as a change, never chosen silently.
- **The cover** is a still of 1080×1920 delivered beside the film. A profile
  grid crops it: keep the headline and the subject inside the middle
  1080×1080, and say that the platform's crop may differ. Each suggestion
  names its source: which frame, which kit assets, or which tool and what it
  would be asked to draw.

## Suggesting the voice and its model

A generated voice is two choices, and both are asked: **which voice** and
**which model** reads it. Neither is picked silently, and a cheaper or faster
model is never swapped in without saying so.

- **The model.** Read the models the session's tools list, and recommend the
  provider's newest expressive speech model that speaks the film's language:
  at this writing ElevenLabs v4 (`eleven_v4`) wherever it is listed. Name one
  alternative with its trade ("the flash model: faster and cheaper, flatter
  delivery"), and another provider only when the recommended one has no
  voice for the language. A model the user named for the brand is saved in
  the brand kit and is the default from then on.
- **The voice.** First the brand kit's voice; then a voice used in an
  earlier film of the brand (the ledgers under `.claude/video/` name it);
  then a search of the provider's voices for the language, the accent and
  the tone, offering three with the catalogue's own description. A voice id
  from one connector of a provider is tried on another connector of the same
  provider before a look-alike is proposed: the catalogue a tool lists is
  often a sample, not the limit.
- Say what cannot be judged here: how the voice sounds, its accent and how it
  says the brand name are the user's to confirm by ear. Say that a second
  take with another voice is another paid call.
- The answer is written to the brand kit (`voice.provider`, `voice.model`,
  `voice.voice_id`, `voice.name`), so the next film starts from it.

## Suggesting the voice treatment

Recorded speech is always measured and always treated before the film is
built (`/bymax-video:voice`, "A recording instead of narration"). Report the
three numbers of the measurement first: the speech level, the room level and
the gap between them. Then ask, recommended answer first:

| The measurement says | Recommend | Offer as well |
| --- | --- | --- |
| the room is far under the voice (a gap of 25 dB or more) | the local clean, light: rumble out, a few decibels of steady noise, sharp s sounds tamed. Free, nothing leaves the machine | use the recording untouched |
| the room is close to the voice (under 25 dB) | the local clean, medium, then measured again and reported | strong · a neural denoiser installed on this machine, when the user agrees to the install · a provider's voice isolation, named, with its cost and that the recording is uploaded · record again |
| the local clean ran and the gap is still under 25 dB, or the user says the voice is still hard to follow | a provider's voice isolation when one is reachable, otherwise the neural denoiser | record again, with what to change: closer to the microphone, the fan off, a room with soft surfaces |

Say what a filter cannot do: it removes steady noise (a fan, hum, hiss,
traffic far away). A second voice, music in the room and strong echo need a
neural model or a provider, and echo is the one that is best fixed by
recording again. Say that you measured and did not listen, and send a short
before-and-after excerpt for the user's ear.

## Suggesting the length

The recommended length is a number of seconds with its source said in the
same line. Take it from the first of these that applies:

1. **The example.** A reference video or a research report exists: start
   from the length of the videos whose pattern is kept (the reference's own
   length, or the median and range of the chosen videos of that pattern),
   then add what this film shows that they did not, and say both numbers
   ("the five ready-workout videos run 11 to 47 s, median 26 s; the app in
   use adds two beats, so 34 s").
2. **The script.** A script was given or cut from a recording: the spoken
   words at the language's pace (about 2.5 words a second in Portuguese or
   English) plus the end card. A length the script cannot fill is not
   offered.
3. **The kind of film**, when neither exists:

   | The film is | Suggest | Why |
   | --- | --- | --- |
   | one joke, one reaction, a trend | 7 to 15 s | the shortest videos lead on plays; nothing in it survives a second idea |
   | one tip, one routine or list to save | 15 to 30 s | long enough to be useful, short enough to be watched to the end and saved |
   | the product in use, a how-to, a before and after | 30 to 45 s (the default for a film that shows an app) | each action on screen needs 5 to 7 s to be read; under 30 s the demonstration blurs |
   | a story, a lesson with several steps | 45 to 90 s | measured engagement is highest between 30 and 90 s when the content holds attention |

Say what the published numbers do and do not support. Read in December
2026, and they disagree with each other: one study of brand Reels found the
highest engagement and median plays at 45 to 60 s (Socialinsider); another
found reach within 3% across every length under 90 s (Buffer); on TikTok one
found the highest engagement near 30 s (Socialinsider), one between 30 and
90 s (FanpageKarma), and one the most plays under 15 s (Virlo). Instagram's
own guidance names no ideal length, ranks by watch time and completion, and
shows Reels to people who do not follow the account only up to 3 minutes.
So: the length is the shortest one in which every beat can be read, inside
the band for its kind; never past 90 s for a film meant to be discovered
unless the user asks; and these figures are checked again with a web search
when they are more than a few months old or the user asks what performs now.

A longer film is offered only with what fills it. "45 s" with the same
beats stretched is a worse film, and the suggestion says so.

## Keeping what worked

When the film starts from a reference video or from a research report
(`/bymax-video:reference`, `/bymax-video:trends`), look at that video's hook
and its call to action before writing suggestions.

- **It performed, and there are numbers to show it** (the research ranked
  it, or the user gave its counts): the recommended answer is to keep the
  kind of hook and the kind of call it used. Show three lines for each: what
  the original does in your own words (one short quote at most), the line
  written for this product, and where it falls and what is on screen while
  it is said. Give the number that backs it ("saved by 41% of the people who
  liked it; the sample's median is 15%").
- **Nothing says how it performed** (a video the user liked): offer the same
  pattern as one option among the others, not as the recommendation, and say
  no measure backs it.
- What is kept is the way it worked, and it is kept closely: the same kind
  of hook, the same order of beats, the same pacing, the same kind of call.
  What is never kept is the video: its words, its footage, its art, its
  music, its person. Every line is written fresh for this product and the
  people it is for, so the result is recognisably the user's, not a copy.

## A film that sells

A UGC-style ad or a sales letter adds questions no reel needs. Ask the ones
the request and the material leave open, each with suggestions written from
the product:

| Question | Asked when | Suggestions to adapt |
| --- | --- | --- |
| Who speaks, and did they use the product? | a UGC-style ad | a customer or creator who used it and agreed to appear (recommended when such a recording exists) · the founder, as the founder · a narrator over the app in use · a generated presenter as an announcer, labelled as generated |
| How is it labelled as advertising? | the speaker was paid, given the product or works for the brand, or the film runs as an ad | the platform's partnership label plus a plain line on screen (recommended) · a spoken line at the start · the user states no label applies, and why |
| What proof exists, and may it be shown? | always | each item the material holds, named, with whether its source and permission are on file |
| What is the offer, its price and its guarantee? | a sales letter | read from the page or the material when it is there, quoted for confirmation |
| Is any deadline or limit real? | the request mentions one | yes, until a date the user gives · no: the film has none |

An answer that leaves a claim without a source removes the claim from the
script (`/bymax-video:script`, `references/claims.md`).

## Suggesting the look

The look is proposed, never left to a default: a flat brand gradient behind
small elements is what a template looks like.

1. Read `.claude/video/films.json` and name what the last two films used:
   the wash colour, the accent, the backdrop footage.
2. Propose the backdrop with its own question ("Suggesting the backdrop").
3. Propose a wash and an accent from the brand kit that differ from those
   two films, and show them: two or three frames of the hook rendered with
   the candidates, side by side, cost nothing and settle it faster than
   words.
4. Say how large the subject is: the phone, the mascot, the headline
   (`/bymax-video:compose`, `references/house-style.md`, "Sizes").

## Suggesting the backdrop

The backdrop question is asked for every film, with a real proposal in each
answer. It has two halves: where the picture comes from, and how soft it is.

**Where it comes from.** Look at the tool list first (`tool-access.md`): a
generated clip is offered only when a video tool is reachable, and it is
named in the answer.

| Source | Offered when | What the answer says |
| --- | --- | --- |
| a clip generated for this film | a video tool is reachable (Buzzy, Runway or another) | the scene in two or three lines written from the script: who or what is in it, the place, the light, the camera move, the length, and the tool and model; that it is paid, and that nothing is generated before the permission question |
| the user's own description | the same | "describe the scene you want and I write the prompt from it": the user's words are kept and only what a generator needs is added (no text, no logos, no face to get wrong, the format) |
| a video the user already has | always | which file, if the material has one that fits, or "send me the path"; it is softened and dimmed like any other, and it must be theirs to use |
| the presenter's footage, or the brand's artwork | the material or the brand kit has it | which file, and what it looks like behind the scenes of this film |

Describe the proposed clip so the user can picture it and change it: "a
runner in silhouette beside a pond at sunrise, seen from the side, the camera
moving with them, 10 s" can be answered with "make it a track at night".
"A running video" cannot. Propose a scene the films in
`.claude/video/films.json` did not use, and never a clip one of them used.
When no video tool is reachable, say so in the question and name what would
add one (`/bymax-video:generate`), then recommend the free source.

**How soft.** The backdrop is behind the subject, never the subject: a sharp,
busy clip pulls the eye from the phone, the cards and the captions over it.
Propose the softness with the source and say why:

| Softness | What it is | Fits |
| --- | --- | --- |
| softly blurred and dimmed (recommended) | a light blur over the whole clip and the dark wash; shapes and light stay, detail goes | almost every film: the scene is recognised and the content wins |
| sharp and dimmed | the wash alone | a calm clip with little movement, or a beat where the footage is the point |
| heavily blurred | only colour and large shapes | a busy clip, a face that should not be recognised, small text over it |

Show it when the user hesitates: one frame of the hook over each softness,
side by side, costs nothing. The numbers behind each level are in
`/bymax-video:compose` (`references/house-style.md`, "Backdrop").

## Suggesting effects

The effects are proposed by you, for this film, and approved by the user
before anything is built. Never ask "which effects do you want?" bare, and
never build on an effect the user has not seen named.

**When.** As soon as the film's shape is known: who is on screen, the
material in hand, and the script or its outline. With a script, in round 2.
Without one, right after the script is written and before the brief is
shown. A film is never briefed with its effects undecided.

**How.** Read the film first: the script beat by beat, what each line has to
make the viewer see, and what the material can carry (a face, a screen
recording, pictures, nothing). Read the catalogue's table and the entries of
the candidates (`/bymax-video:effects`). Then write the effects plan, one row
per beat:

| Beat | The line | Suggested | Why here | Alternatives | Needs |
| --- | --- | --- | --- | --- | --- |
| Hook, 0.0–3.1 | "…" | `glass-box` with the title on it | an opening that says the film is edited, on the footage itself | `kinetic-title` over the take (plainer) · `punch-in` on the first word | local |
| Three things it does, 3.2–6.4 | "…" | `panel-rail`, one card per thing | each named item gets a picture the moment it is said | `side-list` (plainer) · `icon-badge` per item | local |
| The room changes, 28.8–30.5 | "…" | `background-swap` | the line is about this change | a `prompt-chip` over a blurred backdrop (free) · leave it out | cut-out, and a new plate |

- **Suggested** is one effect per beat, the one that carries the line. A
  beat that needs none says "captions only", and that is a valid row.
- **Alternatives** are real ones: a plainer effect that costs nothing, and a
  richer one when it exists, each with what it needs.
- **Needs** is in the user's words: nothing, a cut-out of the person (and
  which way, free or paid), a paid generation with the tool named, an
  asset the user must send. A `recipe` entry is marked "test-rendered
  first".
- Under the table, one line of judgement: how many showpiece effects the
  plan has (one is a feature, one on every beat is noise), and what the
  plan adds to the cost and to the time.

**The question.** Show the plan and ask once, with these answers adapted to
the film:

1. **The plan as suggested** (recommended).
2. **The same plan with only free effects**: name the rows that change and
   what each becomes.
3. **Plain**: the house set only (captions, glass cards, the phone frame
   with the recording, a tap marker, the end card).
4. **I will change rows**: the user names beats; replace them, show the
   changed rows and ask again.

The approved plan is the "Effect" column of the brief's storyboard,
unchanged. An effect added or swapped later is asked for again, with its
row.

An effect the user named that is not in the catalogue is not refused:
describe how you would build it and what it needs, as a row of the plan.

When the user points at a reference video, list the effects you saw in it by
catalogue name, mark which the film's material can support, and put them in
the plan as suggestions rather than using all of them.

## Round 3 — permission

The permission question of `tool-access.md`, with everything the answers
above now require. Asked even when round 2 was skipped.

## After the answers

Repeat back in three lines what was decided before writing the brief. An
answer that contradicts the material ("use my recording" when the recording
is horizontal) is settled now, with the fix you recommend, not discovered in
production.
