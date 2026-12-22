---
name: condense
description: 'Condenses a long teaching recording (a masterclass, a course module, a webinar, a workshop session) into the shortest videos that still teach everything it taught, one video per topic, the videos of one recording together no longer than the length asked for (20 minutes by default). It times every word locally in short chunks cut at measured silences and refuses timings in which the speech model looped, reads the whole transcript, writes an outline of every teaching point, keeps the sentences that teach and cuts what a live room needed (greetings, roll calls, chat reading, logistics, repetition, tangents), places each cut inside a measured silence where there is one, renders each video, checks what the result says against what the plan kept, and delivers it with chapters and subtitles. A plan that would drop a teaching point with no stated reason is refused. Works on one recording, on a folder of recordings as a batch that resumes where it stopped, or on a direct link to a file. The source is never modified, nothing is reordered, and no sentence is cut in the middle. Triggers: "condense this video", "shorter version of this masterclass", "cut this webinar down to 20 minutes", "cutdown", "abridged version", "paper edit", "remove the fluff from this recording", "condense every video in this folder", "condensar esse vídeo", "versão condensada", "encurtar a aula", "deixar o vídeo mais curto", "tirar a enrolação", "condensar todos os vídeos da pasta", "/bymax-video:condense".'
user-invocable: true
argument-hint: "[plan | cut | batch] [a recording, a folder of recordings or a link to a file] [the longest length allowed]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - Skill
  - Agent
---

# Condense — everything the recording teaches, in the time it takes to say it

A live class spends most of its time on the room: hello, who is here, read
the chat, say it again for those who joined late. A student who watches the
recording later needs none of that and all of the teaching. This skill does
what a documentary editor calls a paper edit: the cut is decided on the
transcript, sentence by sentence, and only then made on the picture.

It differs from its two neighbours. `/bymax-video:clips` picks a few short
moments and leaves the rest out. `/bymax-video:lesson` keeps every sentence
and removes only the waiting. Condense keeps every **point** and removes
every sentence that does not teach one.

## Laws

1. **The source is never touched.** Every output is a new file in the
   recording's folder.
2. **Everything taught stays.** Before a sentence is chosen, an outline lists
   every point the recording teaches. Each point keeps at least the sentence
   that states it, or carries a reason for being dropped that the user sees.
3. **A cut removes whole sentences, in order.** No sentence is cut in the
   middle and nothing is moved. A kept sentence that leans on a cut one
   ("as I said", "that second one", "this is why") keeps the sentence it
   leans on, or is cut with it.
4. **Nobody says what they did not say.** Two sentences that were apart are
   never joined into a statement the speaker did not make. Read the kept text
   alone, top to bottom, the way the viewer will hear it, before rendering.
5. **Other people own their words.** An audience member's name, question or
   story in their own voice is cut unless the user says that person agreed to
   be published. The teacher's answer is kept when it stands without the
   question.
6. **Timings are checked, never trusted.** A speech model fed a long file
   fails in ways its text does not show. Measured on one 70-minute
   masterclass: timed in four parts, 18 of its minutes came back as one
   sentence written 875 times; timed in five-minute parts, stretches had the
   right words up to 20 s from where they were said and one part had no
   punctuation at all; given a prompt, the model wrote the prompt over the
   opening music and went on writing it over the first three minutes of
   speech; and its default word times put one sentence start in nine more
   than a second from where the attention alignment puts it. So `words` cuts
   the sound at measured silences into chunks of at most 25 s, times each
   alone, and takes each word's time from the model's attention alignment.
   `sentences` refuses timings that hold a loop and marks what is unsure,
   and after the cut `check` compares what the video says with what the
   plan kept. A plan is never written from a transcript a command refused.
7. **Shown before it is cut.** The plan is shown and approved before
   rendering, unless the user asked for the finished file in the same request
   or approved a batch in advance. Either way the plan stays on disk beside
   the video.

## What stays and what goes

| Keep | Cut |
| --- | --- |
| each idea, in the telling that says it most clearly | the same idea said again in other words |
| each step of a method, in the speaker's order | greetings, sound checks, waiting for people to join |
| the reason behind a rule | roll calls and chat messages read aloud |
| one example per point: the one that makes it in the fewest words. A second one only when it shows another side | a second and third example of a point already made |
| a definition the rest of the lesson uses | anything addressed to the live room: "put it in the chat", "raise your hand", breakout instructions |
| each item of a list shown on screen, said once | dates, enrolment offers and announcements that were true that day |
| the instruction of an exercise the viewer can do alone | hosts deciding who speaks next, false starts, "right?", "yeah", "okay so" |
| a question the teacher asks and then answers | an aside that teaches nothing |

An aside that does teach something is a point of its own: it goes into the
outline, and from there into the video of its topic or into the dropped list
with its reason.

## A kept sentence has to stand

The table chooses sentences; these four checks decide whether the choice
teaches. Each one failed in the first videos made with this skill, on a plan
its own author had read and passed.

| Check | What failed | Repair |
| --- | --- | --- |
| a claim keeps the sentence that says why or how | "a niche is specific, which is not the same as narrow" was kept and the sentences that explain the difference were cut; "so it is just a myth that you have to go through HR" was kept and the sentence that says how a manager hires a coach without HR was cut | keep the why, and pay for it with a restatement elsewhere |
| an answer keeps its question, and "that", "this one", "so" keep what they point at | "I don't think a lot at stake means there is no plan B" stayed after the question from the room that raised it was cut | keep both or cut both |
| nothing points at what the viewer cannot see | "if you watched our other class you will already understand why this one is not right"; a host summing up what the room typed in the chat | cut the sentence, or keep one beside it that says the same without the pointer |
| the title and every chapter title is something the video says | a chapter was named after a phrase said once in passing | rename the chapter after what its sentences teach |

## The length is a limit, and it decides how deep the cut goes

The length asked for is what the videos of one recording last **together**:
"no longer than 20 minutes" for a 70-minute class means its topic videos add
up to 20 minutes, not 20 minutes each. Cutting only what the table above
calls fluff rarely gets there. Measured on a 70-minute masterclass: with
every sentence that teaches kept, 54 minutes; with every point kept in its
one clearest telling, 20.

The limit is a ceiling, not a length to reach. When a selection reads well
and is under it, stop there. When there is time left and one video reads
worse than the others, spend it on that video's reasons, never on a second
example in a video that already works.

When the first selection runs past the limit, go down this ladder one rung
at a time, across the whole recording, and stop at the first rung that fits:

| Rung | What goes | What stays of the point |
| --- | --- | --- |
| 1 | second tellings and restatements of a claim | its clearest telling |
| 2 | asides that teach something off the topic | nothing: the point is dropped, with its reason |
| 3 | the second and later examples of a point | its first example |
| 4 | stories and case histories that illustrate a claim already clear | the claim and its reason |
| 5 | the elaboration of a reason | the claim and one sentence of why |
| 6 | the last example of a point | the claim alone |

A claim itself never goes: a point whose claim cannot be kept is dropped by
name, with "left out to fit the length" in its reason, so the user sees it.
A point taught only through a story keeps the sentences of the story that
state the lesson. Say in `plan.md` which rung the plan stopped at, and keep
the fuller selection as `<film>/alternatives/keep-<minutes>min.json` with
its length, so the user can ask for it instead.

## Where things live

`<film>` is `.claude/video/<slug>/`, one folder per recording; `<slug>` is
the name `queue` gives it, or the file name in lower case with hyphens.

| Path | What it holds |
| --- | --- |
| `<film>/material/` | the intake notes, the frame sheet, `prompt.txt`, `silences.json`, `words.json`, `sentences.json`, `transcript.txt` |
| `<film>/audio/` | the sound extracted from the recording and the mixes |
| `<film>/condense/` | `keep.json` and `plan.md` written by you; `condense.json`, `<id>.keep.json` and `<id>.chapters.json` written by `plan`. The command clears its own files here on every run |
| `<film>/cut/` | each rendered video before its sound is levelled, and the word timings of it |
| `<film>/out/` | each finished video `<id>.mp4`, its subtitles and its chapter list |

## What the request is

| The user sent | Do |
| --- | --- |
| one recording | Plan, then Cut |
| a folder of recordings | Batch |
| a link that ends in a media file, or that the user says is a direct download of a recording they own | "A link" below, then as one recording |
| a link to a page of a video platform (a player, a classroom, a meeting recording page) | Do not fetch it. Ask the user to export the original file from that platform and send its path: a page needs their sign-in and gives a compressed copy |

## Plan

1. **Tools.** Read `.claude/video/tools.json`; when it is missing or has no
   `whisper` model, run `/bymax-video:setup` first. Everything here is local:
   no paid tool and no upload.
2. **Intake.** Probe the recording and make a frame sheet of about thirty
   frames (`/bymax-video:video`, `references/intake.md`). Note the length,
   the frame size, the frame rate and whether it is constant, who speaks, and
   what the picture is (slides, a camera, a shared screen). A variable frame
   rate, or one that is not a whole number (29.97, 23.976), is re-encoded
   once to a constant whole rate before anything else, and that copy is the
   recording from here on: the cut is rendered at a whole rate.
3. **Sound.** Extract it once and measure the voice against the room:

   ```bash
   ffmpeg -v error -y -i <recording> -vn -ac 1 -ar 48000 -c:a pcm_s16le <film>/audio/take.wav
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" noise <film>/audio/take.wav
   ```

   A gap under 25 dB is a noisy recording: clean it first
   (`/bymax-video:voice`, "A recording instead of narration") and use the
   cleaned file for the steps below.
4. **Silences.** Measure where the recording is quiet. `--noise` is the
   level halfway between the speech level and the room level printed in
   step 3, rounded to a whole number:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transcript.py" silences <film>/audio/take.wav --out <film>/material/silences.json --noise <level>
   ```

   A recording of speech has a silence every few seconds. A count under one
   per ten seconds means the level is too low: measure again 5 dB higher.
5. **The prompt.** Write `<film>/material/prompt.txt` with the file tool:
   two punctuated sentences in the language spoken, naming the subject, the
   speakers and the terms of the recording as they are spelled (read them
   off the title slide on the frame sheet). The speech model takes its
   punctuation and its spelling from it. Without it a part can come back as
   one unpunctuated run.
6. **Words, then sentences.** The model path is the `whisper` row of
   `tools.json`; prefer a large model. `--dtw` is the alignment preset that
   matches the model file: `large.v3` for `ggml-large-v3.bin`,
   `large.v3.turbo` for `ggml-large-v3-turbo.bin`, `medium` or `small` for
   those. It times each word by where the model's attention reached it, and
   the cuts depend on it. Measured against the silences of the same sound: a
   word started inside a silence 6.4% of the time without it and 0.4% with
   it. Leave it out only when the command fails with it, and say so in the
   report. Timing is slow (measured: about twelve minutes for a 70-minute
   recording on an Apple-silicon laptop with a large model), so run it in
   the background.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transcript.py" words <film>/audio/take.wav --silences <film>/material/silences.json --model <ggml model> --language <code> --prompt-file <film>/material/prompt.txt --dtw <preset> --out <film>/material/words.json
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transcript.py" sentences <film>/material/words.json --silences <film>/material/silences.json --out <film>/material/sentences.json --text <film>/material/transcript.txt
   ```

   `words` prints how many stretches have words faster than speech, where
   the model skipped speech (more than two seconds of voice between two
   words, so something was said that it did not write), which chunks it left
   without words because the model only looped there, and which chunks hold
   far fewer words than their voice. `sentences` exits 1 when a loop is
   still in the timings: never plan from a transcript it refused.

   The transcript is a reading aid, not a record. The model drops a phrase
   now and then, and a second run drops different ones. What is cut is the
   sound between two times, so a dropped phrase inside a kept sentence is
   still in the video; one beside a cut is what the marks and the check
   after the cut exist to catch.

   `sentences` also prints, and writes into the transcript on a line that
   opens with `[--]`, long stretches that have sound
   and no words, one inside a sentence right after that sentence. Look at the frame sheet over each one. A title card, a
   countdown or a break with music is what it should be. Slides changing or
   a person talking means speech was lost: time the recording again with
   `--chunk 15`, and if the stretch is still wordless, stop and tell the
   user which minutes have no transcript.

   It prints how many sentences carry a mark:

   | Mark on the number | Means | Do |
   | --- | --- | --- |
   | `[12]` | a sentence that ends at written punctuation | keep or cut it whole |
   | `[12~]` | the model wrote no punctuation there, so the unit ends where the speaker paused, which can be the middle of a sentence | read it with its neighbours; cut only where a unit ends a sentence |
   | `[12!]` | the time where it meets its marked neighbour is not known: the model skipped speech there, or its words come faster than speech | never cut between two marked sentences: keep both or cut both |

7. **Read `transcript.txt` whole**, every line, before choosing anything.
   Each line is `[number] time sentence`. A long recording is read in
   several calls; a summary of it is not a reading.
8. **Write the outline.** List every point the recording teaches, in the
   speaker's order, each named as the claim it makes ("the right client is
   the one you have instant credibility with", never "credibility"), with
   the sentences where it is taught. A point is a concept, a step, a rule, a
   definition, a list item, an example that carries an idea, or an
   instruction the viewer can act on.
9. **Decide the videos.** One video per topic that can be watched alone: a
   class that teaches a format, then a checklist, then a list of mistakes
   gives three. Each gets an id of letters, digits and hyphens that sorts in
   the order to watch (`1-...`, `2-...`), a title, and three or more
   chapters, each named by what the viewer can do after it.
10. **Choose the kept sentences** of each video with the table above, then
   read the kept text alone against laws 3 and 4 and the four checks of "A
   kept sentence has to stand".
11. **Write `<film>/condense/keep.json`** with the file tool:

    ```json
    {
      "points": [
        {"point": "The right client is the one you have instant credibility with", "sentences": ["248-266"]},
        {"point": "Dates of the next live session", "dropped": "true only on the day it was recorded"}
      ],
      "videos": [
        {"id": "choose-your-ideal-client", "title": "Choose your ideal client",
         "keep": ["38-46", 62, "236-249"],
         "chapters": [{"sentence": 38, "title": "Why the order of steps matters"}]}
      ]
    }
    ```

    An entry of `keep` or `sentences` is one sentence number or an inclusive
    range. Entries ascend. The first chapter opens on the first kept
    sentence.
12. **Build the plan.** `--fps` is the recording's constant frame rate and
    `--target` the longest the videos may last together, in seconds:

    ```bash
    python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-condense.py" plan <film>/material/sentences.json <film>/condense/keep.json --silences <film>/material/silences.json --audio <film>/audio/take.wav --out-dir <film>/condense --fps <rate> --target <seconds>
    ```

    It exits 1 and leaves no file to render when a sentence does not exist
    or goes back in the recording, a point has neither a kept sentence nor a
    reason, or the videos together run past the target: then go down the
    ladder above and build again. It prints the total against the target
    and, per video, the length, the share of the recording kept, the number
    of cuts, and every
    cut end to look at (`loose`). One with no measured silence in reach sits
    where two sentences run together: with `--audio` it is cut at the
    quietest point just before the next word (measured on 304 part ends of
    one class: 45 sat in sound at the word time, 26 at the quietest point).
    One that falls between two sentences marked `!` has no known time: keep
    both sentences or cut both, and build again until none is left. Then it
    prints every point that keeps under half of its
    sentences (`thin`) and every dropped point. Read each `thin` line: a
    point kept in one clear telling is the goal; a point left without its
    claim is a loss to repair.
13. **A reading by someone who did not choose.** The one who chose the
    sentences reads the meaning back into them. Hand the plan to a subagent
    that starts with nothing from this conversation: `transcript.txt`,
    `keep.json`, what the user asked for, the four checks, and the request to
    read each video's kept sentences alone as its viewer, judge whether a
    student who watched only that video could do what it teaches, and name by
    sentence number what to restore and what to cut to pay for it. Check each
    of its claims in the transcript, apply the ones that hold, and build the
    plan again. One round. Measured on five videos their planner had passed:
    the fresh reader judged one not good enough to teach from, and thirteen
    sentences of explanation went back into it. Without a subagent, say in
    `plan.md` that the plan was read only by its author.
14. **Write `<film>/condense/plan.md`** for the user: the length before and
    after, each video with its length and chapters, the rung of the ladder
    the plan stopped at, the outline with what is kept of each point, the
    dropped points with reasons, what was cut by kind with one quoted
    example of each kind, and the fuller alternative with its length. Show
    it and ask: approve, or change by point or by sentence number. **Stop**,
    unless law 7 says go.

## Cut

1. **Render each video** from its kept stretches. Every time is on the frame
   grid, so picture and sound come out the same length:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-lesson.py" cut <recording> <film>/condense/<id>.keep.json --out <film>/cut/<id>.mp4 --fps <rate>
   ```

2. **Check what it says.** Time the words of the rendered video and compare
   them with what the plan kept:

   ```bash
   ffmpeg -v error -y -i <film>/cut/<id>.mp4 -vn -ac 1 -ar 48000 -c:a pcm_s16le <film>/cut/<id>.wav
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transcript.py" silences <film>/cut/<id>.wav --out <film>/cut/<id>-silences.json --noise <level>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-transcript.py" words <film>/cut/<id>.wav --silences <film>/cut/<id>-silences.json --model <ggml model> --language <code> --prompt-file <film>/material/prompt.txt --dtw <preset> --out <film>/cut/<id>-words.json
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-condense.py" check <film>/condense/condense.json <id> <film>/cut/<id>-words.json
   ```

   It prints the share of the kept words heard in order, every difference of
   three or more words, and every shorter one beside a cut,
   the video's opening and end included. It exits 1 under 90%. Read
   each:

   | The line shows | It is | Do |
   | --- | --- | --- |
   | kept "" heard "RIGHT" or "SO" or "YOU KNOW", or one small word for another | the model hearing a filler differently on this run | nothing |
   | kept one or two words, heard "" , at the very start or end of a stretch | a filler the cut trimmed, or the model dropping it | nothing when the words are "RIGHT", "SO", "AND"; else look at the row below |
   | kept three or more words in a row, heard "" | a cut that removed speech the plan kept, or the checking run dropping a phrase that is there | hear those seconds alone first (below); only when the words are missing there too, keep the neighbouring sentence on that side, or cut the clipped sentence too, in `keep.json`, then build and render again |
   | kept "", heard three or more words that belong to a cut sentence | a cut that let a cut sentence in | the same |
   | kept "", heard three or more words that are in no sentence of the transcript | speech inside a kept stretch that the first hearing dropped, or words this run made up | hear those seconds alone; said there, they are in the video and stay in its subtitles |

   To hear a stretch alone, cut fifteen seconds around the time the line
   gives and time its words; `<from>` and `<to>` are seconds of the rendered
   video:

   ```bash
   ffmpeg -v error -y -ss <from> -to <to> -i <film>/cut/<id>.wav -ar 16000 -ac 1 <film>/cut/<id>-piece.wav
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-words.py" <film>/cut/<id>-piece.wav --model <ggml model> --language <code> --out <film>/cut/<id>-piece.json
   ```

   Measured: of the lines of five videos, one reported seven kept words as
   missing; heard alone, all seven were there.

   An exit of 1 means whole sentences are missing: find out why before
   anything else. Stop after two rounds of repairs: report what is left with
   its times instead of chasing the last small word.
3. **Level the sound.** Write `<film>/audio/<id>-mix.json` as
   `{"duration": <length of the cut>, "voices": [{"file": "../cut/<id>.wav", "start": 0}]}`,
   mix it and put it on the picture (`/bymax-video:voice`, "Mix"):

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" mix <film>/audio/<id>-mix.json --out <film>/audio/<id>-mix.m4a
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" mux <film>/cut/<id>.mp4 <film>/audio/<id>-mix.m4a --out <film>/out/<id>.mp4
   ```

   A voice whose peaks already sit at the ceiling comes out one or two units
   under the −14 LUFS the delivery check wants, and asking the mix for more
   changes nothing (measured: −16.0 at `--lufs -14`, −15.8 at `--lufs -12`).
   When step 5 reports that, lift the mix by the shortfall through a limiter
   and put that file on the picture instead. `<gain>` is 10 to the power of
   the shortfall divided by 20: 1.12 for one unit, 1.26 for two. The limiter
   takes part of the lift back (measured: a lift of 1.8 units raised the
   loudness by 0.9), so measure the result and, when it is still short, run
   the command again on the mix with the gain raised by what is missing.

   ```bash
   ffmpeg -v error -y -i <film>/audio/<id>-mix.m4a -af "alimiter=level_in=<gain>:limit=0.8:attack=5:release=60:level=false" -c:a aac -b:a 192k <film>/audio/<id>-level.m4a
   ```

   It takes one or two decibels off the loudest peaks. Measured on five
   videos: after one lift one of them was still at −15.2, and after the
   second all five were between −14.5 and −14.7.
4. **Chapters and subtitles**, as `/bymax-video:lesson` "Finish"
   describes, from `<film>/condense/<id>.chapters.json` and the finished
   file. The chapter command refuses a list a video page would ignore: fewer
   than three chapters, or one shorter than 10 s. The subtitles are not
   heard a second time: they are written from the word timings step 2
   already checked against the plan, then put through the same check:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-condense.py" subtitles <film>/cut/<id>-words.json --out <film>/out/<id>.srt --report <film>/condense/condense.json --id <id>
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-lesson.py" srt-check <film>/out/<id>.srt --chars 42
   ```

   Every word heard is in one cue, as the model wrote it. Measured: a second
   hearing of a whole finished video left 30 s of it with no line, and the
   readability check passed that file, since it reads each cue and not the
   time between two. The hearing of step 2 drops phrases too, so with
   `--report` a phrase the plan kept and that hearing lacks goes back in from
   the plan, and each one is printed as "taken from the plan". Measured on
   five videos: four phrases of seven or more words, all four in the sound
   when heard alone. Then read the file whole and fix it with the file tool:
   a phrase taken from the plan arrives in lower case with no punctuation; a
   capital in the middle of a sentence marks where two chunks met; names,
   figures and terms of the subject are what the model mishears.
5. **Measure and look.** Run the delivery check at the recording's own size
   with `--allow-empty` (a slide may leave a third of the frame flat) and
   `--max-duration` at the target, and read its frame sheet
   (`/bymax-video:compose`, `references/delivery.md`). On a recording of
   slides, look at the frame at each chapter's start: the slide on screen is
   the one the voice is on.
6. **Report**, per video: the file, the length before and after, the share
   of the kept words heard, the differences listed and what was done
   about each, the measured loudness and peak, the chapters, the dropped
   points with their reasons, and the sentence: "I did not listen to this;
   please play it once before it replaces the original."

## A link

A direct link is fetched only after the user has seen what will be
downloaded. The link is never typed into a command: write a curl config file
with the file tool, `<film>/material/fetch.curl`, holding the one line
`url = "<the link>"`.

```bash
curl --silent --head --location --proto '=https' --config <film>/material/fetch.curl
```

Tell the user the file name, the size and the host from the headers and ask
before downloading. Then:

```bash
curl --fail --location --proto '=https' --config <film>/material/fetch.curl --output <film>/material/source.<ext>
ffprobe -v error -show_entries format=duration:stream=codec_type <film>/material/source.<ext>
```

A download with no video stream is deleted and reported, not processed. A
link that answers with a sign-in page is a platform page: see the table
above.

## Batch

1. List the folder. The project folder is `.claude/video`:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-condense.py" queue <folder> --project .claude/video --out .claude/video/queue.json
   ```

   Each row is a recording with its folder name, its length and its stage
   read from the files that exist: `new`, `timed` (words are timed),
   `planned` (a plan was built), `done` (every video of its plan is in
   `out/`), or `unreadable`. It exits 1 when two files would share a folder
   name.
2. Ask once, before the first recording: the longest length allowed; whether
   plans are approved in advance (recommended for a batch: every `plan.md`
   stays beside its video for review) or each plan waits for a yes; and
   whether to stop at the first failure or go on.
3. Process the recordings that are not `done`, one at a time: rendering and
   timing use the whole machine. A transcript is long, so hand each
   recording to a subagent when the session has one, with the recording's
   path, its `<film>` folder, the target length, the approval the user gave
   and the instruction to follow this skill's Plan and Cut for that one
   recording and return only its report. Without a subagent, process one
   recording per turn and say which is next.
4. After each recording, run `queue` again and append its report to
   `.claude/video/condense-batch.md`. A recording that fails is written
   there with the command and its message, and the batch goes on unless the
   user asked to stop.
5. End with the table: each recording, its stage, the length before and
   after, and what still needs the user (a plan to approve, a failure, a
   file to listen to).

## Taste

For each finished lesson apply the teaching guidance in `/bymax-video:script`,
`references/retention.md`. Identify the task, a useful change of view and the
working result. Preserve the lesson's substance. Before handover include the
visual review from `/bymax-video:compose`, `references/delivery.md`. When
the renderer already checks technical delivery, verify the plan separately
with `--visual-only` and include `story` in the plan.

- The measure is not how much was cut but whether a student who watched only
  the condensed video could do what the class taught.
- Prefer the telling the teacher reached last: the first attempt at an idea
  is often the search for it.
- Keep the question that sets up an idea and the first sentence of its
  answer together; a point that arrives without its question feels like a
  list.
- Keep one breath of the teacher's personality per chapter. A condensed
  lesson that sounds like a list of rules teaches less than one that sounds
  like a person.
- When two teachers say the same thing, keep the one whose sentence needs
  nothing before it.
