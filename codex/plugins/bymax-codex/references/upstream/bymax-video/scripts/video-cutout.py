#!/usr/bin/env python3
"""Cut a subject off a flat green or blue background, and find when its feet touch the ground.

Layer: plugin helper script of /bymax-video:generate (mascot and subject cut-outs).
`key` writes a VP9 WebM with an alpha channel, which a browser plays over any scene.
`strikes` reads that file's alpha at low resolution and reports the frames where
ground contact begins, with the horizontal position of the contact, so a marker can
land when and where the foot does. The contact curve cannot tell two feet apart
when the outline joins them: the result is a candidate list to confirm on a frame
sheet, and a composition may replace it with frames read by eye.

Usage: video-cutout.py key <green.mp4> --out <subject.webm> [--colour 0x00ff00]
                           [--similarity 0.16] [--blend 0.08] [--start S] [--end S]
       video-cutout.py strikes <subject.webm> --out <strikes.json> [--fps N] [--band 0.055]
"""
import argparse
import json
import pathlib
import subprocess
import sys

SAMPLE_WIDTH = 96
OPAQUE = 128


def spill_type(colour):
    """Which spill to remove for a key colour: blue when its blue channel leads, green otherwise.

    Removing green spill from a clip keyed on blue would grey out everything green on the subject.
    """
    value = int(str(colour).lower().replace('#', '').replace('0x', ''), 16)
    return 'blue' if value & 0xff > (value >> 8) & 0xff else 'green'


def key_command(source, out, colour, similarity, blend, start=None, end=None):
    """The ffmpeg command that keys the colour out, removes its spill and keeps the alpha."""
    cut = (['-ss', str(start)] if start is not None else []) + (['-to', str(end)] if end is not None else [])
    return ['ffmpeg', '-v', 'error', '-y', *cut, '-i', str(source), '-an', '-vf',
            f'chromakey={colour}:{similarity}:{blend},despill=type={spill_type(colour)},format=yuva420p',
            '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-b:v', '0', '-crf', '24', '-auto-alt-ref', '0', str(out)]


def alpha_command(source, width, height):
    """The ffmpeg command that prints the alpha channel as raw grey frames; libvpx keeps the alpha."""
    return ['ffmpeg', '-v', 'error', '-c:v', 'libvpx-vp9', '-i', str(source), '-vf',
            f'alphaextract,scale={width}:{height},format=gray', '-f', 'rawvideo', '-']


def split_frames(raw, width, height):
    """Raw grey bytes as a list of frames, each a list of rows of bytes."""
    size = width * height
    return [[raw[at + row * width: at + (row + 1) * width] for row in range(height)]
            for at in range(0, len(raw) - size + 1, size)]


def floor_row(frames):
    """The lowest row any frame draws the subject on: the ground."""
    for row in range(len(frames[0]) - 1, -1, -1):
        if any(max(frame[row]) >= OPAQUE for frame in frames):
            return row
    return None


def contact(frame, floor, depth):
    """How many subject pixels sit in the band above the ground, and their mean column."""
    columns = [x for row in frame[max(floor - depth + 1, 0): floor + 1] for x, value in enumerate(row)
               if value >= OPAQUE]
    return len(columns), (sum(columns) / len(columns) if columns else None)


def landings(frames, band, fps):
    """Frames where ground contact rises past the middle of its range, as times and positions."""
    floor = floor_row(frames) if frames else None
    if floor is None:
        return []
    depth = max(int(round(len(frames[0]) * band)), 1)
    curve = [contact(frame, floor, depth) for frame in frames]
    counts = [count for count, _ in curve]
    middle = (min(counts) + max(counts)) / 2
    width = len(frames[0][0])
    found = []
    for index in range(1, len(curve)):
        if counts[index - 1] < middle <= counts[index]:
            found.append({'frame': index, 'time': round(index / fps, 3),
                          'x': round(curve[index][1] / width, 3)})
    return found


def shape(source, runner):
    """The sample height that keeps the source's proportions, and the source's frame rate."""
    probed = runner(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                     'stream=width,height,r_frame_rate', '-of', 'json', str(source)],
                    capture_output=True, text=True, check=True)
    stream = json.loads(probed.stdout)['streams'][0]
    top, _, bottom = stream['r_frame_rate'].partition('/')
    height = max(int(round(SAMPLE_WIDTH * stream['height'] / stream['width'] / 2)) * 2, 2)
    return height, float(top) / float(bottom or 1)


def main(argv=None, runner=subprocess.run):
    """Run the chosen subcommand."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    key = commands.add_parser('key')
    key.add_argument('source')
    key.add_argument('--out', required=True)
    key.add_argument('--colour', default='0x00ff00')
    key.add_argument('--similarity', type=float, default=0.16)
    key.add_argument('--blend', type=float, default=0.08)
    key.add_argument('--start', type=float)
    key.add_argument('--end', type=float)
    strikes = commands.add_parser('strikes')
    strikes.add_argument('source')
    strikes.add_argument('--out', required=True)
    strikes.add_argument('--fps', type=float, help='override the frame rate read from the file')
    strikes.add_argument('--band', type=float, default=0.055)
    args = parser.parse_args(argv)
    if args.command == 'key':
        return runner(key_command(args.source, args.out, args.colour, args.similarity, args.blend,
                                  args.start, args.end), check=False).returncode
    height, fps = shape(args.source, runner)
    raw = runner(alpha_command(args.source, SAMPLE_WIDTH, height), capture_output=True, check=True).stdout
    found = landings(split_frames(raw, SAMPLE_WIDTH, height), args.band, args.fps or fps)
    pathlib.Path(args.out).write_text(json.dumps(found, indent=1) + '\n')
    print(f'{len(found)} landing(s): ' + ', '.join(f"{hit['time']}s@{hit['x']}" for hit in found))
    return 0


if __name__ == '__main__':
    sys.exit(main())
