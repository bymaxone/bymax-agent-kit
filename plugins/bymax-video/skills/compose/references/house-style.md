# The house style

The default film when the brief names no other look: a vertical reel where
the person and the product are on screen together, and every claim the voice
makes appears as something to look at.

## Format

| | |
| --- | --- |
| Frame | 1080×1920, 30 fps, H.264 `yuv420p`, AAC 48 kHz |
| Length | set in the interview; 30 to 45 s when the film shows an app in use, the end card included |
| Loudness | −14 LUFS integrated, true peak at or under −1 dBTP |
| Language | the brand kit's; captions in capitals |

## The clear band

A platform draws its own interface over the frame: the status area above,
the handle, the caption and the buttons below and at the right. On 1080×1920
everything a viewer must read, and the product, stays inside:

| Platform | Down | Across |
| --- | --- | --- |
| Instagram Reels | 269 to 1248 px | 65 to 1015 px |
| YouTube Shorts | 288 to 1248 px | 48 to 888 px |
| TikTok | 240 to 1260 px | 120 to 960 px, narrowing to 120 to 780 px below 840 px |
| all three | 288 to 1248 px | 120 to 888 px, 120 to 780 px below 840 px |

The band limits what is read once: a title, a card, a label, the part of the
app a beat is about. It does not limit the picture. The backdrop is footage
or artwork from edge to edge, and the subject may run past the band: the
phone frame, a mascot, a face. A film whose lower third is a plain colour
reads as unfinished in a file player and in the feed, whatever the platform
later draws over it: `video-check.py` fails it (`frame use`).

Captions repeat the voice, so they may sit below the band to leave it to the
subject: centred near y 1400 on Reels and TikTok, which keeps the last
470 px clear. Guides read in December 2026 put the strip those two apps
cover at the bottom between 250 and 320 px, and they disagree; the 1248 px
line is the 35% Meta asks of Reels ads. The engine's check reports captions
placed there as `outside_safe_zone`: accept it in the report with this
reason, and keep the captions inside the band when the film runs as an ad or
on Shorts.

## Sizes

What the film is about is large enough to read on a phone at arm's length:

| Subject | Smallest |
| --- | --- |
| phone frame beside a face tile | 374 px wide |
| phone frame without a face | 470 × 1020 px at (84, 290), or 461 × 1000 px at (84, 412) under the standing marks; cards in a column from 584 to 960 px |
| mascot sharing a scene | 420 px tall |
| mascot as the subject (a hook, the end card) | 540 px tall |
| a hook's headline | 300 px for a number, 130 px for words |

A scene that keeps the subject small so that everything fits inside the band
made the wrong trade: enlarge the subject and move the captions down.

## Standing marks

What stays on screen through the film, the end card excepted: the brand mark
and, when the film has one, the progress bar. The starter holds both
(`../starter/compositions/marks.html`).

| Mark | Box (left, top, width, height) | Notes |
| --- | --- | --- |
| brand mark | centred, 270, 330 at most, 76 | the kit's `wordmark` (the horizontal logo). Without one: the kit's `logo` at 76 px beside the name in the brand type. Drawn above every scene, and gone when the end card begins, which carries its own logo |
| progress bar | 120, 362, 840, 9 | one segment per beat, each filling while its beat plays |
| first row of every scene | from 412 | 40 px under the bar |

The brand kit decides (`top_mark` in `brand.json`): the mark is on when
`top_mark.show` is true. A
film never drops a mark the brand's other films have, and never adds one
the kit turned off, without the user saying so.

Both marks sit inside the clear band of Reels. Measured: a progress bar drawn at
222 px on a Reels film was above the band and nothing reported it, because
it carried `data-layout-ignore`. That attribute is for the backdrop and for
decoration that carries no information (a glow, a shadow, the island of the
phone frame). A mark, a card, a title, a subject and a caption never carry
it.

With the marks on, every layout below starts lower:

| Layout | Boxes with the marks on |
| --- | --- |
| Face beside the app | phone frame 110, 412, 374, 812; face tile 560, 412, 450, 480; cards from 922 down to 1180 at most; captions centred on y 1300, for Reels alone |
| Face full screen | cards from 412 |
| App alone | phone frame 84, 412, 461, 1000; cards in the column at its right from 420; the mascot in its own lane under the cards; captions centred on y 1490 |

For Shorts, or for all three platforms, the clear band starts at 288 px:
the brand mark starts there, and the bar and every box follow 18 px lower.
`video-layout.py check` with that band and the captions' box says
whether anything now overlaps.

## Lanes and room

A scene is laid out as lanes from the top down, each element in its own:
the standing marks, the panel (a card, a chart, the phone frame, a title),
the subject (a mascot, a person cut out), the captions. The lanes are
decided before a scene is written and kept in `<film>/material/layout.json`,
one entry per scene (`../SKILL.md`, "Build").

| Rule | Measure |
| --- | --- |
| A subject is never under a panel, a card, a title or a caption | no overlap, in any frame: while something enters, tilts or leaves too |
| A subject is placed by what it shows, not by its file | a cut-out's file is larger than the subject in it; `video-layout.py box` measures the visible part over every frame and `video-layout.py fit` turns it into the element's box |
| Room around a standing mark | 40 px to anything that is not a mark, measured at the widest tilt the element reaches |
| Room around a subject | 12 px to a panel or to the captions |

Measured: a mascot clip of 720 × 1280 px held a mascot of 535 × 616 px.
Placed by the clip's box, the panel above covered its ears and the captions
its shoes, and the engine's check reported neither.

When the lanes do not fit, in this order: make the panel shorter (a chart
of 300 px reads as well as one of 400), move the captions down on a film
for Reels or TikTok alone, cut a line from the panel. The subject does not
go under the house sizes to make room, and nothing is solved by letting two
things overlap.

## Layouts

All three share the backdrop, the captions and the end card. Coordinates are
the starter's (`../starter/compositions/scene.html`), for Reels.

**Face beside the app** (the default when there is footage of a face and a
recording of the app).

| Element | Box (left, top, width, height) | Notes |
| --- | --- | --- |
| backdrop | full frame | the footage or artwork the interview settled, softened and darkened ("Backdrop") |
| phone frame | 110, 280, 374, 812 | an iPhone frame: 12 px bezel, 58 px corner radius, the island as a pill; the recording inside keeps its own proportions |
| face tile | 560, 280, 450, 480 | 56 px corner radius, a light 5 px border; crop so the eyes sit in the upper third |
| cards | 560, 790, 450 wide | glass cards stack downward from here, one idea each, to 1050 at most |
| captions | centred on y 1150, 108 px | under the phone and the cards, inside the band |

For TikTok or all three platforms the right column ends at 888 px: narrow the
tile and the cards to 328 px or stack the tile above the phone.

**Face full screen** (a hook, a reaction, a line said to camera). The
footage fills the frame, cropped to 9:16 on the face. Cards sit in the band
beside or under the face, never on it. Captions as above.

**App alone** (a narrated walk through a screen). The phone frame at
470 × 1020 px (84, 290) with the cards in the column at its right and a
mascot under them, or centred at that size when there are no cards; captions
centred on y 1400. The backdrop is footage or artwork, never the brand
gradient alone. A magnifier or a tap marker shows where to look.

Moving between layouts is one motion: the footage shrinks into its tile
while the phone slides in from the side it will sit on (about 0.45 s, eased),
and the reverse on the way out. Never cut the face away and back without a
reason in the script.

## Elements

**Backdrop.** Footage or artwork that fills the frame and belongs to the
film's subject: the presenter's own footage softened, a clip generated for
this film, or the brand's own illustration. Dimmed, not hidden: a dark wash
of 30% to 60%, darker at the top and the bottom, so white type reads and the
picture still shows. Never a flat colour or a gradient alone: it reads as a
template, and a glass card has nothing to blur. One composition under every
scene, prepared once with ffmpeg at the size it is shown and marked
`data-layout-ignore`.

The backdrop is softened as the interview settled, so it never draws the eye
from what sits over it. The blur is baked into the file with ffmpeg
(`gblur`), never a CSS filter on a full-frame video, which costs render time
on every frame:

| Softness | `gblur` sigma on a 1080 px wide clip | Wash |
| --- | --- | --- |
| soft (the default) | 6 to 10 | 30% to 60% |
| sharp | none | 45% to 60%, the darker end |
| heavy | 18 to 30 | 20% to 40% |

Look at a snapshot before rendering: the scene is still recognised, a glass
card still shows the blur behind it, and the first thing the eye lands on is
the subject, not the footage. A clip enlarged from a smaller file is soft
already; blur it less, and never sharpen it to compensate.

Small ornaments (stars, snow, petals, confetti, sparks) stay off what is read
and off who is looked at. None is drawn inside the box of a title or a caption
or within 40 px of it: at that size a dot between two letters looks like dirt
or an accent. Those that fly around a mascot or a person are drawn behind them,
so none crosses the face. Keep them out by the box, not by eye: they move, and
the frame that was checked is not the one where they cross.

**A new look per film.** Before the brief, read `.claude/video/films.json`:
the films already delivered, each with its wash, its accent and its backdrop.
The new film takes a wash and an accent the last two did not use, from the
brand kit's colours, and backdrop footage of its own: a clip that served
another film is not used again, even when reusing it is free. The brief's
look line says what the last two films used and what this one uses. On
delivery the film is added to that file.

**Phone frame.** The app's screen is always inside it: in every layout, for
a recording and for a still, in the hook and on the end card. A bare screen
floating in the frame, cropped to full bleed or sitting in a plain rounded
box is not this house style. The frame reads as an iPhone: a dark rounded
body with a thin outer ring and a soft shadow, the screen clipped to the
inner corner radius, and the island drawn as a black pill at the top centre
when the recording does not show one (a simulator recording never does). A
brand that ships on Android only may ask for another device; nothing else
changes the rule. The screen is a clipped video. The recording must be clean: no
recording indicator in the status bar, no notification, no personal data. A
recording that shows one is fixed before it is used (re-record, or cover the
clock area with a clean status bar) and the fix is in the brief.

**Glass card.** A translucent panel with a light border, a top sheen and a
blurred backdrop behind it (`.glass` in the starter). Three levels of text at
most: a kicker in small spaced capitals, the point in large type, one short
supporting line. It sits over the footage backdrop: over a flat fill the
blur shows nothing and the card reads as a grey box. A card enters on the word that names it, sliding about
90 px with a slight overshoot, and leaves before the next idea. Accent
borders: the brand's positive colour for "do this", its negative colour for
"not this".

**Tap marker and magnifier.** A ring that expands and fades on the tapped
control, placed from a zero-size anchor so its centre is exact; a magnifier
is a second, enlarged copy of the recording clipped to a circle.

**Captions.** Two words at a time, a long word or a sentence end closing
the group; the spoken word in the brand's accent colour, the rest white; a
dark outline of about 18% of the size, painted behind the fill. Written by
the captions script from the word timings, never by hand.

**Text in a box is centred by layout, never by a guessed offset:** a flex
container, or a line-height equal to the box. A label that drifts off centre
when its text changes is the failure this avoids.

**End card.** The last 3 s at least: the brand's own artwork (an illustration
or a scene from the product) or, without one, the film's backdrop,
the logo, a headline of two or three words, one line saying what to do, and
the link in a pill in the accent colour. The headline and the line stay long
enough to read: about half a second plus a third of a second per word, and
never under 2 s. Captions stop when the end card begins. The mascot on it
is what the kit's `end_card.mascot` says: which pose, and whether it moves.
When the kit says nothing, it is the brand's own artwork of the mascot,
still: an animated mascot on the end card is a choice the user makes, not a
default.

**Cover.** A still of 1080×1920 delivered beside the film, from the source
the brief names: a frame of the film (the hook with its headline, taken
where the motion has settled), a scene composed for it from the brand kit
and rendered as one frame, or an image generated with the approved tool and
finished locally with the brand's type and logo. The headline and the
subject stay inside the middle 1080×1080 so a grid crop keeps them. Read it
at the size of a grid tile before delivering: a headline that cannot be read
at 270 px wide is too small.

**The logo on the cover.** Every cover carries the brand's logo, whatever its
source and whatever `top_mark` says, unless the brief says the cover has
none. It goes where that cover has free, even background, clear of the face,
the mascot and the headline and between y 240 and 1680, the part a 3:4 grid
tile shows; 280 to 350 px wide suits a cover of 1080. Use the version drawn
for that background, light or dark. Look at it at full size: over hair,
foliage or a pattern the name stops reading, and the logo moves.

## Pacing

- Frame 0 is the thumbnail: the face or the headline is already there.
- A new thing to look at every 2 to 4 s; no card stays through two ideas.
- Every motion starts on a word. Times come from the word timings.
- One accent colour per card, one idea per card, no more than two cards on
  screen at once.

## When the brief asks for something else

The house style is the default, not a limit. A different look keeps the
format, the clear band, the captions rule and the end card unless the brief
changes those too, and takes its effects from `/bymax-video:effects`.
