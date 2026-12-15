#!/usr/bin/env python3
"""Measure the picture of a shot, correct it, give it a look, match it to another shot, and steady it.

Layer: plugin helper script of /bymax-video:color.
The agent cannot see colour the way a viewer does, so every step starts from numbers.
`measure` samples the shot and reports its exposure (mean luma), its contrast (the span
between the dark and the bright tenth), its colour cast (how far the chroma means sit
from neutral) and its saturation, each with a verdict against the range a phone screen
shows well. `correct` stretches the levels and neutralises the cast with ffmpeg's
normalize filter at a strength that keeps skin natural, then measures the result.
`look` applies a 3D LUT (a .cube file the user owns or made) mixed at a strength.
`match` moves a shot's exposure, saturation and cast toward a reference shot, so two
cameras or two days cut together. `stabilize` runs the two passes of vid.stab and
crops the moving edge away.
The source is never modified, and every output is measured again.

Usage: video-color.py measure <video> [--json]
       video-color.py correct <video> --out <file> [--strength 0.6]
       video-color.py look <video> --lut <file.cube> --out <file> [--strength 0.8]
       video-color.py match <video> --reference <video> --out <file>
       video-color.py stabilize <video> --out <file> [--smoothing 15] [--zoom 4]
Exit status: 0 on success (measure: 0 also when a verdict is off, the report says which),
1 when a value is out of bounds, 2 when a file cannot be read or ffmpeg fails.
"""
import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

# Ranges a phone screen shows well, on 8-bit values with neutral chroma at 128.
EXPOSURE = (95.0, 150.0)
CONTRAST = (110.0, 210.0)
CAST = 6.0
SATURATION = (25.0, 75.0)
KEYS = ('YAVG', 'YLOW', 'YHIGH', 'UAVG', 'VAVG', 'SATAVG')
# 4:2:0 is the chroma layout phones and browsers decode; a filter working in RGB would
# otherwise hand libx264 a 4:4:4 picture and get a High 4:4:4 file back.
ENCODE = ['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17']


def stats_command(video, samples=2):
    """The ffmpeg call that prints signalstats for a few frames a second."""
    graph = f'fps={samples},scale=480:-2,signalstats,metadata=print:file=-'
    return ['ffmpeg', '-v', 'error', '-i', str(video), '-vf', graph, '-an', '-f', 'null', '-']


def parse_stats(text):
    """The mean of each signalstats key over the sampled frames."""
    sums, counts = {}, {}
    for key, value in re.findall(r'lavfi\.signalstats\.([A-Z]+)=([-0-9.]+)', text):
        if key in KEYS:
            sums[key] = sums.get(key, 0.0) + float(value)
            counts[key] = counts.get(key, 0) + 1
    if 'YAVG' not in sums:
        raise ValueError('no frame was measured')
    return {key: round(sums[key] / counts[key], 2) for key in sums}


def verdicts(found):
    """Each measure with its verdict: ok, or what is wrong with it."""
    exposure = found['YAVG']
    contrast = found['YHIGH'] - found['YLOW']
    cast = ((found['UAVG'] - 128) ** 2 + (found['VAVG'] - 128) ** 2) ** 0.5
    saturation = found['SATAVG']

    def band(value, low, high, under, over):
        return under if value < low else over if value > high else 'ok'

    tint = 'ok'
    if cast > CAST:
        # U runs from yellow to blue and V from green to red, so the larger one names the cast.
        u, v = found['UAVG'] - 128, found['VAVG'] - 128
        if abs(u) >= abs(v):
            tint = 'warm' if u < 0 else 'cool'
        else:
            tint = 'red' if v > 0 else 'green'
    return {
        'exposure': {'value': exposure, 'verdict': band(exposure, *EXPOSURE, 'dark', 'bright')},
        'contrast': {'value': round(contrast, 2), 'verdict': band(contrast, *CONTRAST, 'flat', 'harsh')},
        'cast': {'value': round(cast, 2), 'verdict': tint},
        'saturation': {'value': saturation, 'verdict': band(saturation, *SATURATION, 'washed out', 'oversaturated')},
    }


def correct_command(video, strength, out):
    """Levels stretched and the cast neutralised, at a strength that keeps skin natural."""
    if not 0.1 <= strength <= 1.0:
        raise ValueError('the correction strength must be between 0.1 and 1.0')
    graph = f'normalize=blackpt=black:whitept=white:smoothing=24:independence=0.6:strength={strength}'
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf', graph, *ENCODE, '-c:a', 'copy', str(out)]


def look_command(video, lut, strength, out):
    """A LUT applied and mixed with the shot at the strength asked for."""
    if not 0.1 <= strength <= 1.0:
        raise ValueError('the look strength must be between 0.1 and 1.0')
    if pathlib.Path(lut).suffix.lower() != '.cube':
        raise ValueError('the look needs a .cube LUT file')
    escaped = str(lut).replace('\\', '/').replace(':', r'\:').replace("'", r"\'")
    graph = (f"[0:v]split[a][b];[b]lut3d=file='{escaped}'[c];"
             f"[a][c]blend=all_expr='A*(1-{strength})+B*{strength}'[v]")
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-filter_complex', graph, '-map', '[v]',
            '-map', '0:a?', *ENCODE, '-c:a', 'copy', str(out)]


def match_filter(found, reference):
    """The eq and lutyuv chain that moves a shot's exposure, saturation and cast toward a reference."""
    brightness = max(min((reference['YAVG'] - found['YAVG']) / 255.0, 0.3), -0.3)
    ratio = reference['SATAVG'] / found['SATAVG'] if found['SATAVG'] > 0 else 1.0
    saturation = max(min(ratio, 2.0), 0.5)
    du = round(reference['UAVG'] - found['UAVG'], 2)
    dv = round(reference['VAVG'] - found['VAVG'], 2)
    return f"eq=brightness={brightness:.3f}:saturation={saturation:.3f},lutyuv=u='clip(val+{du},0,255)':v='clip(val+{dv},0,255)'"


def stabilize_commands(video, smoothing, zoom, out, transforms):
    """The two vid.stab passes: detect the shake, then move each frame against it and crop the edge."""
    if not 1 <= smoothing <= 60:
        raise ValueError('smoothing must be between 1 and 60 frames')
    if not 0 <= zoom <= 15:
        raise ValueError('zoom must be between 0 and 15 percent')
    detect = ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf',
              f'vidstabdetect=shakiness=6:accuracy=15:result={transforms}', '-f', 'null', '-']
    apply = ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf',
             f'vidstabtransform=input={transforms}:smoothing={smoothing}:zoom={zoom}:optzoom=0,unsharp=5:5:0.6',
             *ENCODE, '-c:a', 'copy', str(out)]
    return [detect, apply]


def measure(video, runner):
    """The measures of a video, or None after saying it could not be read."""
    try:
        done = runner(stats_command(video), capture_output=True, check=True, text=True)
        return parse_stats(done.stdout + done.stderr)
    except (OSError, subprocess.CalledProcessError, ValueError):
        print(f'cannot measure {video}', file=sys.stderr)
        return None


def report(found):
    """One line per measure with its verdict."""
    for name, item in verdicts(found).items():
        print(f"{name}: {item['value']} ({item['verdict']})")


def main(argv=None, runner=subprocess.run):
    """Dispatch the five modes."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    modes = parser.add_subparsers(dest='mode', required=True)
    meter = modes.add_parser('measure')
    meter.add_argument('video')
    meter.add_argument('--json', action='store_true')
    fix = modes.add_parser('correct')
    fix.add_argument('video')
    fix.add_argument('--out', required=True)
    fix.add_argument('--strength', type=float, default=0.6)
    lut = modes.add_parser('look')
    lut.add_argument('video')
    lut.add_argument('--lut', required=True)
    lut.add_argument('--out', required=True)
    lut.add_argument('--strength', type=float, default=0.8)
    same = modes.add_parser('match')
    same.add_argument('video')
    same.add_argument('--reference', required=True)
    same.add_argument('--out', required=True)
    steady = modes.add_parser('stabilize')
    steady.add_argument('video')
    steady.add_argument('--out', required=True)
    steady.add_argument('--smoothing', type=int, default=15)
    steady.add_argument('--zoom', type=float, default=4.0)
    args = parser.parse_args(argv)

    if args.mode == 'measure':
        found = measure(args.video, runner)
        if found is None:
            return 2
        if args.json:
            print(json.dumps({'raw': found, 'verdicts': verdicts(found)}, indent=1))
        else:
            report(found)
        return 0

    try:
        if args.mode == 'correct':
            commands = [correct_command(args.video, args.strength, args.out)]
        elif args.mode == 'look':
            if not pathlib.Path(args.lut).is_file():
                print(f'cannot read {args.lut}', file=sys.stderr)
                return 2
            commands = [look_command(args.video, args.lut, args.strength, args.out)]
        elif args.mode == 'match':
            found, reference = measure(args.video, runner), measure(args.reference, runner)
            if found is None or reference is None:
                return 2
            commands = [['ffmpeg', '-v', 'error', '-y', '-i', str(args.video), '-vf', match_filter(found, reference),
                         *ENCODE, '-c:a', 'copy', str(args.out)]]
        else:
            # Checked before the folder exists, so a refused value leaves nothing behind.
            stabilize_commands(args.video, args.smoothing, args.zoom, args.out, 'unused.trf')
            transforms = str(pathlib.Path(tempfile.mkdtemp(prefix='vidstab-')) / 'transforms.trf')
            commands = stabilize_commands(args.video, args.smoothing, args.zoom, args.out, transforms)
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 1
    try:
        for command in commands:
            runner(command, check=True)
    except (OSError, subprocess.CalledProcessError):
        print(f'ffmpeg could not render {args.out}', file=sys.stderr)
        return 2
    finally:
        if args.mode == 'stabilize':
            shutil.rmtree(pathlib.Path(transforms).parent, ignore_errors=True)
    after = measure(args.out, runner)
    if after is None:
        return 2
    print(f'{args.out}:')
    report(after)
    return 0


if __name__ == '__main__':
    sys.exit(main())
