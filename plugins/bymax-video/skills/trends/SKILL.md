---
name: trends
description: 'Research of what is performing in short video on a subject, on TikTok and Instagram: it scans a sample large enough to compare (sixty videos or more, thirty measured), ranks it by the numbers each page showed, and reports a shortlist where every video has its link and the measured reason it was chosen. Then it reads the chosen videos (hook, structure, speech, cuts, animation points) and extracts the patterns they share, ending in concepts for your own product. It works without a sign-in wherever the platforms allow, and asks for your signed-in browser only for what they hide. Read-only: it never likes, follows, comments or signs in, and it downloads a video only when you approve that download. Triggers: "what is going viral about", "research reels about", "find viral videos on", "trending hooks", "o que está viralizando sobre", "pesquisar reels sobre", "vídeos virais de", "ganchos que estão funcionando", "/bymax-video:trends".'
user-invocable: true
argument-hint: "<subject> [instagram | tiktok | both] [accounts to include]"
allowed-tools:
  - Bash
  - Read
  - Write
  - Edit
  - Glob
  - AskUserQuestion
  - ToolSearch
  - Skill
---

# Trends — what is performing on a subject, with the evidence

The output is a ranked sample and the patterns in it: which videos stand out,
by which numbers, what they have in common, and what the user's own film
could take from that. It is not a list of videos to imitate.

No platform publishes "the most viral videos about a subject". The method is
to gather the candidates its subject pages show, measure each one, and let
arithmetic pick. No browser tool is pre-approved by this skill: each site is
opened with the permission the session asks for.

## Laws

1. **The choice is arithmetic.** A video enters the shortlist because the
   ranking script put it there, and the report gives the numbers. Never pick
   by impression, and never call a video "viral" without its counts.
2. **A sample, not a handful.** The run is reported as thin when fewer than
   thirty on-subject videos could be measured; a thin run says so in the
   first line of its report and calls its patterns examples.
3. **Every chosen video has its link and its reason.** The link is the page's
   own address. The reason is what the script printed, in the user's
   language, plus one line of yours on what the video is.
4. **No sign-in first.** Read what the platforms show to anyone before asking
   the user for anything. Ask for the signed-in browser only for what the run
   still lacks, and say what that is.
5. **Read-only, and the user's sign-in is theirs.** Never like, follow,
   comment, save, share, message, post or change a setting. Never sign in,
   type a password or a code, enter a birthday, or accept a sign-up prompt:
   read past it or stop. A CAPTCHA, a "confirm it is you" or a "try again
   later" ends the reading on that platform for this run: report it, never
   work around it.
6. **At reading pace.** One page at a time, a pause between pages, nothing
   beyond the ceilings in "Size of the run". The helper script holds a closed
   set of moves on purpose; do not reach around it with other page scripts,
   private endpoints or a scraper.
7. **A download is asked for.** Nothing is saved from a platform without the
   user approving that list of files in this run. The files stay in the
   research folder, are used to read the video only, and never enter a film.
8. **The way it worked, never the video.** The report describes kinds of
   hook and structure in your own words, with at most one short quoted hook
   per video and its account named. No script is transcribed, and no
   creator's film is proposed as something to remake shot for shot. What a
   concept reproduces is how the video earned its numbers (the kind of hook,
   the order of beats, the pacing, the kind of call), made over for the
   user's product: its own words, its own screens, its own examples.
9. **Numbers are what the page showed, on the day it was read.** Search,
   hashtag and explore pages are ranked for a region and, signed in, for an
   account: the sample is "what these pages showed", never "the most viral
   in the world".

## Size of the run

| | Default | Ceiling |
| --- | --- | --- |
| videos scanned a platform (link, account, card text) | 60 | 200 |
| videos measured (their own page opened for the counts) | 30 | 60 |
| videos read in depth | 10 | 15 |
| videos of one account in the shortlist | 2 | 3 |

Tell the user these numbers before starting and let them change them. More
than a ceiling is several runs on different days.

## How pages are read

Three readers, in this order. Say in the report which one the run used.

| Reader | When | Notes |
| --- | --- | --- |
| A browser tool of the session, signed out | first | Isolated from the user's accounts. A platform may refuse an embedded browser a page it gives an ordinary one; then use the next reader for that page. |
| The user's own browser through `video-browser.py` | macOS; when the session has no browser tool, when a page refuses the first reader, or when a signed-in page is needed | Reads only. It acts with whatever sign-in that browser already has, so say so before using it. |
| A browser tool of the session, with the user signed in there | when the user prefers to sign in inside that browser | They sign in themselves; you never type a credential. |

What each platform shows to each reader, and which pages to open, is in
`references/platforms.md`.

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-browser.py" list
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-browser.py" open <url> --browser "<name>"
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-browser.py" links --browser "<name>" --tab <id>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-browser.py" read --browser "<name>" --tab <id>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-browser.py" scroll --browser "<name>" --tab <id>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-browser.py" close --browser "<name>" --tab <id>
```

The script answers in JSON with a `state`:

| State | Meaning | Do |
| --- | --- | --- |
| `open` | the page is readable | read it |
| `signed_out` | the platform sent the tab to its sign-in page | ask the user to sign in to that platform in that browser and say when it is done, or go on without that page |
| `javascript_off` | the browser's switch "Allow JavaScript from Apple Events" is off | ask the user to turn it on themselves (View, Developer), say what it does (lets scripts on this Mac run code in their tabs) and that they may turn it off after the run. Never change it for them. |
| `automation_denied` | macOS has not been told this app may control the browser | ask the user to allow it in the prompt, or in System Settings, Privacy & Security, Automation |
| `challenge` | a CAPTCHA, a verification or a rate limit | stop on that platform (law 5) |
| `refused` | the address is not a readable page of a listed platform | do not look for another way in |
| `elsewhere` | the tab no longer shows a readable page of a listed platform, so nothing was read from it | close the tab and open the address again, or go on without that page |

Use only tab ids that `open` returned in this run, and close every one.

## Procedure

1. **Scope.** Ask what is open, with suggestions: the subject in the words
   the audience searches for it (offer three to five phrasings and hashtags,
   in the audience's language), the platforms, the country, accounts to
   include or leave out, and the sizes above.
2. **Say what will happen, and ask once.** Which platforms will be opened and
   with which reader, that the reading is automated and small, that the
   platforms' terms restrict automated access, and, when the user's own
   browser will be used, that it acts under the accounts signed in there and
   an account can be challenged for unusual activity. One question; the
   answer covers this run only.
3. **Scan.** Open the subject's pages listed in `references/platforms.md`,
   one phrasing after another, scrolling a few screens each, until the
   scanned count is reached. Record every card in
   `.claude/video/research/<subject>/sample.json` (format in the header of
   `video-trends.py`): link, platform, account, the card's text and count.
   Mark `on_subject` false for a card about something else; do not delete it.
4. **Measure.** Let the script say which videos to open: the on-subject
   cards with the highest counts, a few per account at most.

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-trends.py" candidates <research>/sample.json --count 30 --per-account 3
   ```

   Open each one until the measured count is reached and record what the
   page shows: date posted, length, plays, likes, comments, saves, shares,
   and the account's followers. A count the page hides is `null`, never a
   guess. Read the date from the page's text; a `<time>` element may carry
   the time of an edit.
5. **Rank.**

   ```text
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-trends.py" rank <research>/sample.json --out <research>/ranked.json
   ```

   It prints the size of the sample and the shortlist with the reason for
   each. Exit code 1 means the sample is thin (law 2): scan more, or go on
   and say so. When any video was opened, only the opened ones are ranked
   (`ranked_on: pages`): a card's count and an opened page's numbers are not
   the same measure, and a subject page mixes this month's videos with ones
   that have collected plays for years, which only the posted date corrects.
   With no opened page it ranks the cards (`ranked_on: cards`), and the
   report says the choice rests on card counts alone.
6. **Show the shortlist** before reading further: a table with the link, the
   account, the counts, the reason, and one line on what the video is. The
   user may drop or add videos here.
7. **Read the chosen videos.** Ask how, as one question, recommending the
   first way that is available:

   | Way | What it reads | Needs |
   | --- | --- | --- |
   | **From the file** | everything: speech, cuts, animation points, pacing | The video saved in `<research>/videos/`. Either the user saves it (the platform's own download where the creator left it on, or a screen recording), or, when a downloader such as `yt-dlp` is already on the machine, you run it on the approved list. State the files, their source and their rough size before any download, and never install a downloader unasked. |
   | **In the browser** | frames only: the hook on screen, layout, captions, effects | A reader that takes screenshots (a session browser tool). Play the video and capture the first three seconds densely, then a frame every second or two. Speech is known only where the video shows it as text. |

   A file is broken down by `/bymax-video:reference`, one breakdown each.
8. **Extract.** Across the videos read: the kinds of hook and how many use
   each, typical length, the order of beats, how soon the first change
   comes, cuts per minute, formats, effects by catalogue name, caption
   style, calls to action. A pattern seen once is an example.
   Separate the visual device from the spoken promise. Mark the first useful
   result, any bridge, resolution and optional replay join. Public views
   cannot identify an exit point or prove which choice earned attention.
   For owner analytics use `/bymax-video:script`, `references/retention.md`.
9. **Report** to `<research>/report.md` and in the reply, in the user's
   language:
   - the first line: scanned, on subject, measured, read in depth, accounts,
     the date, and `thin` when it is;
   - the shortlist table of step 6;
   - the patterns, each with its count out of the videos read;
   - what does not transfer (a creator's fame, a fading trend, a format the
     user's material cannot support);
   - **three concepts for the user's own product**: a hook written fresh,
     the beats, the effects with what each needs, the material it would take.
     Each concept names the kind of hook and the kind of call to action it
     keeps from the chosen videos, with the count and the measure that back
     keeping them ("a save call: 7 of the 20 chosen, saved by 32% to 82% of
     those who liked"), and writes that hook and that call for the product;
   - the calls to action seen, each with its count, and where in the video
     it falls;
   - the limits: which pages were read and how they were ranked, what was
     signed in, which counts were hidden, and that audio was not heard
     except through the speech model.
10. **Hand over.** Offer to start `/bymax-video:video` on the concept the
    user picks, and to delete the downloaded videos. Nothing is produced
    from this skill.

## Running it again on a schedule

A subject can be read again every week to see what changed. The user sets
that up with the scheduler they use (this skill does not schedule itself),
and an unattended run has nobody to ask, so it is narrower than a run in
conversation:

- The scope is decided once, in conversation, and written to
  `<research>/scope.md`: the phrasings, the platforms, the sizes, and the
  user's answer to step 2. A scheduled run reads that file and nothing
  wider. No scope file, no run.
- It reads only what needs no sign-in and no browser of the user's. It
  downloads nothing and opens no video file.
- It writes `<research>/report-<date>.md` and, against the report before
  it, what is new in the shortlist and what fell out.
- It starts no film, saves no pattern and spends nothing. Those wait for
  the user.

The platforms' terms restrict automated reading, and a run every night
multiplies it: once a week is the recommended pace, and the report says how
often the subject has been read.

## Without any browser

The user saves or screen-records the videos they consider strong and passes
the files to `/bymax-video:reference`, which compares them. That reads each
video whole, but the sample is the user's choice, not a measured one: say so.
