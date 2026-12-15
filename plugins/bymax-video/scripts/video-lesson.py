#!/usr/bin/env python3
"""Edit a screen-recorded lesson: dead air, zooms on what is shown, chapters and subtitles.

Layer: plugin helper script of /bymax-video:lesson.
A lesson recorded from a screen differs from a person talking to camera in one way
that changes the edit: while the voice stops, the screen often still works (a build
runs, a page loads, an agent types). Cutting that stretch hides what happened;
keeping it bores. `gaps` finds every stretch without speech and measures how much of
it the picture is frozen, then proposes a cut for a frozen stretch and a speed-up for
a moving one. `cut` joins the approved kept segments, each at its own speed, the
sound of a sped-up segment muted. `zoom` eases into a region of the screen and back
out, for the moments the approved zoom list names. `chapters` writes the chapter list
a video page reads and the metadata a file carries, and refuses a list the platform
would ignore. `srt-check` reads a subtitle file and refuses cues too long to read.
None of these modes judges what a lesson should keep: the plan is shown to the user
before anything is cut, and the source is never modified.

Usage: video-lesson.py gaps <words.json> --duration S [--video <file>] [--min 3.0]
                       --out <gaps.json>
       video-lesson.py cut <video> <plan.json> --out <file> [--fps 30] [--dry-run]
       video-lesson.py zoom <video> <zooms.json> --out <file> [--ramp 0.4] [--dry-run]
       video-lesson.py chapters <chapters.json> --duration S --text <out.txt>
                       --meta <out.ffmeta>
       video-lesson.py srt-check <file.srt> [--fix <out.srt>] [--chars 42]
`plan.json` is `{"keep": [{"start", "end", "speed"}]}`, speed 1 when absent.
`zooms.json` is `[{"start", "end", "x", "y", "scale"}]`, x and y the centre of the
region as fractions of the frame, times on the file being zoomed.
`chapters.json` is `[{"start", "title"}]`, times on the finished file.
Exit status: 0 on success, 1 when a plan, a list or a subtitle file is refused, 2 when
a file cannot be read or ffmpeg fails.
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

FADE = 0.03
FROZEN_SHARE = 0.8
TARGET_SPED = 2.0
SPEED_RANGE = (2, 8)
KEEP_OF_FROZEN = 0.3
MAX_SPEED = 16
SCALE_RANGE = (1.05, 3.0)
SUPERSAMPLE = 2
CHAPTER_MIN = 10.0
CHAPTER_COUNT = 3
CUE_LINES = 2
CUE_SECONDS = (0.8, 7.0)
FREEZE = re.compile(r'freeze_(start|end): ([\d.]+)')
TIME = re.compile(r'(\d+):(\d{2}):(\d{2})[,.](\d{3})')


# --- gaps -----------------------------------------------------------------------------

def silences(words, duration, shortest):
    """Stretches with no word spoken that last at least `shortest` seconds."""
    marks = [(0.0, 0.0)] + [(w['start'], w['end']) for w in words] + [(duration, duration)]
    found = []
    for (_, previous_end), (next_start, _) in zip(marks, marks[1:]):
        if next_start - previous_end >= shortest:
            found.append((round(previous_end, 3), round(next_start, 3)))
    return found


def frozen_spans(log):
    """Frozen stretches from freezedetect's log; an open freeze runs to the end (None)."""
    spans, start = [], None
    for kind, value in FREEZE.findall(log):
        if kind == 'start':
            start = float(value)
        elif start is not None:
            spans.append((start, float(value)))
            start = None
    if start is not None:
        spans.append((start, None))
    return spans


def overlap(a, b, spans, duration):
    """Seconds of [a, b] covered by the frozen spans."""
    total = 0.0
    for start, end in spans:
        end = duration if end is None else end
        total += max(0.0, min(b, end) - max(a, start))
    return total


def propose(gaps, spans, duration):
    """A cut for a stretch whose picture stays still, a speed-up for one whose picture moves."""
    proposals = []
    for start, end in gaps:
        length = end - start
        share = overlap(start, end, spans, duration) / length if spans is not None else None
        row = {'start': start, 'end': end, 'duration': round(length, 2),
               'frozen_share': None if share is None else round(share, 2)}
        if share is None:
            row['action'] = 'look'
            row['why'] = 'no picture was measured: read the frame sheet over this stretch'
        elif share >= FROZEN_SHARE:
            row['action'] = 'cut'
            row['keep'] = KEEP_OF_FROZEN
            row['why'] = f'the screen is still for {share:.0%} of it'
        else:
            low, high = SPEED_RANGE
            row['action'] = 'speed'
            row['speed'] = int(min(high, max(low, round(length / TARGET_SPED))))
            row['why'] = f'the screen changes during it (still for {share:.0%})'
        proposals.append(row)
    return proposals


def freeze_log(video, shortest, runner=subprocess.run):
    """Run freezedetect over the picture and return its log."""
    done = runner(['ffmpeg', '-hide_banner', '-v', 'info', '-i', str(video), '-map', '0:v:0',
                   '-vf', f'freezedetect=n=-60dB:d={shortest}', '-f', 'null', '-'],
                  capture_output=True, text=True, check=True)
    return done.stderr


# --- cut ------------------------------------------------------------------------------

def is_number(value):
    """Whether a value is a number; a boolean is not, though Python counts it as an int."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def plan_problems(keep):
    """Reasons to refuse a plan: empty, unordered, overlapping, or a speed out of range."""
    problems = []
    if not keep:
        return ['the plan keeps nothing']
    previous_end = 0.0
    for index, segment in enumerate(keep, 1):
        if not isinstance(segment, dict):
            problems.append(f'segment {index} is not an object')
            continue
        start, end = segment.get('start'), segment.get('end')
        speed = segment.get('speed', 1)
        if not (is_number(start) and is_number(end) and 0 <= start < end):
            problems.append(f'segment {index} needs 0 <= start < end')
            continue
        if start < previous_end:
            problems.append(f'segment {index} starts before the previous one ends')
        if not (is_number(speed) and 1 <= speed <= MAX_SPEED):
            problems.append(f'segment {index} speed {speed} is outside 1-{MAX_SPEED}')
        previous_end = end
    return problems


def tempo_chain(speed):
    """atempo filters whose product is the speed, each inside the range every ffmpeg accepts."""
    steps, left = [], float(speed)
    while left > 2.0:
        steps.append('atempo=2.0')
        left /= 2.0
    if left != 1.0:
        steps.append(f'atempo={left:.6g}')
    return steps


def cut_graph(keep):
    """One filter graph: each kept segment trimmed, retimed by its speed, then concatenated."""
    parts, labels = [], []
    for index, segment in enumerate(keep):
        start, end = segment['start'], segment['end']
        speed = segment.get('speed', 1)
        retime = 'setpts=PTS-STARTPTS' if speed == 1 else f'setpts=(PTS-STARTPTS)/{speed}'
        parts.append(f'[0:v]trim=start={start}:end={end},{retime}[v{index}]')
        audio = [f'atrim=start={start}:end={end}', 'asetpts=PTS-STARTPTS']
        if speed == 1:
            length = end - start
            audio += [f'afade=t=in:d={FADE}', f'afade=t=out:st={max(0.0, length - FADE):.3f}:d={FADE}']
        else:
            audio += tempo_chain(speed) + ['volume=0']
        parts.append(f'[0:a]{",".join(audio)}[a{index}]')
        labels.append(f'[v{index}][a{index}]')
    parts.append(f'{"".join(labels)}concat=n={len(keep)}:v=1:a=1[v][a]')
    return ';'.join(parts)


def cut_command(video, keep, out, fps=30):
    """The ffmpeg command that renders the kept segments as one file."""
    return ['ffmpeg', '-y', '-v', 'error', '-i', str(video), '-filter_complex', cut_graph(keep),
            '-map', '[v]', '-map', '[a]', '-fps_mode', 'cfr', '-r', str(fps),
            '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(out)]


# --- zoom -----------------------------------------------------------------------------

def zoom_problems(zooms, ramp):
    """Reasons to refuse a zoom list: overlap, a region outside the frame, a scale or length out of range."""
    problems = []
    low, high = SCALE_RANGE
    previous_end = 0.0
    for index, zoom in enumerate(zooms, 1):
        if not isinstance(zoom, dict):
            problems.append(f'zoom {index} is not an object')
            continue
        start, end = zoom.get('start'), zoom.get('end')
        if not (is_number(start) and is_number(end) and 0 <= start < end):
            problems.append(f'zoom {index} needs 0 <= start < end')
            continue
        if not all(is_number(zoom.get(key)) for key in ('scale', 'x', 'y')):
            problems.append(f'zoom {index} needs a number for scale, x and y')
            continue
        if end - start < 2 * ramp + 0.2:
            problems.append(f'zoom {index} is shorter than its way in and out ({2 * ramp + 0.2:.1f} s)')
        if start < previous_end:
            problems.append(f'zoom {index} starts before the previous one ends')
        if not low <= zoom.get('scale', 0) <= high:
            problems.append(f'zoom {index} scale must be between {low} and {high}')
        if not (0 <= zoom.get('x', -1) <= 1 and 0 <= zoom.get('y', -1) <= 1):
            problems.append(f'zoom {index} centre must be inside the frame (0-1)')
        previous_end = end
    return problems


def eased(start, end, ramp):
    """0 outside the zoom, 1 inside it, smoothstep on the way in and out, on the input time."""
    linear = f'if(between(it,{start},{end}),min(min((it-{start})/{ramp},({end}-it)/{ramp}),1),0)'
    return f'(({linear})*({linear})*(3-2*({linear})))'


def zoom_filter(zooms, width, height, fps, ramp=0.4):
    """A zoompan filter that eases into each region and back out, one output frame per input frame."""
    zoom_terms = ''.join(f'+{z["scale"] - 1:g}*{eased(z["start"], z["end"], ramp)}' for z in zooms)
    x_terms = ''.join(f'+({z["x"]:g}-0.5)*iw*{eased(z["start"], z["end"], ramp)}' for z in zooms)
    y_terms = ''.join(f'+({z["y"]:g}-0.5)*ih*{eased(z["start"], z["end"], ramp)}' for z in zooms)
    x = f"max(0,min(iw-iw/zoom,(iw/2{x_terms})-iw/zoom/2))"
    y = f"max(0,min(ih-ih/zoom,(ih/2{y_terms})-ih/zoom/2))"
    return (f"scale=iw*{SUPERSAMPLE}:ih*{SUPERSAMPLE},"
            f"zoompan=z='1{zoom_terms}':x='{x}':y='{y}':d=1:s={width}x{height}:fps={fps}")


def probe(video, runner=subprocess.run):
    """Width, height and frame rate of the first video stream."""
    done = runner(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                   'stream=width,height,r_frame_rate', '-of', 'json', str(video)],
                  capture_output=True, text=True, check=True)
    stream = json.loads(done.stdout)['streams'][0]
    top, bottom = stream['r_frame_rate'].split('/')
    return stream['width'], stream['height'], round(int(top) / int(bottom), 3)


def zoom_command(video, zooms, out, width, height, fps, ramp=0.4):
    """The ffmpeg command that applies the zooms; the sound is copied untouched."""
    return ['ffmpeg', '-y', '-v', 'error', '-i', str(video),
            '-vf', zoom_filter(zooms, width, height, f'{fps:g}', ramp),
            '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
            '-c:a', 'copy', '-movflags', '+faststart', str(out)]


# --- chapters -------------------------------------------------------------------------

def stamp(seconds):
    """mm:ss below an hour, h:mm:ss from an hour, the way a video page reads a chapter."""
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    return f'{hours}:{minutes:02d}:{secs:02d}' if hours else f'{minutes:02d}:{secs:02d}'


def chapter_problems(chapters, duration):
    """Reasons a video page would ignore the list: it must open at 0, hold 3 or more, each 10 s or longer."""
    if not isinstance(chapters, list) or not all(isinstance(c, dict) and is_number(c.get('start'))
                                                 for c in chapters):
        return ['every chapter needs a start in seconds']
    problems = []
    if len(chapters) < CHAPTER_COUNT:
        problems.append(f'a chapter list needs at least {CHAPTER_COUNT} chapters')
    if chapters and chapters[0].get('start') != 0:
        problems.append('the first chapter must start at 0')
    ends = [c.get('start', 0) for c in chapters[1:]] + [duration]
    for chapter, end in zip(chapters, ends):
        title = str(chapter.get('title', '')).strip()
        if not title:
            problems.append(f'the chapter at {stamp(chapter.get("start", 0))} has no title')
        if end - chapter.get('start', 0) < CHAPTER_MIN:
            problems.append(f'"{title}" lasts less than {CHAPTER_MIN:g} s')
    return problems


def chapter_text(chapters):
    """The lines pasted into a video's description."""
    return '\n'.join(f'{stamp(c["start"])} {c["title"].strip()}' for c in chapters) + '\n'


def escape_meta(text):
    """FFmetadata needs = ; # \\ and line breaks escaped with a backslash."""
    return re.sub(r'([=;#\\\n])', r'\\\1', text)


def chapter_meta(chapters, duration):
    """An FFMETADATA1 file whose chapters ffmpeg writes into the container."""
    ends = [c['start'] for c in chapters[1:]] + [duration]
    lines = [';FFMETADATA1']
    for chapter, end in zip(chapters, ends):
        lines += ['[CHAPTER]', 'TIMEBASE=1/1000', f'START={round(chapter["start"] * 1000)}',
                  f'END={round(end * 1000)}', f'title={escape_meta(chapter["title"].strip())}']
    return '\n'.join(lines) + '\n'


# --- subtitles ------------------------------------------------------------------------

def seconds(text):
    """An SRT time as seconds."""
    hours, minutes, secs, millis = (int(p) for p in TIME.fullmatch(text.strip()).groups())
    return hours * 3600 + minutes * 60 + secs + millis / 1000


def srt_time(value):
    """Seconds as an SRT time."""
    millis = round(value * 1000)
    hours, rest = divmod(millis, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f'{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}'


def parse_srt(text):
    """Cues as dicts with start, end and lines; a block that is not a cue raises ValueError."""
    cues = []
    for block in re.split(r'\n\s*\n', text.replace('\r\n', '\n').strip()):
        rows = block.split('\n')
        if len(rows) < 3 or '-->' not in rows[1]:
            raise ValueError(f'not a subtitle cue: {rows[0][:40]!r}')
        begin, finish = rows[1].split('-->')
        cues.append({'start': seconds(begin), 'end': seconds(finish), 'lines': rows[2:]})
    return cues


def wrap(words, width, lines):
    """Words wrapped into at most `lines` lines of `width` characters, or None when they do not fit."""
    rows, current = [], ''
    for word in words:
        candidate = f'{current} {word}'.strip()
        if len(candidate) <= width:
            current = candidate
            continue
        if current:
            rows.append(current)
        current = word
    if current:
        rows.append(current)
    if len(rows) > lines or any(len(row) > width for row in rows):
        return None
    return rows


def srt_problems(cues, width):
    """What makes a cue hard to read: too many or too long lines, too short or long on screen, overlap."""
    problems = []
    low, high = CUE_SECONDS
    for index, cue in enumerate(cues, 1):
        length = cue['end'] - cue['start']
        if len(cue['lines']) > CUE_LINES:
            problems.append(f'cue {index} has {len(cue["lines"])} lines')
        for line in cue['lines']:
            if len(line) > width:
                problems.append(f'cue {index} has a line of {len(line)} characters')
        if not low <= length <= high:
            problems.append(f'cue {index} stays {length:.2f} s, outside {low}-{high}')
        if index > 1 and cue['start'] < cues[index - 2]['end']:
            problems.append(f'cue {index} starts before cue {index - 1} ends')
    return problems


def rewrapped(cues, width):
    """Each cue's text wrapped again into lines that fit; a cue that cannot fit is left as it was."""
    fixed = []
    for cue in cues:
        rows = wrap(' '.join(cue['lines']).split(), width, CUE_LINES)
        fixed.append({**cue, 'lines': rows or cue['lines']})
    return fixed


def write_srt(cues):
    """Cues as SRT text, numbered from 1."""
    blocks = [f'{i}\n{srt_time(c["start"])} --> {srt_time(c["end"])}\n' + '\n'.join(c['lines'])
              for i, c in enumerate(cues, 1)]
    return '\n\n'.join(blocks) + '\n'


# --- entry ----------------------------------------------------------------------------

def read_json(path):
    """A JSON file, or None with the reason printed."""
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError) as error:
        print(f'cannot read {path}: {error}', file=sys.stderr)
        return None


def refuse(problems):
    """Print the reasons a list was refused and return the refusal status."""
    print('refused: ' + '; '.join(problems), file=sys.stderr)
    return 1


def main(argv=None, runner=subprocess.run):
    """Dispatch the five modes."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest='mode', required=True)
    gaps = modes.add_parser('gaps')
    gaps.add_argument('words')
    gaps.add_argument('--duration', type=float, required=True)
    gaps.add_argument('--video')
    gaps.add_argument('--min', type=float, default=3.0)
    gaps.add_argument('--out', required=True)
    cut = modes.add_parser('cut')
    cut.add_argument('video')
    cut.add_argument('plan')
    cut.add_argument('--out', required=True)
    cut.add_argument('--fps', type=int, default=30)
    cut.add_argument('--dry-run', action='store_true')
    zoom = modes.add_parser('zoom')
    zoom.add_argument('video')
    zoom.add_argument('zooms')
    zoom.add_argument('--out', required=True)
    zoom.add_argument('--ramp', type=float, default=0.4)
    zoom.add_argument('--dry-run', action='store_true')
    chapters = modes.add_parser('chapters')
    chapters.add_argument('chapters')
    chapters.add_argument('--duration', type=float, required=True)
    chapters.add_argument('--text', required=True)
    chapters.add_argument('--meta', required=True)
    subtitles = modes.add_parser('srt-check')
    subtitles.add_argument('srt')
    subtitles.add_argument('--fix')
    subtitles.add_argument('--chars', type=int, default=42)
    args = parser.parse_args(argv)

    if args.mode == 'gaps':
        words = read_json(args.words)
        if words is None:
            return 2
        if not isinstance(words, list) or args.duration <= 0:
            return refuse(['the word timings must be a list and the duration above 0'])
        found = silences(words, args.duration, args.min)
        try:
            spans = frozen_spans(freeze_log(args.video, 1.0, runner)) if args.video else None
        except (OSError, subprocess.CalledProcessError):
            print(f'cannot read the picture of {args.video}', file=sys.stderr)
            return 2
        proposals = propose(found, spans, args.duration)
        pathlib.Path(args.out).write_text(json.dumps(proposals, indent=1) + '\n')
        for row in proposals:
            extra = f" x{row['speed']}" if row['action'] == 'speed' else ''
            print(f"{row['start']:.2f}-{row['end']:.2f} ({row['duration']} s): {row['action']}{extra}, {row['why']}")
        return 0

    if args.mode == 'cut':
        plan = read_json(args.plan)
        if plan is None:
            return 2
        keep = plan.get('keep', []) if isinstance(plan, dict) else []
        problems = plan_problems(keep)
        if problems:
            return refuse(problems)
        command = cut_command(args.video, keep, args.out, args.fps)
        if args.dry_run:
            print(' '.join(command))
            return 0
        try:
            runner(command, check=True)
        except (OSError, subprocess.CalledProcessError):
            print(f'ffmpeg could not render {args.out}', file=sys.stderr)
            return 2
        print(args.out)
        return 0

    if args.mode == 'zoom':
        zooms = read_json(args.zooms)
        if zooms is None:
            return 2
        if not isinstance(zooms, list):
            return refuse(['the zoom list must be a list'])
        problems = zoom_problems(zooms, args.ramp) if zooms else ['the zoom list is empty']
        if problems:
            return refuse(problems)
        try:
            width, height, fps = probe(args.video, runner)
        except (OSError, subprocess.CalledProcessError, ValueError, KeyError, IndexError):
            print(f'cannot read the picture of {args.video}', file=sys.stderr)
            return 2
        command = zoom_command(args.video, zooms, args.out, width, height, fps, args.ramp)
        if args.dry_run:
            print(' '.join(command))
            return 0
        try:
            runner(command, check=True)
        except (OSError, subprocess.CalledProcessError):
            print(f'ffmpeg could not render {args.out}', file=sys.stderr)
            return 2
        print(args.out)
        return 0

    if args.mode == 'chapters':
        listed = read_json(args.chapters)
        if listed is None:
            return 2
        problems = chapter_problems(listed, args.duration)
        if problems:
            return refuse(problems)
        pathlib.Path(args.text).write_text(chapter_text(listed))
        pathlib.Path(args.meta).write_text(chapter_meta(listed, args.duration))
        print(chapter_text(listed), end='')
        return 0

    try:
        cues = parse_srt(pathlib.Path(args.srt).read_text())
    except (OSError, ValueError, AttributeError) as error:
        print(f'cannot read {args.srt}: {error}', file=sys.stderr)
        return 2
    if args.fix:
        cues = rewrapped(cues, args.chars)
        pathlib.Path(args.fix).write_text(write_srt(cues))
    problems = srt_problems(cues, args.chars)
    if problems:
        return refuse(problems)
    print(f'{len(cues)} cues, every one readable')
    return 0


if __name__ == '__main__':
    sys.exit(main())
