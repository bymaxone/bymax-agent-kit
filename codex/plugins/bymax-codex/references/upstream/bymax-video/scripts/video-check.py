#!/usr/bin/env python3
"""Measure a finished video against its delivery target, and make a frame sheet to read.

Layer: plugin helper script of /bymax-video:compose and /bymax-video:edit (the delivery check).
It measures what a machine can measure: frame size, frame rate, duration, codecs,
integrated loudness, true peak, black stretches and whether a third of the frame
shows nothing but a flat backdrop. It does not judge whether the
audio sounds right, whether text is centred or whether a cut lands on the word:
the frame sheet exists so a reader can look, and the report says which is which.

Usage: video-check.py <video> [--width 1080] [--height 1920] [--fps 30]
                      [--lufs -14] [--tolerance 1.0] [--peak -1.0]
                      [--min-duration S] [--max-duration S]
                      [--sheet <sheet.jpg>] [--every 2.0] [--json] [--audio-only | --silent]
                      [--closeups <folder>] [--closeup-every 3.0] [--allow-empty]
                      [--visual-plan PLAN --evidence DIR [--prepare-visual] [--visual-only]]
Visual review uses the plan and decision format in generate/references/picture-audit.md.
Preparation writes a pending review only. Visual-only checks a source clip without delivery targets.
`--closeups` writes the upper and the lower half of the frame at full size, each beside
the same half one frame later, every `--closeup-every` seconds: what the sheet is too
small to show (an outline, a hand, small text) and what flickers between two frames.
`--allow-empty` accepts a film that leaves a third of the frame flat on purpose.
`--silent` requires a video without an audio stream and retains all picture checks.
`--audio-only` measures a mix that has no picture: only the audio rows are checked.
Exit status: 0 when preparation works or every check and review passes, 1 when one does not or a
picture asked for could not be written, 2 when the file to measure cannot be read.
"""
import argparse
import json
import math
import pathlib
import re
import runpy
import subprocess
import sys

BLACK = re.compile(r'black_start:([\d.]+) black_end:([\d.]+)')
COLUMNS = 6
SAMPLE = (54, 96)
FLAT_SPREAD = 4
FLAT_ROWS = 0.9
THIRDS = ('upper', 'middle', 'lower')


def fraction(text):
    """A frame rate such as 30/1 or 30000/1001 as a number; 0 when it cannot be read."""
    top, _, bottom = (text or '0').partition('/')
    try:
        return float(top) / float(bottom or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def parse_probe(data):
    """The facts of the first video stream and the first audio stream of an ffprobe report."""
    video = next((s for s in data.get('streams', []) if s.get('codec_type') == 'video'), None)
    audio = next((s for s in data.get('streams', []) if s.get('codec_type') == 'audio'), None)
    if video is None and audio is None:
        return None
    video = video or {}
    return {
        'has_picture': bool(video),
        'width': video.get('width'), 'height': video.get('height'),
        'fps': round(fraction(video.get('avg_frame_rate')), 3),
        'duration': round(float(data.get('format', {}).get('duration', 0)), 3),
        'video_codec': video.get('codec_name'), 'pixel_format': video.get('pix_fmt'),
        'audio_codec': audio.get('codec_name') if audio else None,
        'sample_rate': int(audio['sample_rate']) if audio and audio.get('sample_rate') else None,
    }


def parse_loudness(text):
    """Integrated loudness and true peak from the summary ffmpeg's ebur128 filter prints."""
    summary = text[text.rfind('Summary:'):] if 'Summary:' in text else ''
    loud = re.search(r'I:\s+(-?[\d.]+) LUFS', summary)
    peak = re.search(r'Peak:\s+(-?[\d.]+) dBFS', summary)
    return {'lufs': float(loud.group(1)) if loud else None,
            'true_peak': float(peak.group(1)) if peak else None}


def parse_black(text):
    """Black stretches as [start, end] pairs, from ffmpeg's blackdetect lines."""
    return [[float(a), float(b)] for a, b in BLACK.findall(text)]


def split_grey(raw, width, height):
    """Raw grey bytes as frames, each a list of rows of bytes."""
    size = width * height
    return [[raw[at + row * width: at + (row + 1) * width] for row in range(height)]
            for at in range(0, len(raw) - size + 1, size)]


def flat_thirds(frame):
    """Which thirds of one frame are flat: nearly every row holds one tone from edge to edge.

    A plain colour or a top-to-bottom gradient is flat; footage, a drawing or anything
    placed in that third is not.
    """
    third = len(frame) // 3
    flat = []
    for index in range(3):
        rows = frame[index * third: (index + 1) * third]
        same = sum(1 for row in rows if max(row) - min(row) <= FLAT_SPREAD)
        flat.append(bool(rows) and same / len(rows) >= FLAT_ROWS)
    return flat


def empty_thirds(frames):
    """For each third of the frame, the share of sampled frames in which it is flat."""
    if not frames:
        return {}
    seen = [flat_thirds(frame) for frame in frames]
    return {name: round(sum(1 for flat in seen if flat[index]) / len(seen), 3)
            for index, name in enumerate(THIRDS)}


def verdicts(facts, want):
    """One row per check: its name, whether it passed and what was measured."""
    rows = [] if want.audio_only else [
        ('frame size', (facts['width'], facts['height']) == (want.width, want.height),
         f"{facts['width']}x{facts['height']}, wanted {want.width}x{want.height}"),
        ('frame rate', abs(facts['fps'] - want.fps) < 0.01, f"{facts['fps']} fps, wanted {want.fps}"),
        ('video codec', facts['video_codec'] == 'h264' and facts['pixel_format'] == 'yuv420p',
         f"{facts['video_codec']} {facts['pixel_format']}, wanted h264 yuv420p"),
    ]
    silent = getattr(want, 'silent', False)
    if silent:
        rows.append(('audio stream', facts['audio_codec'] is None, f"{facts['audio_codec']}, wanted none"))
    else:
        rows.append(('audio stream', facts['audio_codec'] == 'aac', f"{facts['audio_codec']}, wanted aac"))
    if want.min_duration is not None or want.max_duration is not None:
        low = want.min_duration or 0
        high = want.max_duration or math.inf
        rows.append(('duration', low <= facts['duration'] <= high, f"{facts['duration']} s, wanted {low} to {high}"))
    if not silent and facts.get('lufs') is not None:
        rows.append(('loudness', abs(facts['lufs'] - want.lufs) <= want.tolerance,
                     f"{facts['lufs']} LUFS, wanted {want.lufs} within {want.tolerance}"))
        rows.append(('true peak', facts['true_peak'] is not None and facts['true_peak'] <= want.peak,
                     f"{facts['true_peak']} dBTP, ceiling {want.peak}"))
    elif not silent:
        rows.append(('loudness', False, 'no loudness could be measured'))
    opening = [b for b in facts.get('black', []) if b[0] < 0.05]
    if not want.audio_only:
        rows.append(('first frame', not opening,
                     'the film opens on black' if opening else 'the first frame is not black'))
    empty = {name: share for name, share in (facts.get('empty') or {}).items() if share > 0.5}
    if not want.audio_only and 'empty' in facts and not getattr(want, 'allow_empty', False):
        unread = facts['empty'] is None
        rows.append(('frame use', not unread and not empty,
                     'no frame could be sampled' if unread else
                     '; '.join(f'the {name} third is a flat backdrop in {round(share * 100)}% of the frames'
                               for name, share in empty.items())
                     or 'every third of the frame carries picture'))
    return [{'check': name, 'ok': bool(ok), 'detail': detail} for name, ok, detail in rows]


def sheet_command(video, out, every, duration):
    """The ffmpeg command for a sheet of one frame every `every` seconds, six to a row."""
    count = max(int(duration / every), 1)
    rows = math.ceil(count / COLUMNS)
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf',
            f'fps=1/{every},scale=270:-1,tile={COLUMNS}x{rows}', '-frames:v', '1', '-q:v', '3', str(out)]


def measure(video, runner=subprocess.run):
    """Everything the checks read, or None when ffprobe finds no stream to measure."""
    probed = runner(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(video)],
                    capture_output=True, text=True, check=False)
    try:
        facts = parse_probe(json.loads(probed.stdout or '{}'))
    except ValueError:
        facts = None
    if facts is None:
        return None
    if facts['audio_codec']:
        heard = runner(['ffmpeg', '-hide_banner', '-nostats', '-i', str(video), '-filter_complex',
                        'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True, check=False)
        facts.update(parse_loudness(heard.stderr))
    facts['black'] = []
    if facts['has_picture']:
        seen = runner(['ffmpeg', '-hide_banner', '-nostats', '-i', str(video), '-an', '-vf',
                       'blackdetect=d=0.1:pix_th=0.06', '-f', 'null', '-'],
                      capture_output=True, text=True, check=False)
        facts['black'] = parse_black(seen.stderr)
        width, height = SAMPLE
        grey = runner(['ffmpeg', '-v', 'error', '-i', str(video), '-an', '-vf',
                       f'fps=1,scale={width}:{height},format=gray', '-f', 'rawvideo', '-'],
                      capture_output=True, check=False)
        raw = grey.stdout if isinstance(grey.stdout, (bytes, bytearray)) else b''
        facts['empty'] = empty_thirds(split_grey(raw, width, height)) if raw else None
    return facts


def closeup_times(duration, every):
    """The moments looked at closely: the middle of each stretch of `every` seconds."""
    count = max(int(duration / every), 1)
    return [round(min((index + 0.5) * every, max(duration - 0.1, 0)), 3) for index in range(count)]


def closeup_command(video, out, time, half, height):
    """One close-up: the upper or the lower half of the frame at full size, beside the same half one frame later.

    The sheet shrinks a frame, which hides an outline, a hand
    and small text. Two neighbouring frames side by side show what flickers.
    """
    top = 0 if half == 'upper' else height // 2
    return ['ffmpeg', '-v', 'error', '-y', '-ss', f'{time:.3f}', '-i', str(video), '-vf',
            f'crop=iw:{height // 2}:0:{top},tile=2x1', '-frames:v', '1', '-q:v', '3', str(out)]


def write_closeups(video, folder, facts, every, runner):
    """Write the close-ups into `folder`; return the paths that exist and the paths that could not be written."""
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    written, missing = [], []
    for time in closeup_times(facts['duration'], every):
        for half in ('upper', 'lower'):
            out = folder / f'closeup-{time:07.3f}-{half}.jpg'
            made = runner(closeup_command(video, out, time, half, facts['height']), check=False).returncode == 0
            (written if made and out.is_file() else missing).append(str(out))
    return written, missing


def arguments(argv):
    """Keep standalone visual preparation separate from delivery measurement."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video')
    parser.add_argument('--width', type=int, default=1080)
    parser.add_argument('--height', type=int, default=1920)
    parser.add_argument('--fps', type=float, default=30)
    parser.add_argument('--lufs', type=float, default=-14.0)
    parser.add_argument('--tolerance', type=float, default=1.0)
    parser.add_argument('--peak', type=float, default=-1.0)
    parser.add_argument('--min-duration', type=float)
    parser.add_argument('--max-duration', type=float)
    parser.add_argument('--sheet')
    parser.add_argument('--every', type=float, default=2.0)
    parser.add_argument('--closeups', help='folder for full-size halves of the frame, two neighbouring frames each')
    parser.add_argument('--closeup-every', type=float, default=3.0)
    parser.add_argument('--json', action='store_true')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--audio-only', action='store_true')
    mode.add_argument('--silent', action='store_true', help='require a picture and no audio track')
    parser.add_argument('--allow-empty', action='store_true')
    parser.add_argument('--visual-plan')
    parser.add_argument('--evidence')
    parser.add_argument('--prepare-visual', action='store_true')
    parser.add_argument('--visual-only', action='store_true')
    want = parser.parse_args(argv)
    given = want.visual_plan is not None or want.evidence is not None
    if given or want.prepare_visual or want.visual_only:
        if not want.visual_plan or not want.evidence or want.audio_only:
            parser.error('visual review needs both --visual-plan and --evidence on a video')
        if (want.prepare_visual or want.visual_only) and (want.sheet or want.closeups):
            parser.error('request the sheet and close-ups in the delivery pass')
    return want


def visual_result(want):
    """A missing or stale review must block delivery even when all measurements pass."""
    helper = pathlib.Path(__file__).resolve().with_name('video-audit.py')
    try:
        return runpy.run_path(str(helper))['audit'](want)
    except (ValueError, OSError, subprocess.CalledProcessError, KeyError, TypeError) as error:
        return {'status': 'invalid', 'error': str(error)}


def main(argv=None, runner=subprocess.run):
    """Print independent visual and technical results. Preparation grants no verdict."""
    want = arguments(argv)
    visual = visual_result(want) if want.visual_plan else {'status': 'not requested'}
    if want.prepare_visual or want.visual_only:
        print(json.dumps({'visual': visual}, indent=2))
        return 0 if visual['status'] == ('pending' if want.prepare_visual else 'reviewed') else 1
    facts = measure(want.video, runner)
    if facts is None or not (facts['has_picture'] or want.audio_only):
        print(f'{want.video}: no video stream could be read', file=sys.stderr)
        return 2
    rows = verdicts(facts, want)
    unwritten = []
    if want.sheet and facts['has_picture']:
        sheet = pathlib.Path(want.sheet)
        made = runner(sheet_command(want.video, sheet, want.every, facts['duration']), check=False).returncode == 0
        if not (made and sheet.is_file()):
            unwritten.append(str(sheet))
    closeups = []
    if want.closeups and facts['has_picture']:
        closeups, missing = write_closeups(want.video, want.closeups, facts, max(want.closeup_every, 0.2), runner)
        unwritten += missing
    if unwritten:
        rows.append({'check': 'pictures to read', 'ok': False,
                     'detail': f'{len(unwritten)} could not be written: ' + ', '.join(unwritten)})
    if want.json:
        print(json.dumps({'facts': facts, 'checks': rows, 'visual': visual, 'closeups': closeups, 'unwritten': unwritten}, indent=2))
    else:
        if want.visual_plan:
            print('VISUAL', visual['status'], visual.get('error', visual.get('path')))
        for row in rows:
            print(f"{'PASS' if row['ok'] else 'FAIL'}  {row['check']}: {row['detail']}")
        if closeups:
            print(f'LOOK  {len(closeups)} close-up(s) in {want.closeups}: every one is read before delivery')
    ready = not want.visual_plan or visual['status'] == 'reviewed'
    return 0 if ready and all(row['ok'] for row in rows) else 1


if __name__ == '__main__':
    sys.exit(main())
