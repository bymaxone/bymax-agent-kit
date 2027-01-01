#!/usr/bin/env python3
"""Read the beat of a music track, fit the track to a film, and put cuts on the beat.

Layer: plugin helper script of /bymax-video:music (the soundtrack).
`beats` decodes the track locally with ffmpeg, measures how the loudness rises from
one short frame to the next (the onsets), finds the tempo whose period repeats best
in that curve between 60 and 180 beats a minute, lays the beat grid on the onsets
and picks the loudest beat of four as the first beat of
each bar. It says how clear the beat was: a weak beat is no grid to cut on. It also
says when the track is flat, as loud from its first bar to its last: such a track
marks no moment of the film until the mix gives it a stop or a quiet stretch.
`fit` makes a copy of the track exactly as long as the film. A track longer than the
film starts on a bar, or at its opening, so that the film ends where a bar of the track ends; a track
shorter than the film repeats whole bars, so the loop point falls on a bar line.
`snap` moves the cuts of a montage onto the nearest beat when one is close enough,
and leaves a cut where it is when moving it would land inside a spoken word.
Everything runs here: nothing is uploaded and nothing is generated.

Usage: video-music.py beats <track> --out <beats.json>
       video-music.py fit <track> <beats.json> --duration <seconds> --out <music.wav>
                      [--fade 0] [--dry-run]
       video-music.py snap <cuts.json> <beats.json> --out <snapped.json>
                      [--tolerance 0.15] [--words <words.json>]
`cuts.json` is a list of times in seconds, or of objects with an "at" time.
Exit status: 0 on success, 1 when the input is refused, 2 when a file cannot be read
or ffmpeg fails.
"""
import argparse
import array
import json
import math
import pathlib
import subprocess
import sys

RATE = 11025
HOP = 256
FRAME = 512
TEMPO = (60.0, 180.0)
PRIOR_CENTRE = 120.0
PRIOR_WIDTH = 1.0
CLEAR = 0.3
# A rise of a tenth of a decade in one hop is an attack; fewer than four of them is no rhythm.
ONSET_FLOOR = 0.1
FEWEST_ONSETS = 4
BEATS_PER_BAR = 4
# A second this far under the loud part is heard as quieter; fewer of them than this is a flat track.
QUIETER_DB = 3.0
FEWEST_QUIET = 2
SILENT_DB = 40.0
# The frame whose loudness rises most sits a little before the attack it hears.
LATENCY = (FRAME - HOP / 2) / RATE


def decode_command(track):
    """The ffmpeg call that turns any track into mono 16-bit samples on stdout."""
    return ['ffmpeg', '-v', 'error', '-i', str(track), '-ac', '1', '-ar', str(RATE), '-f', 's16le', '-']


def loudness(samples):
    """The log energy of each analysis frame, one per hop."""
    frames = []
    for start in range(0, max(len(samples) - FRAME, 0) + 1, HOP):
        chunk = samples[start:start + FRAME]
        energy = sum(value * value for value in chunk) / max(len(chunk), 1)
        frames.append(math.log10(energy + 1.0))
    return frames


def rises(levels):
    """How much the loudness rises at each hop: the curve the beat is read from."""
    return [0.0] + [max(0.0, b - a) for a, b in zip(levels, levels[1:])]


def smooth(curve):
    """The curve blurred over five frames, so an onset that falls between two frames still lines up."""
    kernel = (1, 4, 6, 4, 1)
    padded = [0.0, 0.0] + list(curve) + [0.0, 0.0]
    return [sum(k * padded[i + j] for j, k in enumerate(kernel)) / 16 for i in range(len(curve))]


def tempo(curve, fps):
    """The period in frames that repeats best, weighted toward common tempos, and how clearly."""
    if sum(1 for value in curve if value > ONSET_FLOOR) < FEWEST_ONSETS:
        return None, 0.0
    blurred = smooth(curve)
    mean = sum(blurred) / max(len(blurred), 1)
    centred = [value - mean for value in blurred]
    shortest = int(fps * 60.0 / TEMPO[1])
    longest = int(math.ceil(fps * 60.0 / TEMPO[0]))
    scores = {}
    for lag in range(max(shortest, 1), longest + 1):
        if lag >= len(centred):
            break
        total = sum(a * b for a, b in zip(centred, centred[lag:])) / (len(centred) - lag)
        bpm = 60.0 * fps / lag
        weight = math.exp(-0.5 * (math.log2(bpm / PRIOR_CENTRE) / PRIOR_WIDTH) ** 2)
        scores[lag] = total * weight
    if not scores:
        return None, 0.0
    best = max(scores, key=scores.get)
    if scores[best] <= 0:
        return None, 0.0
    period = float(best)
    left, right = scores.get(best - 1), scores.get(best + 1)
    if left is not None and right is not None:
        bend = left - 2 * scores[best] + right
        if bend < 0:
            period += 0.5 * (left - right) / bend
    variance = sum(value * value for value in centred) / len(centred)
    raw = sum(a * b for a, b in zip(centred, centred[best:])) / (len(centred) - best)
    clarity = raw / variance if variance > 0 else 0.0
    return period, clarity


def grid(curve, period):
    """The offset of the beat grid that lands on the strongest onsets, and the beat frames."""
    def frames_from(offset):
        found, position = [], float(offset)
        while position < len(curve):
            found.append(int(round(position)))
            position += period
        return [frame for frame in found if frame < len(curve)]

    blurred = smooth(curve)
    best = max(range(int(math.ceil(period))), key=lambda o: sum(blurred[f] for f in frames_from(o)))
    return frames_from(best)


def bars(levels, frames):
    """Which beat of four is loudest on average: the first beat of each bar.

    The rise in loudness is about the same for every hit, so the bar start is read from how
    loud each beat is, at its peak over the next few frames.
    """
    def peak(frame):
        return max(levels[frame:frame + 3] or [0.0])

    sums = [sum(peak(f) for f in frames[phase::BEATS_PER_BAR]) / max(len(frames[phase::BEATS_PER_BAR]), 1)
            for phase in range(BEATS_PER_BAR)]
    return sums.index(max(sums))


def quiet_seconds(levels, fps):
    """How many seconds are clearly quieter than the loud part, or None when nothing sounds.

    Silence before the track and the fade after its last loud second are left out: every track has them.
    """
    size = max(round(fps), 1)
    seconds = [10 * math.log10(sum(10 ** level for level in levels[at:at + size]) / size)
               for at in range(0, len(levels) - size + 1, size)]
    if not seconds or max(seconds) <= 0:
        return None
    loud = sorted(seconds)[int(len(seconds) * 0.9)]
    first = next(at for at, level in enumerate(seconds) if level > loud - SILENT_DB)
    # The second the track comes in on is partly the silence before it.
    first += first > 0
    last = max(at for at, level in enumerate(seconds) if level > loud - QUIETER_DB)
    return sum(1 for level in seconds[first:last + 1] if level <= loud - QUIETER_DB)


def analyse(samples, rate=RATE):
    """The tempo, the beats, the bar starts, how clear the beat is and how flat the track is, from raw samples."""
    levels = loudness(samples)
    curve = rises(levels)
    fps = rate / HOP
    duration = len(samples) / rate
    period, clarity = tempo(curve, fps)
    quiet = quiet_seconds(levels, fps)
    dynamics = {'quiet_seconds': quiet, 'flat': quiet is not None and quiet < FEWEST_QUIET}
    if period is None:
        return {'duration': round(duration, 3), **dynamics, 'bpm': None, 'clarity': 0.0, 'clear': False,
                'beats': [], 'downbeats': []}
    frames = grid(curve, period)
    first = bars(levels, frames)
    beats = [round(frame / fps + LATENCY, 3) for frame in frames]
    return {
        'duration': round(duration, 3),
        **dynamics,
        'bpm': round(60.0 * fps / period, 1),
        'clarity': round(clarity, 2),
        'clear': clarity >= CLEAR,
        'beats': beats,
        'downbeats': beats[first::BEATS_PER_BAR],
    }


def fit_plan(found, duration):
    """Where the copy starts and which bars repeat so it lasts exactly the film.

    A long track: the start is the opening or the bar start that makes the film end nearest a bar end.
    A short track: the track plays up to its last bar start, then the span from the first
    to the last bar start repeats as often as needed, so every joint falls on a bar start.
    Raises ValueError when the track has no bars.
    """
    if duration <= 0:
        raise ValueError('the film duration must be above zero')
    bars_at = found.get('downbeats') or []
    length = found.get('duration') or 0.0
    if length >= duration:
        starts = [0.0] + [b for b in bars_at if b + duration <= length]
        if not bars_at:
            return {'start': 0.0, 'repeats': 0, 'loop': None, 'lands': None}

        def miss(start):
            return min(abs(b - (start + duration)) for b in bars_at + [length])

        start = min(starts, key=miss)
        return {'start': round(start, 3), 'repeats': 0, 'loop': None, 'lands': round(miss(start), 3)}
    if len(bars_at) < 2:
        raise ValueError('the track is shorter than the film and has no two bar starts to repeat between')
    loop = (bars_at[0], bars_at[-1])
    span = loop[1] - loop[0]
    repeats = max(int(math.ceil((duration - loop[1]) / span)), 1)
    return {'start': 0.0, 'repeats': repeats, 'loop': [round(loop[0], 3), round(loop[1], 3)], 'lands': None}


def fitted_grid(found, plan, duration):
    """The beat grid of the fitted copy, in seconds of the film.

    The cuts are snapped to the delivered soundtrack, so the source grid is shifted by the
    start of a long track, and laid again for every repeat of a short one.
    """
    beats = found.get('beats') or []
    downbeats = found.get('downbeats') or []

    def lay(times):
        if not plan['repeats']:
            start = plan['start']
            out = [t - start for t in times if start <= t <= start + duration]
        else:
            a, b = plan['loop']
            out = [t for t in times if t < b]
            for i in range(plan['repeats']):
                offset = b + i * (b - a)
                out += [t - a + offset for t in times if a <= t < b]
            out = [t for t in out if t <= duration]
        return [round(t, 3) for t in out]

    return {**found, 'duration': round(duration, 3), 'beats': lay(beats), 'downbeats': lay(downbeats)}


def grid_path(out):
    """Where fit writes the beat grid of its output: next to it, named after it."""
    out = pathlib.Path(out)
    return out.with_name(out.stem + '.beats.json')


def fit_command(track, plan, duration, out, fade=0.0):
    """The ffmpeg call that writes the fitted copy."""
    tail = f'atrim=0:{duration:.3f},asetpts=N/SR/TB'
    if fade > 0:
        tail += f',afade=t=out:st={max(duration - fade, 0):.3f}:d={fade:.3f}'
    if not plan['repeats']:
        start = plan['start']
        head = f'afade=t=in:d=0.02,' if start > 0 else ''
        return ['ffmpeg', '-v', 'error', '-y', '-ss', f'{start:.3f}', '-i', str(track),
                '-af', head + tail, str(out)]
    a, b = plan['loop']
    count = plan['repeats'] + 1
    labels = ''.join(f'[p{i}]' for i in range(count))
    parts = [f'[0:a]asplit={count}{labels}', f'[p0]atrim=0:{b:.3f},asetpts=N/SR/TB[s0]']
    for i in range(1, count):
        parts.append(f'[p{i}]atrim={a:.3f}:{b:.3f},asetpts=N/SR/TB[s{i}]')
    joined = ''.join(f'[s{i}]' for i in range(count))
    parts.append(f'{joined}concat=n={count}:v=0:a=1,{tail}[out]')
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(track), '-filter_complex', ';'.join(parts),
            '-map', '[out]', str(out)]


def inside_word(time, words):
    """True when the time falls strictly inside a spoken word."""
    return any(word['start'] < time < word['end'] for word in words)


def snap(cuts, beats, tolerance=0.15, words=None):
    """Each cut moved to its nearest beat when one is within the tolerance, with why."""
    result = []
    for cut in cuts:
        at = cut['at'] if isinstance(cut, dict) else cut
        if not isinstance(at, (int, float)) or at < 0:
            raise ValueError(f'a cut time must be a number of seconds, got {at!r}')
        nearest = min(beats, key=lambda beat: abs(beat - at)) if beats else None
        entry = {'at': round(float(at), 3), 'snapped': round(float(at), 3), 'moved': 0.0}
        if nearest is None or abs(nearest - at) > tolerance:
            entry['why'] = 'no beat close enough'
        elif words and inside_word(nearest, words):
            entry['why'] = 'the beat falls inside a spoken word'
        else:
            entry['snapped'] = nearest
            entry['moved'] = round(nearest - at, 3)
            entry['why'] = 'on the beat'
        result.append(entry)
    return result


def read_json(path, what):
    """A JSON file, or None after saying which one could not be read."""
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError) as error:
        print(f'cannot read {what}: {error}', file=sys.stderr)
        return None


def main(argv=None, runner=subprocess.run):
    """Dispatch the three modes."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest='mode', required=True)
    beat = modes.add_parser('beats')
    beat.add_argument('track')
    beat.add_argument('--out', required=True)
    fit = modes.add_parser('fit')
    fit.add_argument('track')
    fit.add_argument('beats')
    fit.add_argument('--duration', type=float, required=True)
    fit.add_argument('--out', required=True)
    fit.add_argument('--fade', type=float, default=0.0)
    fit.add_argument('--dry-run', action='store_true')
    move = modes.add_parser('snap')
    move.add_argument('cuts')
    move.add_argument('beats')
    move.add_argument('--out', required=True)
    move.add_argument('--tolerance', type=float, default=0.15)
    move.add_argument('--words')
    args = parser.parse_args(argv)

    if args.mode == 'beats':
        try:
            done = runner(decode_command(args.track), capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError):
            print(f'ffmpeg could not decode {args.track}', file=sys.stderr)
            return 2
        samples = array.array('h')
        samples.frombytes(done.stdout[:len(done.stdout) - len(done.stdout) % 2])
        found = analyse(samples)
        # Written even without a beat: it holds the track's length, which fit needs to trim it.
        pathlib.Path(args.out).write_text(json.dumps(found, indent=1) + '\n')
        if found['flat']:
            print(f"FLAT: {found['quiet_seconds']} s of this track are {QUIETER_DB:.0f} dB under its loud part: "
                  'give it its stops and quiet stretches in the film')
        if found['bpm'] is None:
            print('no beat found in this track: fit can still trim it by length', file=sys.stderr)
            return 1
        verdict = 'clear' if found['clear'] else 'weak: do not cut on this grid'
        print(f"{found['bpm']} bpm, {len(found['beats'])} beats, {len(found['downbeats'])} bars, "
              f"beat {verdict} (clarity {found['clarity']})")
        return 0

    if args.mode == 'fit':
        found = read_json(args.beats, 'the beat file')
        if found is None:
            return 2
        try:
            plan = fit_plan(found, args.duration)
        except ValueError as error:
            print(str(error), file=sys.stderr)
            return 1
        command = fit_command(args.track, plan, args.duration, args.out, args.fade)
        if args.dry_run:
            print(' '.join(command))
            return 0
        try:
            runner(command, check=True)
        except (OSError, subprocess.CalledProcessError):
            print(f'ffmpeg could not write {args.out}', file=sys.stderr)
            return 2
        grid = grid_path(args.out)
        grid.write_text(json.dumps(fitted_grid(found, plan, args.duration), indent=1) + '\n')
        if plan['repeats']:
            print(f"{args.out}: track up to its last bar start, then bars {plan['loop'][0]}-{plan['loop'][1]} s "
                  f"repeated {plan['repeats']} time(s)")
        else:
            lands = 'no bar found' if plan['lands'] is None else f"film ends {plan['lands']} s from a bar end"
            print(f"{args.out}: starts at {plan['start']} s, {lands}")
        print(f'beat grid of the fitted track: {grid}')
        return 0

    cuts = read_json(args.cuts, 'the cut list')
    found = read_json(args.beats, 'the beat file')
    words = read_json(args.words, 'the word timings') if args.words else []
    if cuts is None or found is None or words is None:
        return 2
    if not isinstance(cuts, list):
        print('the cut list must be a list', file=sys.stderr)
        return 1
    if not found.get('clear'):
        print('the beat of this track is weak: cuts stay where they are', file=sys.stderr)
        return 1
    try:
        moved = snap(cuts, found.get('beats') or [], args.tolerance, words)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    pathlib.Path(args.out).write_text(json.dumps(moved, indent=1) + '\n')
    on_beat = sum(1 for entry in moved if entry['why'] == 'on the beat')
    print(f'{on_beat} of {len(moved)} cuts on the beat')
    return 0


if __name__ == '__main__':
    sys.exit(main())
