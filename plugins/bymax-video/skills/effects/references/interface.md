# Product and interface

A mocked interface is drawn for the film: generic or the brand's own. It is
never a copy of a real product's screen, and it never shows a real person's
name, handle, number or words they did not write.

### phone-frame

- **Shows:** the app playing inside an iPhone.
- **Build:** the house style's iPhone frame around a screen recording
  (`/bymax-video:compose`, `references/house-style.md`). Every beat that
  shows the app uses it; the app's screen is never on screen without the
  frame.
- **Needs:** local, and a clean recording of the app in use. A still only
  where the beat shows a screen nothing moves on.
- **Start from:** the starter scene. `device-frame-stage` and
  `vfx-iphone-device` are heavier 3D alternatives.
- **Watch:** a recording indicator, a notification or personal data in the
  recording is fixed before it is used.

### tap-marker

- **Shows:** a ring that pulses where the finger taps.
- **Build:** a zero-size anchor on the control's centre, a ring scaled from
  0.4 to 1.5 while it fades, started a few frames before the screen reacts.
- **Needs:** local.
- **Watch:** the position is read from a snapshot of the recording at that
  time, in the phone frame's coordinates. Never estimated.

### magnifier

- **Local scene:** `magnifier` in the compose skill’s `references/motion.md`
  sweeps a glass lens across the points on a still. Use the build below
  for a moving recording.

- **Shows:** a circle that enlarges one part of the app's screen.
- **Build:** a second copy of the recording, same start, scaled 1.8 to 2.2
  and clipped to a circle with a border, positioned so the magnified point
  sits under the circle's centre.
- **Needs:** local.

### agent-cursor

- **Shows:** a pointer with a small name label that moves, clicks and types
  through an interface.
- **Build:** an SVG pointer tweened along a path between targets, a click as
  a quick scale dip with a ring, the label following it.
- **Needs:** local.
- **Start from:** `agent-cursor`, `cursor-annotate`.
- **Watch:** label it with the brand's or a generic name. A real assistant's
  or company's name and logo need the right to use them: ask.

### chat-thread

- **Shows:** a conversation: a question typed, an answer streaming in, or
  message bubbles arriving.
- **Build:** bubbles that pop in on their times, a typing indicator, the
  thread scrolling up as it grows; text revealed as in `typed-text`.
- **Needs:** local.
- **Start from:** `chat-thread`, `message-thread-reveal`, `ai-chat-reveal`.
- **Watch:** an invented exchange is shown as an illustration of the
  product, never as a real customer's message.

### phone-keyboard

- **Shows:** an on-screen keyboard whose keys light as a word is typed above
  it.
- **Build:** a grid of key elements; each letter's key is highlighted for
  about 80 ms on the same times the text field reveals that letter.
- **Needs:** local.

### incoming-call

- **Shows:** a full-screen incoming call with a name, an avatar and accept
  and decline buttons, then one of them is pressed.
- **Build:** a generic call screen as a scene; the buttons pulse, a
  `tap-marker` lands on one.
- **Needs:** local.
- **Watch:** an invented caller and a drawn avatar. Not the layout of a
  specific phone system, and no real contact.

### file-drop

- **Shows:** a file icon dragged by a cursor and dropped onto a target,
  which reacts.
- **Build:** the icon lifts (scale and shadow), follows the cursor's path in
  lockstep, the target highlights on hover and settles on drop.
- **Needs:** local.
- **Start from:** `cursor-drag-drop`.

### comment-card

- **Shows:** a comment bubble over the picture, usually the call to action
  ("comment the word…").
- **Build:** an avatar, a name, the text typed in, a likes row.
- **Needs:** local.
- **Start from:** `yt-comment-card`.
- **Watch:** it must read as an invitation from the brand, with the brand's
  own name or avatar. Never styled as a real viewer's comment, and never a
  comment nobody wrote presented as proof.

### post-wall

- **Shows:** a wall of post tiles that scrolls or assembles, to say "many".
- **Build:** a grid of tiles with a staggered entrance computed from each
  tile's index, the whole wall drifting slowly.
- **Needs:** local, and the user's own posts or drawn placeholders.
- **Start from:** `logo-wall` for the grid motion.
- **Watch:** other people's posts or thumbnails are not material.

### app-icons

- **Shows:** a row of app or tool icons that pop in.
- **Build:** rounded tiles entering with a stagger.
- **Needs:** local, and icons the user may use.
- **Watch:** a third party's icon is its trademark. Use it only when the
  user says they may; otherwise draw neutral tiles with a label.

### voice-message

- **Shows:** a voice-message bubble in a chat: a record dot, a waveform
  that fills as it plays, a clock counting up.
- **Build:** a bubble with a row of thin bars. The bars are drawn twice,
  dim and lit; the lit copy sits in a box whose width the timeline tweens,
  so the bars fill from the left. The clock's text is set from the same
  tween. Bar heights come from the real audio when the bubble stands for a
  recording in the film: one peak per bar, read with ffmpeg
  (`-f s16le -ac 1 -ar 16000` piped to a short script, or
  `astats=metadata=1:reset=1` per window). Otherwise a seeded pattern.
- **Needs:** local.
- **Start from:** `waveform`, `chat-thread`.
- **Template:** `starter/effects/chat-voice-checklist.html` of `/bymax-video:compose`.
- **Watch:** a real messaging app's bubble, colours and icons are its
  trade dress: draw a neutral bubble in the brand's colours.

### task-checklist

- **Shows:** an assistant's reply as a list of steps, each with a spinner
  that turns into a tick as the step completes.
- **Build:** rows that enter one by one; each row has a ring that rotates
  for a moment, then is replaced by a tick that scales in with a short
  overshoot. Rows are timed to the words that name them, or evenly when
  nothing is said. Hidden states are set in CSS or by `fromTo`, never by a
  `set` at time 0, which does not show in a paused timeline.
- **Needs:** local.
- **Start from:** `success-check`, `marker-checklist-card`,
  `typing-indicator`.
- **Template:** `starter/effects/chat-voice-checklist.html` of `/bymax-video:compose`.
- **Watch:** every row must stay on screen long enough to be read: about
  half a second plus 0.3 s a word, which the engine's check measures. A
  number in a row (words read, files changed) is a real one or is left out.

### prompt-chip

- **Shows:** a small bar where an instruction types itself, followed by a
  short confirmation line once the film has carried it out.
- **Build:** a pill near the top of the clear band; the text is revealed by
  characters from one tweened counter, as in `typed-text`; the confirmation
  fades in under it, in the brand's "done" colour, after the change it
  names has happened on screen.
- **Needs:** local.
- **Start from:** `typed-prompt`, `streaming-text`.
- **Template:** `starter/effects/background-swap.html` of `/bymax-video:compose`.
- **Watch:** it claims that a sentence caused the change. Use it only when
  that is how the film was made or how the product works.

### image-stack

- **Shows:** a handful of pictures thrown in as a fanned stack.
- **Build:** three to five rounded cards on one spot, each with its own
  rotation and a small offset, entering from one side with a stagger and a
  slight overshoot; the stage has `perspective` and the stack a small
  `rotateY`, so it reads as objects and not as a collage.
- **Needs:** local, and pictures the user owns or a generated set (paid,
  asked first).
- **Start from:** `spring-stack-shuffle`, `multi-device-splay`.
- **Template:** `starter/effects/cards.html` of `/bymax-video:compose`.
- **Watch:** only the top card is seen whole: put the picture that matters
  there.

### video-card

- **Shows:** a tilted card with a thumbnail, a play button and a caption
  line, as a lesson or a linked video.
- **Build:** a rounded card in a stage with `perspective`, tilted a few
  degrees, with a still or a muted `<video>`, a round play button and a
  label strip; it enters with a scale and settles.
- **Needs:** local.
- **Start from:** `tilt-card`.
- **Template:** `starter/effects/cards.html` of `/bymax-video:compose`.
- **Watch:** it promises that the video exists where the call to action
  leads. A platform's own player chrome is not imitated.

### icon-badge

- **Shows:** one glossy icon tile that pops next to the presenter on the
  word it stands for.
- **Build:** a rounded tile with a top-light gradient, a thin bright border
  and a drop shadow, tilted in a stage with `perspective`; it scales in
  with one overshoot on its word and leaves before the next one.
- **Needs:** local, and an icon the user may use.
- **Start from:** `badge-pop`, `spring-pop`.
- **Template:** `starter/effects/cards.html` of `/bymax-video:compose`.
- **Watch:** icons come from a set whose licence allows it (Lucide is ISC;
  Phosphor, Tabler, Heroicons and Iconoir are MIT; Material Symbols is
  Apache-2.0) or are drawn for the film. A company's logo is its
  trademark: `app-icons` holds the rule. One badge at a time; several at
  once is `app-icons` or `icon-ring`.

### selection-box

- **Shows:** a design tool's selection around one element: a thin frame,
  four square handles, a size label, and beside it a small inspector whose
  rows light up one after another.
- **Build:** a bordered box with four handle squares and a label, placed
  on the element it selects and moving with it; the inspector is a glass
  panel whose rows take a highlighted class at set times.
- **Needs:** local.
- **Template:** `starter/effects/object-burst.html` of `/bymax-video:compose`.
- **Watch:** the frame and the panel are generic: never the look or the
  name of a real design product.

### cta-button

- **Shows:** a button with the call to action, pressed by a tap.
- **Build:** a pill in the accent colour that scales in, breathes once,
  then dips under a `tap-marker`.
- **Needs:** local.
- **Watch:** the words are the brief's call to action, and the film ends on
  the end card, not on the button.

### status-card

- **Shows:** a pill card that introduces who or what is acting: a round
  badge with a letter, a name, a line in small capitals, and a chip that
  lights ("live", "done").
- **Build:** a bordered card that pops in; the chip scales in a moment
  later, on the word that names the state.
- **Needs:** local.
- **Template:** `starter/effects/scan.html` of `/bymax-video:compose`.
- **Watch:** the name is the brand's own or a generic role. Never a real
  product's name or mark the user may not use.

### testimonial-card

- **Shows:** what a customer said: who they are first, then their words
  line by line, over a line saying where the words come from.
- **Build:** a card with an initial or the person's own picture, a name
  and one line about them; the quote's lines fade in on their times; a
  small line at the foot names the source.
- **Needs:** local, and a quote a real person gave and allowed
  (`/bymax-video:script`, `references/claims.md`).
- **Template:** `starter/effects/offer.html` of `/bymax-video:compose`.
- **Watch:** never an invented person, an invented quote, or stars nobody
  gave. No quote on file means no card: show the product instead.

### disclosure-tag

- **Shows:** a small plain label that says the film is advertising, or
  that a person in it is generated.
- **Build:** a light pill at the top of the band, on screen before the
  first claim and held to the end of the film.
- **Needs:** local.
- **Template:** `starter/effects/offer.html` of `/bymax-video:compose`.
- **Watch:** the wording is the user's, in plain words for the country
  and the platform (`/bymax-video:script`, `references/claims.md`). It is
  never animated away, shrunk under 28 px or set in a low-contrast colour.

### step-pill

- **Shows:** a small card at the top of the band that stays for the whole
  film and says where the film is: "step 2 of 4", with one segment per
  step filling as its step begins.
- **Build:** one element per label on the same spot, swapped when a step
  begins, and a row of segments each filled by `scaleX` at that time; the
  mark beside the label pulses once on the change.
- **Needs:** local.
- **Template:** `starter/effects/levels.html` of `/bymax-video:compose`.
- **Watch:** the count is the script's own: four steps means four
  segments and four changes. A label stays at least half a second plus a
  third of a second per word before it changes. It replaces
  `progress-bar`, never both.

### search-results

- **Shows:** a question typed into a bar, three dots working, and the
  answers arriving one under the other; a frame then settles on the one
  the film will open.
- **Build:** the question revealed by a stepped `clip-path`, three dots
  that light in turn a fixed number of times, rows that rise in with a
  short stagger, and a border that pops on the chosen row.
- **Needs:** local, and results that exist: a title as it was published,
  who published it and when (`/bymax-video:script`, `references/claims.md`).
- **Template:** `starter/effects/press.html` of `/bymax-video:compose`.
- **Watch:** never an invented headline and never the look of a real
  search product. Five or six words a row, or the row leaves before it is
  read. Three rows; a fourth is not read.

### press-clip

- **Shows:** a clipping of a published piece: who published it across the
  top, the headline, one line of the text and, at the foot, where and when
  it appeared. It lands a little crooked, as paper does.
- **Build:** a light card on the dark film that scales in with a small
  rotation; a `highlighter` crosses the phrase that matters and a `stamp`
  lands on the word that dates it.
- **Needs:** local, and a real piece the user may quote
  (`/bymax-video:script`, `references/claims.md`).
- **Template:** `starter/effects/press.html` of `/bymax-video:compose`.
- **Watch:** the headline is quoted as published and the source line is
  on screen while it is. The publication is named in the film's own type:
  never its logo, its page or a screenshot of its site unless the user has
  the right to show them. A headline nobody published is a fabricated
  record: no clipping, say it in the film's own words instead.

### social-rail

- **Shows:** the buttons a viewer already knows, acted out: a follow
  button pressed and turned to "following", a heart that fills and its
  count going up, a comment and a share button beside them.
- **Build:** the button dips, a second state fades in over the first and
  the label is swapped; the heart scales up and back while its fill and
  stroke change colour; the old count slides out as the new one slides in.
- **Needs:** local.
- **Template:** `starter/effects/grade.html` of `/bymax-video:compose`.
- **Watch:** the buttons are drawn for the film: never a platform's own
  icons, colours or layout. The stored scene places the rail inside the
  Reels band; a film for another platform moves it into that platform's
  (`/bymax-video:compose`, `references/house-style.md`). A count on screen
  is the account's real count or none.

### comment-rain

- **Shows:** Question chips tumble past the lens. The first question settles alone for the answer. Supply real questions cleared for use or label the scene as an illustration. Keep the longest line readable.
- **Needs:** local.
- **Build:** Use `comment-rain` in the local scene compiler (`references/motion.md` of the compose skill).

### cover-carousel

- **Shows:** Eight covers turn on an ellipse with the nearest one enlarged. Use cover stills and repeat them only when repetition is intentional.
- **Needs:** local.
- **Build:** Use `cover-carousel` in the local scene compiler (`references/motion.md` of the compose skill).

### video-tunnel

- **Shows:** Cover frames fly from a vanishing point past the sides of the viewport. The centre holds a product or title image. Supply stills from authorised videos.
- **Needs:** local.
- **Build:** Use `video-tunnel` in the local scene compiler (`references/motion.md` of the compose skill).

### split-three

- **Shows:** Three horizontal windows enter from alternating sides. Put the focal subject in the middle and supporting cover frames in the outer two.
- **Needs:** local.
- **Build:** Use `split-three` in the local scene compiler (`references/motion.md` of the compose skill).

### vertical-carousel

- **Shows:** alternating columns of cover images move up and down behind a central subject.
- **Needs:** choice. A product cut-out is local. An isolated presenter needs a matte.
- **Build:** Use `vertical-carousel` in the compose skill’s `references/motion.md`.
  Supply the covers in `cards`. Use the grid instead when each cover needs to be read.
