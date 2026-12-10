#!/usr/bin/env python3
"""Write a HyperFrames captions scene from a word list: one group on screen, the spoken word marked.

Layer: plugin helper script of /bymax-video:compose (captions scene).
Words are grouped by count; a long word or a sentence end closes a group. Each group is one timed clip, so the scene stays editable; the timeline only
pops the group in and recolours its words. Font size is estimated from the
character count because no browser runs here: the layout check of the render
engine is what confirms the fit.

Two styles. `pop` shows the whole group and lights the spoken word. `frame` builds the
group word by word as it is spoken, with a selection frame around the spoken word and the
weight on the words that carry the sentence: a word marked `"strong": true` in the list,
or, when no word carries that key, one of `--strong-length` letters or more.

Usage: video-captions.py <words.json> --out <captions.html> --duration <seconds>
                         --font-file assets/fonts/<file> --font-family <name>
                         [--max-words 2] [--long-word 9] [--size 108] [--centre-y 1150]
                         [--width 1080] [--centre-x 540] [--fit 960] [--active #ffcc70] [--base #ffffff]
                         [--stroke #1b1436] [--em 0.70] [--style pop|frame] [--dim COLOUR]
                         [--strong-length 5]
"""
import argparse
import html
import json
import pathlib
import sys

LEAD = 0.03
EARLIEST = 0.1
HOLD = 0.12
SHORTEST_LAST = 0.3
GAP = 30


def group_words(words, max_words, long_word):
    """Caption groups: up to max_words, closed early by a sentence end or a long word."""
    groups, current = [], []
    for word in words:
        current.append(word)
        if len(current) >= max_words or word.get('sentence_end') or len(word['text']) >= long_word:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return groups


def window(groups, index, duration):
    """When a group shows: from just before its first word to the next group or a short hold."""
    group = groups[index]
    start = max(group[0]['start'] - LEAD, EARLIEST)
    hold = max(group[-1]['end'], group[-1]['start'] + SHORTEST_LAST) + HOLD
    following = groups[index + 1][0]['start'] - LEAD if index + 1 < len(groups) else duration
    return start, max(min(hold, following, duration), start + 0.05)


def fitted_size(group, size, fit, em):
    """The font size at which the group's estimated width stays inside `fit` pixels."""
    letters = sum(len(w['text']) for w in group)
    width = letters * em * size + GAP * len(group)
    return size if width <= fit else int(size * fit / width)


def strong_words(words, length):
    """Which words carry the weight: the ones the list marks, or failing any mark the long ones."""
    if any('strong' in word for word in words):
        return [bool(word.get('strong')) for word in words]
    return [len(word['text'].strip('.,;:!?…"“”()')) >= length for word in words]


def frame_markup(index, group, start, end, size, first_word, strong):
    """One group's clip in the frame style: each word enters when spoken, inside a frame until the next one."""
    spans, calls = [], []
    for offset, word in enumerate(group):
        number = first_word + offset
        kind = 'cw cs' if strong[offset] else 'cw'
        spans.append(f'<span id="cap-w{number}" class="{kind}">{html.escape(word["text"])}'
                     f'<i id="cap-f{number}" class="cf"></i></span>')
        lit = max(word['start'], start)
        calls.append(f'tl.fromTo("#cap-w{number}", {{ opacity: 0, y: 12 }}, {{ opacity: 1, y: 0, duration: 0.12, '
                     f'ease: "power2.out" }}, {lit:.3f});')
        calls.append(f'tl.set("#cap-f{number}", {{ opacity: 1 }}, {lit:.3f});')
        if offset < len(group) - 1:
            calls.append(f'tl.set("#cap-f{number}", {{ opacity: 0 }}, {max(group[offset + 1]["start"], lit + 0.05):.3f});')
    clip = (f'    <div id="cap-g{index}" class="clip cg" data-start="{start:.3f}" '
            f'data-duration="{end - start:.3f}" data-track-index="1">\n'
            f'      <div id="cap-g{index}-in" class="cgi" style="font-size: {size}px">{"".join(spans)}</div>\n'
            f'    </div>')
    return clip, calls


def group_markup(index, group, start, end, size, first_word):
    """One group's clip, and the timeline calls that light each word while it is spoken."""
    spans, calls = [], []
    for offset, word in enumerate(group):
        ident = f'cap-w{first_word + offset}'
        spans.append(f'<span id="{ident}" class="cw">{html.escape(word["text"])}</span>')
        lit = max(word['start'], start)
        calls.append(f'tl.set("#{ident}", {{ color: ACTIVE }}, {lit:.3f});')
        calls.append(f'tl.fromTo("#{ident}", {{ scale: 1.08 }}, {{ scale: 1, duration: 0.16, '
                     f'ease: "power2.out", immediateRender: false }}, {lit:.3f});')
        if offset < len(group) - 1:
            calls.append(f'tl.set("#{ident}", {{ color: BASE }}, {max(word["end"], lit + 0.12):.3f});')
    calls.append(f'tl.fromTo("#cap-g{index}-in", {{ scale: 0.72 }}, {{ scale: 1, duration: 0.13, '
                 f'ease: "back.out(1.7)" }}, {start:.3f});')
    clip = (f'    <div id="cap-g{index}" class="clip cg" data-start="{start:.3f}" '
            f'data-duration="{end - start:.3f}" data-track-index="1">\n'
            f'      <div id="cap-g{index}-in" class="cgi" style="font-size: {size}px">{"".join(spans)}</div>\n'
            f'    </div>')
    return clip, calls


def scene(words, opts):
    """The whole captions scene file as text."""
    groups = group_words(words, opts.max_words, opts.long_word)
    framed = opts.style == 'frame'
    strong = strong_words(words, opts.strong_length)
    clips, calls, first_word = [], [], 0
    for index, group in enumerate(groups):
        start, end = window(groups, index, opts.duration)
        size = fitted_size(group, opts.size, opts.fit, opts.em)
        if framed:
            clip, group_calls = frame_markup(index, group, start, end, size, first_word,
                                             strong[first_word:first_word + len(group)])
        else:
            clip, group_calls = group_markup(index, group, start, end, size, first_word)
        clips.append(clip)
        calls += group_calls
        first_word += len(group)
    box = int(opts.size * 1.67)
    look = FRAME_LOOK.format(dim=opts.dim, base=opts.base, active=opts.active,
                             handle=max(round(opts.size * 0.17), 8), line=max(round(opts.size * 0.045), 2),
                             inset=max(round(opts.size * 0.17), 8) // 2 - 1) if framed else ''
    return TEMPLATE.format(
        look=look, family=opts.font_family, font_file=opts.font_file, top=int(opts.centre_y - box / 2), box=box,
        left=int(opts.centre_x - opts.width / 2),
        width=opts.width, height=opts.height, margin=GAP // 2, base=opts.base, active=opts.active,
        stroke=opts.stroke, stroke_width=round(opts.size * 0.185), clips='\n'.join(clips),
        calls='\n    '.join(calls), duration=f'{opts.duration:.3f}')


TEMPLATE = '''<template>
  <style>
    @font-face {{
      font-family: "{family}";
      font-weight: 800;
      src: url("{font_file}");
    }}
    #root {{
      position: absolute;
      inset: 0;
      font-family: "{family}";
      font-weight: 800;
    }}
    .cg {{
      position: absolute;
      left: {left}px;
      top: {top}px;
      width: {width}px;
      height: {box}px;
      overflow: visible;
      line-height: {box}px;
      text-align: center;
    }}
    .cgi {{
      display: inline-block;
      white-space: nowrap;
    }}
    .cw {{
      display: inline-block;
      margin: 0 {margin}px;
      color: {base};
      -webkit-text-stroke: {stroke_width}px {stroke};
      paint-order: stroke fill;
      text-shadow: 0 8px 18px rgba(0, 0, 0, 0.75);
    }}{look}
  </style>
  <div id="root" data-composition-id="captions" data-width="{width}" data-height="{height}">
{clips}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    const ACTIVE = "{active}", BASE = "{base}";
    {calls}
    tl.set("#root", {{}}, {duration});
    window.__timelines["captions"] = tl;
  </script>
</template>
'''


FRAME_LOOK = '''
    .cw {{
      position: relative;
      color: {dim};
      opacity: 0;
    }}
    .cs {{
      color: {base};
    }}
    .cf {{
      position: absolute;
      inset: -{handle}px -{handle}px;
      opacity: 0;
      background:
        linear-gradient({active}, {active}) left top / {handle}px {handle}px no-repeat,
        linear-gradient({active}, {active}) right top / {handle}px {handle}px no-repeat,
        linear-gradient({active}, {active}) left bottom / {handle}px {handle}px no-repeat,
        linear-gradient({active}, {active}) right bottom / {handle}px {handle}px no-repeat;
    }}
    .cf::before {{
      content: "";
      position: absolute;
      inset: {inset}px;
      border: {line}px solid {active};
    }}'''


MOUNT = ('mount it in index.html above every scene:\n'
         '<div id="captions" class="clip" data-composition-id="captions" '
         'data-composition-src="compositions/{file}" data-track-kind="captions" data-start="0" '
         'data-duration="{duration}" data-track-index="9" data-width="{width}" data-height="{height}"></div>')


def main(argv=None):
    """Write the scene and print the element that mounts it; exit 1 when the word list is empty."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('words')
    parser.add_argument('--out', required=True)
    parser.add_argument('--duration', type=float, required=True)
    parser.add_argument('--font-file', required=True, help='path inside the project, such as assets/fonts/x.ttf')
    parser.add_argument('--font-family', required=True)
    parser.add_argument('--max-words', type=int, default=2)
    parser.add_argument('--long-word', type=int, default=9)
    parser.add_argument('--size', type=int, default=108)
    parser.add_argument('--centre-y', type=int, default=1150)
    parser.add_argument('--width', type=int, default=1080)
    parser.add_argument('--centre-x', type=int, default=540)
    parser.add_argument('--height', type=int, default=1920)
    parser.add_argument('--fit', type=int, default=960)
    parser.add_argument('--active', default='#ffcc70')
    parser.add_argument('--base', default='#ffffff')
    parser.add_argument('--stroke', default='#1b1436')
    parser.add_argument('--em', type=float, default=0.70, help='estimated width of one capital, in em')
    parser.add_argument('--style', choices=('pop', 'frame'), default='pop')
    parser.add_argument('--dim', default='rgba(255, 255, 255, 0.62)', help='frame style: colour of the lighter words')
    parser.add_argument('--strong-length', type=int, default=5,
                        help='frame style: letters from which a word is strong when the list marks none')
    opts = parser.parse_args(argv)
    words = [w for w in json.loads(pathlib.Path(opts.words).read_text()) if w['start'] < opts.duration]
    if not words:
        print('no words fall inside the duration', file=sys.stderr)
        return 1
    pathlib.Path(opts.out).write_text(scene(words, opts))
    print(f'{len(group_words(words, opts.max_words, opts.long_word))} groups, {len(words)} words')
    print(MOUNT.format(file=pathlib.Path(opts.out).name, duration=opts.duration,
                       width=opts.width, height=opts.height))
    return 0


if __name__ == '__main__':
    sys.exit(main())
