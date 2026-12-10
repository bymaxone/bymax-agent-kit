# Render, join, measure, deliver

`H` stands for `HYPERFRAMES_NO_TELEMETRY=1 .claude/video/engine/node_modules/.bin/hyperframes`
(`hyperframes.md`).

## 1. Render the picture

```text
H render <film>/project --output <film>/render.mp4 --quality delivery --fps 30
```

A draft first (`--quality draft`) when the film has not been watched yet. For
one changed scene, render its stretch with `--start` and `--end` to look at
it, then render the whole film for delivery: stretches are not spliced into a
delivered file.

## 2. Join the mix

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-audio.py" mux <film>/render.mp4 <film>/audio/mix.m4a --out .claude/video/<slug>-<format>.mp4
```

Neither stream is re-encoded. The mix must be as long as the picture; the
join stops at the shorter of the two.

## 3. Measure

```text
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/video-check.py" .claude/video/<slug>-<format>.mp4 --sheet <film>/material/final-sheet.jpg --closeups <film>/material/final-closeups --min-duration <seconds> --max-duration <seconds>
```

It exits 0 only when every row passes: frame size, frame rate, codec, an
audio stream, the duration range of the brief, loudness within one unit of
the target, true peak under the ceiling, a first frame that is not black, and
`frame use`: no third of the frame is a flat backdrop in most of the film.
A failed `frame use` is a layout to redo (a larger subject, a backdrop with
picture in it), and `--allow-empty` is passed only when the brief asked for
the empty space.
A failed row is fixed and the film measured again; a film is never delivered
on a failed row, and a row is never loosened to make it pass.

## 4. Look

Read the frame sheet, then every close-up: each is half the frame at full
size beside the same half one frame later, taken every three seconds
(`--closeup-every` for a denser pass over a scene that moves fast). The sheet
is too small to show an outline or a hand, and one frame cannot show a
flicker. The check cannot see any of this:

- around every cut-out subject: haze or a kept shadow at the feet, old
  background between the fingers or inside a bent arm, a fringe along the
  outline, a part cut off, and any of these present in one of the two
  neighbouring frames and absent in the other;
- in generated footage: hands, feet and faces that are wrong or change
  shape, and text the generator invented;
- graphics that follow a body and have drifted off it;
- a caption that sits on the wrong word, or over the app's control;
- text that is off centre in its box, or cut by an edge;
- a card over the face, or anything over a mascot: a panel on its ears, a
  caption on its feet;
- a panel or a tilted box touching the brand mark or the progress bar;
- a recording indicator, a notification or personal data in the recording;
- a frame where the film is waiting for something that never arrives.

A defect goes back to the stage that made it (the cut-out, the generation,
the scene), the film is rendered and measured again, and the close-ups of
that stretch are read again. A film is delivered with a known picture defect
only when the user accepted it by name, and the report says so.

## 5. Hand over

Send the file. The report states, in this order:

1. where the file is and its measured numbers;
2. the engine warnings that remain and why each one was accepted;
3. what was spent, from the ledger;
4. what was **not** verified, always including: "I did not listen to the
   audio. The loudness is measured; how it sounds, the pronunciation of the
   brand name and the fit of the music are yours to confirm by playing it."

Nothing is posted, uploaded or shared by this skill. Publishing the film is
the user's act.
