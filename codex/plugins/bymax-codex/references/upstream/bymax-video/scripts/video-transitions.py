#!/usr/bin/env python3
"""Join two shots with a transition, cut picture and sound apart, ramp speed, and shake on impact.

Layer: plugin helper script of /bymax-video:transitions.
`join` lays shot B over the end of shot A with one of a fixed set of transitions
(ffmpeg xfade) and crossfades their sound over the same span. Both shots are brought to
the size and rate of A first, so the transition never fails on a mismatch.
`split` makes a J cut or an L cut between two takes of a source: the picture cuts where
the edit says, while the sound of B starts earlier (J, `--shift` below zero) or the sound
of A runs on (L, `--shift` above zero). Each sound keeps its own picture's time, so lips
stay in sync; the handle it needs must exist in the source.
`ramp` speeds up a span of a shot and eases into and out of the new speed in steps, so
the move reads as one gesture and not as a jump; the sped span is silent, for the music
to carry.
`shake` jolts the frame at the start of a shot and lets it settle, for a hit or a drop.
Every value is checked against its bounds before ffmpeg runs. The sources are never
modified.

Usage: video-transitions.py join <a> <b> --kind <kind> --out <file> [--length 0.4]
       video-transitions.py split <source> --a IN OUT --b IN OUT --shift S --out <file>
       video-transitions.py ramp <shot> --span IN OUT --speed 3 --out <file> [--steps 3]
       video-transitions.py shake <shot> --out <file> [--strength 0.03] [--settle 0.6]
Kinds: dissolve, dip, whip, zoom, glitch, slide, wipe, circle, push.
Exit status: 0 on success, 1 when a value is out of bounds, 2 when a file cannot be read
or ffmpeg fails.
"""
import argparse
import json
import subprocess
import sys

KINDS = {
    'dissolve': 'fade',
    'dip': 'fadeblack',
    'whip': 'hblur',
    'zoom': 'zoomin',
    'glitch': 'pixelize',
    'slide': 'slideleft',
    'wipe': 'wipeleft',
    'circle': 'circleopen',
    'push': 'coverleft',
}
LENGTH = (0.1, 2.0)
SPEED = (1.25, 8.0)
STRENGTH = (0.005, 0.08)
SHIFT = (0.04, 1.5)
FADE = 0.02


def probe_command(path):
    """The ffprobe call that reads every stream's kind, the picture's size, rate and length, and the file's length."""
    return ['ffprobe', '-v', 'error', '-show_entries',
            'stream=codec_type,width,height,r_frame_rate,duration:stream_tags=DURATION:format=duration',
            '-of', 'json', str(path)]


def picture_length(stream, found):
    """The picture's length in seconds: its own, else its Matroska tag, else the file's.

    Raises ValueError when none of the three is a positive number.
    """
    try:
        return positive(float(stream['duration']))
    except (KeyError, ValueError):
        pass
    tag = str((stream.get('tags') or {}).get('DURATION', ''))
    hours, _, rest = tag.rpartition(':')
    hours, _, minutes = hours.rpartition(':')
    try:
        return positive(float(hours or 0) * 3600 + float(minutes or 0) * 60 + float(rest))
    except ValueError:
        pass
    return positive(float((found.get('format') or {}).get('duration', 'nan')))


def positive(value):
    """The value, or ValueError when it is not a finite number above zero."""
    if not 0 < value < float('inf'):
        raise ValueError(f'not a length: {value}')
    return value


def parse_probe(text):
    """Duration, width, height, frame rate and whether there is sound, from ffprobe's JSON.

    The duration is the picture's own: the file's length follows its longest stream, and a
    sound that runs past the picture would put a transition after the last frame. Matroska
    and WebM give the picture's length only as a `DURATION` tag (HH:MM:SS.fraction); a
    file with neither falls back to the file's length. Raises ValueError for a file with
    no picture, a frame rate that is not a positive ratio, or no length at all.
    """
    found = json.loads(text)
    streams = found.get('streams') or []
    pictures = [s for s in streams if s.get('codec_type') == 'video']
    if not pictures:
        raise ValueError('no picture stream')
    stream = pictures[0]
    top, _, bottom = str(stream.get('r_frame_rate', '')).partition('/')
    denominator = float(bottom or 1)
    rate = positive(float(top) / denominator if denominator else 0.0)
    return {'duration': picture_length(stream, found), 'width': int(stream['width']),
            'height': int(stream['height']), 'fps': round(rate, 3),
            'audio': any(s.get('codec_type') == 'audio' for s in streams)}


def sound_of(index, info, start, end):
    """The filter chain that yields input `index`'s sound from start to end, or silence of that length.

    Silence stands in for a shot with no sound track, since a composed scene or a cut-out
    has none. A sound shorter than the span is padded and a longer one is cut, so the
    sound always lasts exactly as long as the picture it belongs to.
    """
    length = end - start
    if not info['audio']:
        return f'anullsrc=r=48000:cl=stereo,atrim=0:{length:.4f}'
    return (f'[{index}:a]atrim={start:.4f}:{end:.4f},asetpts=PTS-STARTPTS,'
            f'apad=whole_dur={length:.4f},atrim=0:{length:.4f}')


def bounded(name, value, low, high):
    """The value, or ValueError naming the bound it broke."""
    if not low <= value <= high:
        raise ValueError(f'{name} must be between {low} and {high}, got {value}')
    return value


def join_command(a, b, info_a, info_b, kind, length, out):
    """The ffmpeg call that lays B over the last `length` seconds of A."""
    if kind not in KINDS:
        raise ValueError(f'unknown transition {kind!r}; known: {", ".join(KINDS)}')
    bounded('the transition length', length, *LENGTH)
    if length >= min(info_a['duration'], info_b['duration']):
        raise ValueError('the transition is longer than one of the shots')
    w, h, fps = info_a['width'], info_a['height'], info_a['fps']
    norm = f'scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},format=yuv420p,setsar=1'
    offset = info_a['duration'] - length
    graph = (f'[0:v]{norm}[va];[1:v]{norm}[vb];'
             f'[va][vb]xfade=transition={KINDS[kind]}:duration={length}:offset={offset:.3f}[v];'
             f'{sound_of(0, info_a, 0, info_a["duration"])}[sa];'
             f'{sound_of(1, info_b, 0, info_b["duration"])}[sb];'
             f'[sa][sb]acrossfade=d={length}[a]')
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(a), '-i', str(b), '-filter_complex', graph,
            '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', str(out)]


def split_plan(a, b, shift, duration):
    """The picture and sound spans of a J cut (shift below zero) or an L cut (above zero).

    Raises ValueError when a span is reversed or the handle the shift needs is not in the source.
    """
    (a_in, a_out), (b_in, b_out) = a, b
    if not (0 <= a_in < a_out <= duration and 0 <= b_in < b_out <= duration):
        raise ValueError('each take needs IN before OUT, inside the source')
    bounded('the size of the shift', abs(shift), *SHIFT)
    if shift < 0:
        lead = -shift
        if b_in - lead < 0:
            raise ValueError(f'a J cut needs {lead} s of B before its IN point, and the source has {b_in} s')
        if a_out - a_in <= lead:
            raise ValueError('the J cut lead is longer than take A')
        sound = [(a_in, a_out - lead), (b_in - lead, b_out)]
    else:
        if a_out + shift > duration:
            raise ValueError(f'an L cut needs {shift} s of A after its OUT point, and the source ends first')
        if b_out - b_in <= shift:
            raise ValueError('the L cut lag is longer than take B')
        sound = [(a_in, a_out + shift), (b_in + shift, b_out)]
    return {'picture': [(a_in, a_out), (b_in, b_out)], 'sound': sound}


def split_command(source, plan, out):
    """The ffmpeg call that cuts the picture and the sound on their own points."""
    parts = []
    for i, (start, end) in enumerate(plan['picture']):
        parts.append(f'[0:v]trim={start:.3f}:{end:.3f},setpts=PTS-STARTPTS[v{i}]')
    for i, (start, end) in enumerate(plan['sound']):
        fade_out = max(end - start - FADE, 0)
        parts.append(f'[0:a]atrim={start:.3f}:{end:.3f},asetpts=PTS-STARTPTS,'
                     f'afade=t=in:d={FADE},afade=t=out:st={fade_out:.3f}:d={FADE}[a{i}]')
    parts.append('[v0][v1]concat=n=2:v=1:a=0[v];[a0][a1]concat=n=2:v=0:a=1[a]')
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(source), '-filter_complex', ';'.join(parts),
            '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', str(out)]


def ramp_pieces(span, speed, steps, duration):
    """The pieces of the shot with the speed of each: normal, easing up, full, easing down, normal."""
    start, end = span
    if not 0 <= start < end <= duration:
        raise ValueError('the ramp span needs IN before OUT, inside the shot')
    bounded('the speed', speed, *SPEED)
    if not 1 <= steps <= 6:
        raise ValueError('steps must be between 1 and 6')
    length = end - start
    ease = length * 0.15 / steps
    speeds = [1 + (speed - 1) * (i + 1) / (steps + 1) for i in range(steps)]
    pieces = [(0.0, start, 1.0)] if start > 0 else []
    cursor = start
    for value in speeds:
        pieces.append((cursor, cursor + ease, value))
        cursor += ease
    hold_end = end - ease * steps
    pieces.append((cursor, hold_end, speed))
    cursor = hold_end
    for value in reversed(speeds):
        pieces.append((cursor, cursor + ease, value))
        cursor += ease
    if end < duration:
        pieces.append((end, duration, 1.0))
    return [(round(a, 4), round(b, 4), round(s, 4)) for a, b, s in pieces]


def ramp_command(shot, pieces, span, out, info):
    """The ffmpeg call that plays each piece at its speed; sound only where the speed is normal."""
    parts, labels = [], []
    for i, (a, b, s) in enumerate(pieces):
        parts.append(f'[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{s}[v{i}]')
        labels.append(f'[v{i}]')
    parts.append(f'{"".join(labels)}concat=n={len(pieces)}:v=1:a=0[v]')
    silent = sum((b - a) / s for a, b, s in pieces if span[0] <= a < span[1])
    audio, count = [], 0
    if span[0] > 0:
        parts.append(f'{sound_of(0, info, 0, span[0])},afade=t=out:st={max(span[0] - FADE, 0):.3f}:d={FADE}[a0]')
        audio.append('[a0]')
        count += 1
    parts.append(f'anullsrc=r=48000:cl=stereo,atrim=0:{silent:.4f}[a{count}]')
    audio.append(f'[a{count}]')
    count += 1
    last = pieces[-1]
    if last[2] == 1.0 and last[0] >= span[1]:
        parts.append(f'{sound_of(0, info, last[0], last[1])},afade=t=in:d={FADE}[a{count}]')
        audio.append(f'[a{count}]')
        count += 1
    parts.append(f'{"".join(audio)}concat=n={count}:v=0:a=1[a]')
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(shot), '-filter_complex', ';'.join(parts),
            '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '18', '-c:a', 'aac', str(out)]


def shake_command(shot, info, strength, settle, out):
    """The ffmpeg call that jolts the frame and lets it settle over `settle` seconds."""
    bounded('the shake strength', strength, *STRENGTH)
    bounded('the settle time', settle, 0.1, 3.0)
    w, h = info['width'], info['height']
    margin = 1 - 2 * strength
    decay = f'exp(-t*{4.6 / settle:.3f})'
    x = f'(iw-ow)/2+(iw-ow)/2*sin(t*71)*{decay}'
    y = f'(ih-oh)/2+(ih-oh)/2*sin(t*53+1)*{decay}'
    graph = f"crop=w=iw*{margin:.4f}:h=ih*{margin:.4f}:x='{x}':y='{y}',scale={w}:{h},setsar=1"
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(shot), '-vf', graph, '-c:v', 'libx264', '-crf', '18',
            '-c:a', 'copy', str(out)]


def probe(path, runner):
    """The probe of a file, or None after saying it could not be read."""
    try:
        return parse_probe(runner(probe_command(path), capture_output=True, check=True, text=True).stdout)
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError, IndexError):
        print(f'cannot read {path}', file=sys.stderr)
        return None


def main(argv=None, runner=subprocess.run):
    """Dispatch the four modes."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest='mode', required=True)
    join = modes.add_parser('join')
    join.add_argument('a')
    join.add_argument('b')
    join.add_argument('--kind', required=True)
    join.add_argument('--length', type=float, default=0.4)
    join.add_argument('--out', required=True)
    split = modes.add_parser('split')
    split.add_argument('source')
    split.add_argument('--a', type=float, nargs=2, required=True)
    split.add_argument('--b', type=float, nargs=2, required=True)
    split.add_argument('--shift', type=float, required=True)
    split.add_argument('--out', required=True)
    ramp = modes.add_parser('ramp')
    ramp.add_argument('shot')
    ramp.add_argument('--span', type=float, nargs=2, required=True)
    ramp.add_argument('--speed', type=float, required=True)
    ramp.add_argument('--steps', type=int, default=3)
    ramp.add_argument('--out', required=True)
    shake = modes.add_parser('shake')
    shake.add_argument('shot')
    shake.add_argument('--strength', type=float, default=0.03)
    shake.add_argument('--settle', type=float, default=0.6)
    shake.add_argument('--out', required=True)
    args = parser.parse_args(argv)

    first = args.a if args.mode == 'join' else getattr(args, 'source', None) or args.shot
    info = probe(first, runner)
    if info is None:
        return 2
    try:
        if args.mode == 'join':
            other = probe(args.b, runner)
            if other is None:
                return 2
            command = join_command(args.a, args.b, info, other, args.kind, args.length, args.out)
        elif args.mode == 'split':
            if not info['audio']:
                raise ValueError('a J or L cut moves sound against picture, and this source has no sound')
            command = split_command(args.source, split_plan(args.a, args.b, args.shift, info['duration']), args.out)
        elif args.mode == 'ramp':
            pieces = ramp_pieces(args.span, args.speed, args.steps, info['duration'])
            command = ramp_command(args.shot, pieces, args.span, args.out, info)
        else:
            command = shake_command(args.shot, info, args.strength, args.settle, args.out)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    try:
        runner(command, check=True)
    except (OSError, subprocess.CalledProcessError):
        print(f'ffmpeg could not render {args.out}', file=sys.stderr)
        return 2
    print(args.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
