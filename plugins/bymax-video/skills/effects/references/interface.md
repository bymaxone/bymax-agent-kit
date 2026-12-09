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

### cta-button

- **Shows:** a button with the call to action, pressed by a tap.
- **Build:** a pill in the accent colour that scales in, breathes once,
  then dips under a `tap-marker`.
- **Needs:** local.
- **Watch:** the words are the brief's call to action, and the film ends on
  the end card, not on the button.
