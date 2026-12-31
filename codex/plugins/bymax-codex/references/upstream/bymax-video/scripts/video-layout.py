#!/usr/bin/env python3
"""Place a cut-out by what it shows, and check that nothing on screen covers or crowds anything else.

Layer: plugin helper script of /bymax-video:compose (laying out the scenes).
A cut-out's file is larger than the subject in it: a mascot of 535 by 616 px inside a
720 by 1280 clip. Placing the file's box by eye puts a panel over the ears or a caption
over the feet. `box` measures the part of a clip or an image that is not transparent,
over every frame. `fit` turns that measure and a lane of the frame into the element's
left, top, width and height. `check` reads the film's layout file and refuses a scene in
which two things of different kinds overlap, a subject or the standing marks are crowded, or a standing
mark sits above the band the platform leaves clear.

The layout file: `{"band": [top, bottom], "scenes": [{"name", "boxes": [{"name", "kind",
"box": [left, top, width, height], "rotate": degrees}]}]}`. A kind is `chrome` (what stays
through the film: the brand mark, the progress bar), `panel` (a card, a phone frame, a
title), `subject` (a mascot, a person, as the visible box `fit` printed) or `captions`.
`rotate` is the widest tilt the element reaches while it moves, measured from upright:
the check covers every angle on the way there. A subject may carry `stands_on`, the name of
the one panel that is its ground (the top edge of a phone, a dial): that contact is allowed
while the middle of the subject is over the panel and its feet meet the panel's top edge.

Usage: video-layout.py box <clip-or-image>
       video-layout.py fit --size WxH --box x1,y1,x2,y2 --lane top,bottom --centre-x X [--max-width W]
       video-layout.py check <layout.json> [--chrome-gap 40] [--subject-gap 12] [--json]
"""
import argparse
import json
import math
import pathlib
import re
import subprocess
import sys

KINDS = ('chrome', 'panel', 'subject', 'captions')
LIMIT = 100000
BBOX = re.compile(r'x1:(\d+) x2:(\d+) y1:(\d+) y2:(\d+)')
ALPHA_FLOOR = 40
# How far a foot may sit above or below the edge it stands on, in px: a drawn sole rests a little inside it.
FOOT_REACH = 24


def box_command(source):
    """The ffmpeg call that reports, frame by frame, the box of what is not transparent."""
    decoder = ['-c:v', 'libvpx-vp9'] if str(source).lower().endswith('.webm') else []
    return ['ffmpeg', '-hide_banner', '-v', 'info', *decoder, '-i', str(source),
            '-vf', f'alphaextract,bbox=min_val={ALPHA_FLOOR}', '-f', 'null', '-']


def size_command(source):
    """The ffprobe call that prints the picture's width and height."""
    return ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
            '-of', 'csv=p=0', str(source)]


def union(report):
    """The one box that holds every frame's box, or None when no frame showed anything."""
    found = [tuple(map(int, match)) for match in BBOX.findall(report)]
    if not found:
        return None
    return (min(row[0] for row in found), min(row[2] for row in found),
            max(row[1] for row in found), max(row[3] for row in found))


def measure(source, runner=subprocess.run):
    """The picture's size and the box of its visible part over all frames."""
    probe = runner(size_command(source), capture_output=True, text=True)
    size = [int(part) for part in probe.stdout.strip().split(',') if part.strip().isdigit()]
    if probe.returncode != 0 or len(size) != 2:
        raise ValueError(f'cannot read the size of {source}')
    seen = union(runner(box_command(source), capture_output=True, text=True).stderr)
    if seen is None:
        raise ValueError(f'{source} has no transparency, or nothing in it is visible')
    return {'size': size, 'box': list(seen)}


def fit(size, box, lane, centre_x, max_width=None):
    """Where the whole element goes so its visible part stands on the lane's floor, centred on centre_x."""
    width, height = size
    left, top, right, bottom = box
    seen_w, seen_h = right - left, bottom - top
    if seen_w <= 0 or seen_h <= 0 or lane[1] <= lane[0]:
        raise ValueError('the visible box and the lane must each have a size')
    if max_width is not None and max_width <= 0:
        raise ValueError('the width limit must be above zero')
    scale = (lane[1] - lane[0]) / seen_h
    if max_width:
        scale = min(scale, max_width / seen_w)
    place = [round(centre_x - (left + right) / 2 * scale), round(lane[1] - bottom * scale)]
    visible = [round(place[0] + left * scale), round(place[1] + top * scale), round(seen_w * scale), round(seen_h * scale)]
    return {'element': [place[0], place[1], round(width * scale), round(height * scale)], 'visible': visible,
            'scale': round(scale, 4)}


def bounds(item):
    """The upright box an element covers at every angle between upright and the tilt it reaches."""
    left, top, width, height = item['box']
    angle, reach = math.radians(abs(item.get('rotate', 0))), math.hypot(width, height)
    across, up = math.cos(angle), math.sin(angle)
    wide = reach if angle >= math.atan2(height, width) else width * across + height * up
    tall = reach if angle >= math.atan2(width, height) else width * up + height * across
    cx, cy = left + width / 2, top + height / 2
    return (cx - wide / 2, cy - tall / 2, cx + wide / 2, cy + tall / 2)


def clearance(one, other):
    """The empty distance between two boxes: negative when they overlap."""
    across = max(other[0] - one[2], one[0] - other[2])
    down = max(other[1] - one[3], one[1] - other[3])
    return max(across, down)


def wanted_gap(kinds, chrome_gap, subject_gap):
    """The room a pair needs: the standing marks ask for most, a subject for some, two panels for none."""
    if kinds[0] == kinds[1] and kinds[0] in ('chrome', 'panel'):
        return 0
    if 'chrome' in kinds:
        return chrome_gap
    return subject_gap if 'subject' in kinds else 0


def on_its_ground(one, other):
    """Whether one of the two is a subject standing on the top edge of the other, the ground it names."""
    for subject, ground in ((one, other), (other, one)):
        if subject['kind'] == 'subject' and ground['kind'] == 'panel' and subject.get('stands_on') == ground['name']:
            left, top, right, _ = bounds(ground)
            feet = bounds(subject)
            return left <= (feet[0] + feet[2]) / 2 <= right and abs(feet[3] - top) <= FOOT_REACH
    return False


def pair_failure(scene, one, other, chrome_gap, subject_gap):
    """What is wrong between two elements of a scene, or None."""
    if on_its_ground(one, other):
        return None
    gap = wanted_gap((one['kind'], other['kind']), chrome_gap, subject_gap)
    room = clearance(bounds(one), bounds(other))
    if room < 0:
        return f'{scene}: {one["name"]} and {other["name"]} overlap by {-room:.0f} px'
    if room < gap:
        return f'{scene}: {one["name"]} sits {room:.0f} px from {other["name"]}; leave {gap} px'
    return None


def number(value):
    """Whether a value is a number a frame can hold: within LIMIT either way, which NaN and infinity are not."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and -LIMIT <= value <= LIMIT


def shape_failures(scene, boxes):
    """Elements the check cannot read: no name, an unknown kind, a box that is not four numbers with a size, a tilt that is not a number."""
    failures = []
    for item in boxes:
        box = item.get('box')
        good = isinstance(box, list) and len(box) == 4 and all(number(value) for value in box) \
            and box[2] > 0 and box[3] > 0 and number(item.get('rotate', 0))
        if not isinstance(item.get('name'), str) or item.get('kind') not in KINDS or not good:
            failures.append(f'{scene}: every element needs a name, a kind of {", ".join(KINDS)} and a box of four numbers '
                            'with a width and a height; rotate, when given, is a number of degrees')
    return failures


def scene_failures(scene, band, chrome_gap, subject_gap):
    """Everything wrong in one scene."""
    name, boxes = scene.get('name', 'scene'), scene.get('boxes')
    if not isinstance(boxes, list) or not boxes or not all(isinstance(item, dict) for item in boxes):
        return [f'{name}: a scene needs a list of boxes, each an object']
    failures = shape_failures(name, boxes)
    if failures:
        return failures
    for item in boxes:
        if item['kind'] == 'chrome' and bounds(item)[1] < band[0]:
            failures.append(f'{name}: {item["name"]} starts at {bounds(item)[1]:.0f} px, above the clear band at {band[0]} px')
    for index, one in enumerate(boxes):
        for other in boxes[index + 1:]:
            failure = pair_failure(name, one, other, chrome_gap, subject_gap)
            if failure:
                failures.append(failure)
    return failures


def check(layout, chrome_gap=40, subject_gap=12):
    """The report for a whole layout file."""
    scenes, band = layout.get('scenes'), layout.get('band')
    if not all(number(gap) and gap >= 0 for gap in (chrome_gap, subject_gap)):
        return {'ok': False, 'scenes': 0, 'failures': ['a gap is a number of px, zero or more']}
    if not isinstance(scenes, list) or not scenes or not all(isinstance(scene, dict) for scene in scenes):
        return {'ok': False, 'scenes': 0, 'failures': ['the layout has no scenes']}
    if not (isinstance(band, list) and len(band) == 2 and all(number(edge) for edge in band) and band[0] < band[1]):
        return {'ok': False, 'scenes': 0, 'failures': ['band must be the top and the bottom of the clear band, in px']}
    failures = [failure for scene in scenes for failure in scene_failures(scene, band, chrome_gap, subject_gap)]
    return {'ok': not failures, 'scenes': len(scenes), 'failures': failures}


def measure_of(text):
    """One number from the command line, within what a frame can hold."""
    try:
        value = float(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(f'"{text}" is not a number') from error
    if not number(value):
        raise argparse.ArgumentTypeError(f'"{text}" is not a number a layout can be measured with')
    return value


def room(text):
    """A gap from the command line: a number of px, never below zero."""
    value = measure_of(text)
    if value < 0:
        raise argparse.ArgumentTypeError(f'a gap cannot be below zero, got "{text}"')
    return value


def numbers(text, count):
    """A comma or x separated list of exactly `count` numbers."""
    parts = re.split(r'[,x]', text)
    if len(parts) != count:
        raise argparse.ArgumentTypeError(f'expected {count} numbers, got "{text}"')
    return [measure_of(part) for part in parts]


def parser():
    """The command line."""
    top = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = top.add_subparsers(dest='command', required=True)
    commands.add_parser('box').add_argument('source')
    place = commands.add_parser('fit')
    place.add_argument('--size', required=True, type=lambda text: numbers(text, 2))
    place.add_argument('--box', required=True, type=lambda text: numbers(text, 4))
    place.add_argument('--lane', required=True, type=lambda text: numbers(text, 2))
    place.add_argument('--centre-x', required=True, type=measure_of)
    place.add_argument('--max-width', type=measure_of)
    look = commands.add_parser('check')
    look.add_argument('layout')
    look.add_argument('--chrome-gap', type=room, default=40)
    look.add_argument('--subject-gap', type=room, default=12)
    look.add_argument('--json', action='store_true')
    return top


def run_check(opts):
    """Read the layout file and print its report; 1 when a scene fails, 2 when the file cannot be read."""
    try:
        layout = json.loads(pathlib.Path(opts.layout).read_text())
    except (OSError, ValueError) as error:
        print(f'cannot read {opts.layout}: {error}', file=sys.stderr)
        return 2
    if not isinstance(layout, dict):
        print(f'{opts.layout} is not a layout: an object with a list of scenes', file=sys.stderr)
        return 2
    found = check(layout, opts.chrome_gap, opts.subject_gap)
    if opts.json:
        print(json.dumps(found, indent=1))
    else:
        print('\n'.join([f'FAIL  {failure}' for failure in found['failures']]
                        + [f'{found["scenes"]} scene(s): ' + ('nothing overlaps or crowds' if found['ok'] else 'the layout does not hold yet')]))
    return 0 if found['ok'] else 1


def main(argv=None, runner=subprocess.run):
    """Run one command; exit 2 on input that cannot be measured or placed."""
    opts = parser().parse_args(argv)
    if opts.command == 'check':
        return run_check(opts)
    try:
        if opts.command == 'box':
            found = measure(opts.source, runner)
        else:
            found = fit(opts.size, opts.box, opts.lane, opts.centre_x, opts.max_width)
    except (ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(found))
    return 0


if __name__ == '__main__':
    sys.exit(main())
