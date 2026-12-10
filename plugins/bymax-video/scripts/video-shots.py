#!/usr/bin/env python3
"""Find the cuts of a video and describe its pacing, with one frame per shot to read.

Layer: plugin helper script of /bymax-video:reference (reading a reference video).
ffmpeg scores how much each frame differs from the one before. A score past the cut
threshold is a cut; a score between the change threshold and the cut threshold is a
change inside a shot, such as a card entering or a layout switching. The script
turns the cuts into shots, reports how long they run, lists the changes, and writes
a sheet with the middle frame of every shot. A slow move or a fade scores low on
every frame and is found by neither: the sheet and denser frame samples are how
those are read.

Usage: video-shots.py <video> --out <shots.json> [--sheet <shots.jpg>] [--colours 5]
                      [--threshold 0.30] [--change 0.08] [--min-shot 0.25] [--apart 0.4]
"""
import argparse
import json
import math
import pathlib
import re
import statistics
import subprocess
import sys

SCORED = re.compile(r'pts_time:([\d.]+)\s*\n\s*lavfi\.scene_score=([\d.]+)')
COLUMNS = 6
SWATCH = 16
STEP = 32


def scene_command(video, lowest):
    """The ffmpeg command that prints the time and the score of every frame past the lowest threshold."""
    return ['ffmpeg', '-hide_banner', '-nostats', '-v', 'error', '-i', str(video), '-an', '-vf',
            f"select='gt(scene,{lowest})',metadata=print:file=-", '-f', 'null', '-']


def parse_scores(text):
    """(time, score) pairs in time order, from the metadata filter's printed lines."""
    return sorted((float(time), float(score)) for time, score in SCORED.findall(text))


def changes(scores, threshold, cuts, apart):
    """Times something changes inside a shot: below the cut threshold, away from a cut and from each other."""
    found = []
    for time, score in scores:
        if score >= threshold or any(abs(time - cut) < apart for cut in cuts):
            continue
        if not found or time - found[-1] >= apart:
            found.append(round(time, 3))
    return found


def shots(cuts, duration, shortest):
    """Shots between the cuts; a cut that would leave a shot shorter than `shortest` is dropped."""
    edges = [0.0]
    for cut in cuts:
        if cut - edges[-1] >= shortest and duration - cut >= shortest:
            edges.append(cut)
    edges.append(duration)
    return [{'index': index + 1, 'start': round(start, 3), 'end': round(end, 3), 'length': round(end - start, 3)}
            for index, (start, end) in enumerate(zip(edges, edges[1:]))]


def pacing(found):
    """How the shots run: count, mean, median, the shortest and the longest, and cuts per minute."""
    lengths = [shot['length'] for shot in found]
    total = sum(lengths)
    return {
        'shots': len(lengths),
        'mean': round(statistics.mean(lengths), 2),
        'median': round(statistics.median(lengths), 2),
        'shortest': min(lengths),
        'longest': max(lengths),
        'cuts_per_minute': round((len(lengths) - 1) * 60 / total, 1) if total else 0.0,
        'first_shot': lengths[0],
    }


def sheet_command(video, out, found, fps):
    """The ffmpeg command for a sheet holding the middle frame of every shot, six to a row."""
    frames = middle_frames(found, fps)
    picked = '+'.join(f'eq(n,{frame})' for frame in frames)
    rows = math.ceil(len(frames) / COLUMNS)
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-an', '-vf',
            f"select='{picked}',scale=270:-1,tile={COLUMNS}x{rows}", '-fps_mode', 'vfr', '-frames:v', '1',
            '-q:v', '3', str(out)]


def middle_frames(found, fps):
    """The frame number in the middle of every shot, each once, in order."""
    return sorted({int((shot['start'] + shot['length'] / 2) * fps) for shot in found})


def colour_command(video, found, fps):
    """The ffmpeg command that prints the middle frame of every shot as a small square of raw RGB."""
    picked = '+'.join(f'eq(n,{frame})' for frame in middle_frames(found, fps))
    return ['ffmpeg', '-v', 'error', '-i', str(video), '-an', '-vf', f"select='{picked}',scale={SWATCH}:{SWATCH}",
            '-fps_mode', 'vfr', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']


def colours(raw, count):
    """The colours that fill most of the sampled frames: each a hex value and its share of the pixels.

    Pixels are grouped in steps of STEP per channel and a group is reported as the mean
    of its pixels, so a flat brand colour comes out as itself and a photograph as a few
    averages. It says which colours fill the frame, not which one the eye is drawn to.
    Bytes past the last whole pixel are ignored, and nothing read is no colour.
    """
    raw, groups = raw or b'', {}
    for at in range(0, len(raw) - len(raw) % 3, 3):
        red, green, blue = raw[at], raw[at + 1], raw[at + 2]
        group = groups.setdefault((red // STEP, green // STEP, blue // STEP), [0, 0, 0, 0])
        group[0] += 1
        group[1] += red
        group[2] += green
        group[3] += blue
    pixels = sum(group[0] for group in groups.values())
    ranked = sorted(groups.values(), key=lambda group: (-group[0], group[1:]))[:max(count, 0)]
    return [{'hex': '#{:02x}{:02x}{:02x}'.format(*(total // seen for total in (red, green, blue))),
             'share': round(seen / pixels, 3)} for seen, red, green, blue in ranked]


def probe(video, runner):
    """The video's duration in seconds and its frame rate."""
    asked = runner(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                    'stream=avg_frame_rate:format=duration', '-of', 'json', str(video)],
                   capture_output=True, text=True, check=True)
    data = json.loads(asked.stdout)
    top, _, bottom = data['streams'][0]['avg_frame_rate'].partition('/')
    return float(data['format']['duration']), float(top) / float(bottom or 1)


def main(argv=None, runner=subprocess.run):
    """Write the shot list and the pacing; write the sheet when asked."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video')
    parser.add_argument('--out', required=True)
    parser.add_argument('--sheet')
    parser.add_argument('--threshold', type=float, default=0.30)
    parser.add_argument('--change', type=float, default=0.08)
    parser.add_argument('--min-shot', type=float, default=0.25)
    parser.add_argument('--apart', type=float, default=0.4)
    parser.add_argument('--colours', type=int, default=0, help='also report this many colours of the shots')
    args = parser.parse_args(argv)
    duration, fps = probe(args.video, runner)
    seen = runner(scene_command(args.video, min(args.change, args.threshold)),
                  capture_output=True, text=True, check=False)
    scores = parse_scores(seen.stdout)
    found = shots([time for time, score in scores if score >= args.threshold], duration, args.min_shot)
    cuts = [shot['start'] for shot in found[1:]]
    moved = changes(scores, args.threshold, cuts, args.apart)
    report = {'duration': round(duration, 3), 'fps': round(fps, 3),
              'pacing': {**pacing(found), 'changes': len(moved)}, 'shots': found, 'changes': moved}
    unread = False
    if args.colours > 0:
        seen = runner(colour_command(args.video, found, fps), capture_output=True, check=False)
        report['colours'] = colours(seen.stdout, args.colours) if seen.returncode == 0 else []
        unread = not report['colours']
    pathlib.Path(args.out).write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps(report['pacing']))
    if 'colours' in report:
        print(' '.join(f"{colour['hex']} {colour['share']:.0%}" for colour in report['colours']) or
              'the colours could not be read', file=sys.stdout if report['colours'] else sys.stderr)
    if args.sheet:
        sheet = pathlib.Path(args.sheet)
        made = runner(sheet_command(args.video, sheet, found, fps), check=False).returncode == 0
        if not (made and sheet.is_file()):
            print(f'the sheet {sheet} could not be written', file=sys.stderr)
            return 1
    return 1 if unread else 0


if __name__ == '__main__':
    sys.exit(main())
