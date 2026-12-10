#!/usr/bin/env python3
"""Cut a subject out of its background, find when its feet land, and read where a person is.

Layer: plugin helper script of /bymax-video:generate (mascot and subject cut-outs).
`key` writes a VP9 WebM with an alpha channel, which a browser plays over any scene.
`strikes` reads that file's alpha at low resolution and reports the frames where
ground contact begins, with the horizontal position of the contact, so a marker can
land when and where the foot does. The contact curve cannot tell two feet apart
when the outline joins them: the result is a candidate list to confirm on a frame
sheet, and a composition may replace it with frames read by eye.
`person` cuts a real person (or, with `--subject any`, an object) out of ordinary
footage, with no green screen, as the same kind of WebM. The work is done by
video-matte.swift with the Vision framework of macOS, so it runs on a Mac only, with
nothing to install and nothing uploaded. `edges` measures any cut-out for the two defects a matte
shows in motion, half-transparent haze away from the body and its change from one
frame to the next, and fails when either is above its limit. `audit` adds the third
defect, old background left inside the cut-out (between fingers, inside a bent arm,
along the outline), and writes magnified sheets of the head, the hands and the feet
over two backdrops, which have to be looked at: no number sees a missing finger. With a
track file it also writes every tracked hand through the clip, a few dozen moments to a
sheet, because a hand is wrong for a frame or two and right in the rest. `track` reads the body joints,
the face box and the index fingertips of that person, so a scene can draw on them or
move a graphic with them; `--scene WxH` prints the compact pixel form a scene pastes.

Usage: video-cutout.py key <green.mp4> --out <subject.webm> [--colour 0x00ff00]
                           [--similarity 0.16] [--blend 0.08] [--start S] [--end S]
       video-cutout.py strikes <subject.webm> --out <strikes.json> [--fps N] [--band 0.055]
       video-cutout.py person <footage.mp4> --out <person.webm> [--subject person|any] [--hands fingers|whole]
       video-cutout.py edges <subject.webm> [--json]
       video-cutout.py audit <footage.mp4> <subject.webm> --out <folder> [--track <track.json>] [--json]
       video-cutout.py track <footage.mp4> --out <track.json> [--fps 10] [--scene 1080x1920]
"""
import argparse
import json
import math
import pathlib
import re
import platform
import shutil
import subprocess
import sys
import tempfile

SAMPLE_WIDTH = 96
OPAQUE = 128
HERE = pathlib.Path(__file__).resolve().parent
EDGE_WIDTH = 180
CLEAR, SOLID = 12, 243
HAZE_LIMIT = 0.06
JUMP_LIMIT = 0.03
LEAK_LIMIT = 0.004
SAME = 390
APART = 1626
TRUST = 8
AUDIT_FRAMES = 8
BACKDROPS = ('0x1040c0', '0xf4f4f4')
PANE = 540
HAND_CELL = 220
HAND_GRID = (4, 6)
HAND_SHEETS = 4
REGIONS = {'head': (('head_joint',), 200, 200), 'hands': (('left_hand_joint', 'right_hand_joint'), 190, 160),
           'feet': (('left_foot_joint', 'right_foot_joint'), 260, 170)}
JOINTS = {'head': 'head_joint', 'neck': 'neck_1_joint', 'root': 'root',
          'ls': 'left_shoulder_1_joint', 'rs': 'right_shoulder_1_joint',
          'le': 'left_forearm_joint', 're': 'right_forearm_joint',
          'lh': 'left_hand_joint', 'rh': 'right_hand_joint',
          'lu': 'left_upLeg_joint', 'ru': 'right_upLeg_joint',
          'lk': 'left_leg_joint', 'rk': 'right_leg_joint',
          'lf': 'left_foot_joint', 'rf': 'right_foot_joint'}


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


def alpha_command(source, width, height, sampling='bicubic'):
    """The ffmpeg command that prints the alpha channel as raw grey frames; libvpx keeps the alpha."""
    return ['ffmpeg', '-v', 'error', '-c:v', 'libvpx-vp9', '-i', str(source), '-vf',
            f'alphaextract,scale={width}:{height}:flags={sampling},format=gray', '-f', 'rawvideo', '-']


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


def leak_graph(step):
    """The filter graph that lays out, at half size, what the leak count reads from every `step`-th frame.

    Side by side: the footage, the body's colour carried outward from well inside the
    cut-out, the background's colour carried inward from well outside it, the cut-out's
    alpha, and how far each carried colour can be trusted at each pixel.
    """
    pick = f"select='not(mod(n,{step}))',scale=iw/2:ih/2"
    return (f'[0:v]{pick},format=gbrp,split=3[i0][i1][i2];'
            f'[1:v]{pick},format=yuva420p,alphaextract,format=gray,split=3[a0][a1][a2];'
            f"[a0]lutyuv=y='if(gte(val,{SOLID}),255,0)',erosion,erosion,erosion,erosion,format=gbrp,split[in0][in1];"
            f"[a1]lutyuv=y='if(lte(val,{CLEAR}),255,0)',erosion,erosion,format=gbrp,split[out0][out1];"
            f'[in0]gblur=sigma=4,split[bt0][bt1];[out0]gblur=sigma=15,split[kt0][kt1];'
            f'[i0][in1]blend=all_mode=multiply,gblur=sigma=4[bw];[bw][bt0]blend=all_mode=divide[body];'
            f'[i1][out1]blend=all_mode=multiply,gblur=sigma=15[kw];[kw][kt0]blend=all_mode=divide[back];'
            f'[a2]format=gbrp[alpha];'
            f'[i2][body][back][alpha][bt1][kt1]hstack=6,format=rgb24')


def leaks(frame, width, height):
    """In one laid-out frame: the solid pixels, and those among them that have the background's own colour.

    A pixel counts as a leak when it is solid in the cut-out, lies near the outline, has
    the colour the background has beside it, and the body beside it has another colour:
    sky between two fingers, the old wall inside a bent arm, a fringe along the hair.
    """
    row_bytes = width * 6 * 3
    solid = leaked = 0
    for y in range(height):
        row = frame[y * row_bytes:(y + 1) * row_bytes]
        alpha = row[width * 9:width * 12:3]
        if max(alpha) < SOLID:
            continue
        for x, value in enumerate(alpha):
            if value < SOLID:
                continue
            solid += 1
            if row[width * 15 + x * 3] < TRUST:
                continue
            at, body, back = x * 3, width * 3 + x * 3, width * 6 + x * 3
            to_back = sum((row[at + c] - row[back + c]) ** 2 for c in range(3))
            if to_back >= SAME:
                continue
            if row[width * 12 + x * 3] >= TRUST and sum((row[body + c] - row[back + c]) ** 2 for c in range(3)) < APART:
                continue
            leaked += 1
    return solid, leaked


def leak_report(counts):
    """The worst and the mean share of leaked pixels over the sampled frames, and whether it passes."""
    shares = [leaked / solid for solid, leaked in counts if solid]
    if not shares:
        return {'leak': None, 'leak_mean': None, 'leak_ok': False}
    worst = max(shares)
    return {'leak': round(worst, 4), 'leak_mean': round(sum(shares) / len(shares), 4), 'leak_ok': worst <= LEAK_LIMIT}


def boxes(track, times, width, height):
    """Where to look closely: per region and per time, a crop around each tracked joint.

    At a time the track lacks any joint of a region, with no track at all included, the
    region's third of the frame's central half is shown too, which is where a standing
    person's head, hands and feet usually are: the track cannot tell a part that is out
    of the shot from one the pose lost, so no part goes unseen.
    """
    scale = width / 1080
    third = height // 3
    tops = {'head': 0, 'hands': third, 'feet': height - third}
    frames = (track or {}).get('frames', [])
    found = {}
    for name, (joints, wide, high) in REGIONS.items():
        w, h = int(wide * scale) // 2 * 2, int(high * scale) // 2 * 2
        cells = []
        for time in times:
            frame = min(frames, key=lambda f: abs(f.get('t', 0) - time)) if frames else {}
            points = [frame.get('joints', {}).get(joint) for joint in joints]
            if not all(points):
                cells.append((time, (width // 2, third, width // 4, tops[name])))
            for point in filter(None, points):
                x = min(max(int(point[0] * width) - w // 2, 0), width - w)
                y = min(max(int(point[1] * height) - h // 2, 0), height - h)
                cells.append((time, (w, h, x, y)))
        found[name] = cells
    return found


def pane_width(width):
    """How wide each of a row's three pictures is: the fixed third's own width, and never under PANE."""
    return max(PANE, width // 4 * 2)


def sheet_command(footage, cutout, time, crop, out, pane=PANE):
    """One row of a sheet: the footage, then the cut-out over a saturated and over a light backdrop.

    Each of the three is scaled to `pane` wide, so rows of unlike crops stack into one sheet.
    """
    w, h, x, y = crop
    tall = max(int(round(h * pane / w / 2)) * 2, 2)
    cut = f'crop={w}:{h}:{x}:{y},scale={pane}:{tall}:flags=neighbor'
    size = f'{pane}x{tall}'
    graph = (f'[0:v]{cut}[src];[1:v]{cut},split[c0][c1];'
             f'color=c={BACKDROPS[0]}:s={size}:d=1[b0];color=c={BACKDROPS[1]}:s={size}:d=1[b1];'
             f'[b0][c0]overlay=shortest=1[on0];[b1][c1]overlay=shortest=1[on1];[src][on0][on1]hstack=3:shortest=1')
    return ['ffmpeg', '-v', 'error', '-y', '-ss', f'{time:.3f}', '-i', str(footage), '-ss', f'{time:.3f}',
            '-c:v', 'libvpx-vp9', '-i', str(cutout), '-filter_complex', graph, '-frames:v', '1', str(out)]


def stack_command(rows, out):
    """The rows of one region, one above the other."""
    inputs = [part for row in rows for part in ('-i', str(row))]
    if len(rows) == 1:
        return ['ffmpeg', '-v', 'error', '-y', *inputs, str(out)]
    return ['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', f'vstack={len(rows)}', '-q:v', '3', str(out)]


def hand_moments(track, width, height, last):
    """The moments to show every tracked hand at: their time and a square crop around each hand.

    A moment is a sample of the track that holds a hand and is no later than `last`, the
    time of the cut-out's last frame. More moments than the sheets can show are thinned
    evenly, so the sheets cover the whole clip and not its first seconds.
    """
    side = min(max(int(HAND_CELL * width / 1080) // 2 * 2, 2), width // 2 * 2, height // 2 * 2)
    held = []
    for frame in (track or {}).get('frames', []):
        points = [frame.get('joints', {}).get(joint) for joint in REGIONS['hands'][0]]
        crops = [(side, side, min(max(int(point[0] * width) - side // 2, 0), width - side),
                  min(max(int(point[1] * height) - side // 2, 0), height - side)) for point in points if point]
        if crops and frame.get('t', 0) <= last:
            held.append((frame.get('t', 0), crops))
    most = HAND_GRID[0] * HAND_GRID[1] * HAND_SHEETS // len(REGIONS['hands'][0])
    return held[::max(-(-len(held) // most), 1)]


def cell_command(footage, cutout, time, crop, out):
    """One hand at one moment: the footage beside the cut-out over the saturated backdrop, cropped alike."""
    w, h, x, y = crop
    cut = f'crop={w}:{h}:{x}:{y}'
    graph = (f'[0:v]{cut}[src];[1:v]{cut}[cut];color=c={BACKDROPS[0]}:s={w}x{h}:d=1[back];'
             f'[back][cut]overlay=shortest=1[over];[src][over]hstack=shortest=1')
    return ['ffmpeg', '-v', 'error', '-y', '-ss', f'{time:.3f}', '-i', str(footage), '-ss', f'{time:.3f}',
            '-c:v', 'libvpx-vp9', '-i', str(cutout), '-filter_complex', graph, '-frames:v', '1', '-q:v', '2', str(out)]


def tile_command(cells, out):
    """One sheet: its cells in reading order, HAND_GRID across and down."""
    across, down = HAND_GRID
    inputs = [part for cell in cells for part in ('-i', str(cell))]
    laid = ''.join(f'[{index}:v]' for index in range(len(cells)))
    graph = f'{laid}concat=n={len(cells)}:v=1:a=0,tile={across}x{down}'
    return ['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', graph, '-frames:v', '1', '-q:v', '3', str(out)]


def hand_sheets(footage, cutout, work, folder, track, width, height, last, runner):
    """Write every tracked hand at every kept moment; the sheets with the times each covers, and whether all were written.

    The sheets enter the audit folder together or not at all: one cell that could not
    be cut, or one sheet that could not be laid out, leaves none of them.
    """
    cells, times = [], []
    for time, crops in hand_moments(track, width, height, last):
        for crop in crops:
            cell = work / f'cell-{len(cells):05d}.jpg'
            if runner(cell_command(footage, cutout, time, crop, cell), check=False).returncode != 0 or not cell.is_file():
                return [], False
            cells.append(cell)
            times.append(time)
    per = HAND_GRID[0] * HAND_GRID[1]
    made = []
    for first in range(0, len(cells), per):
        sheet = work / f'audit-hands-all-{first // per + 1}.jpg'
        if runner(tile_command(cells[first:first + per], sheet), check=False).returncode != 0 or not sheet.is_file():
            return [], False
        made.append({'sheet': sheet, 'from': times[first], 'to': times[min(first + per, len(times)) - 1]})
    return [{**row, 'sheet': str(row['sheet'].replace(folder / row['sheet'].name))} for row in made], True


def audit(footage, cutout, folder, track, runner):
    """Measure a cut-out against its footage and write the sheets a person must look at.

    Nothing an earlier audit left in the folder is read as this one's: its report and
    its sheets are removed before anything is measured, every picture of this run is
    made in a new folder of its own, and a sheet enters the audit folder only when
    every crop it was asked for was cut and its stack exists. A part without its sheet
    is listed as unwritten, and so are the hand moments when the track holds a hand and
    their sheets could not all be written.
    """
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for earlier in (folder / 'audit.json', *(folder / f'audit-{name}.jpg' for name in REGIONS),
                    *folder.glob('audit-hands-all-*.jpg')):
        earlier.unlink(missing_ok=True)
    width, height, rate = picture(cutout, runner)
    top, _, bottom = str(rate).partition('/')
    fps = float(top) / float(bottom or 1)
    low = max(int(round(EDGE_WIDTH * height / width / 2)) * 2, 2)
    raw = runner(alpha_command(cutout, EDGE_WIDTH, low, 'neighbor'), capture_output=True, check=True).stdout
    shares = haze(split_frames(raw, EDGE_WIDTH, low))
    found = edge_report(shares)
    step = max(len(shares) // AUDIT_FRAMES, 1)
    laid = runner(['ffmpeg', '-v', 'error', '-i', str(footage), '-c:v', 'libvpx-vp9', '-i', str(cutout),
                   '-filter_complex', leak_graph(step), '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'],
                  capture_output=True, check=True).stdout
    half_w, half_h = width // 2, height // 2
    size = half_w * 6 * 3 * half_h
    found.update(leak_report([leaks(laid[at:at + size], half_w, half_h)
                              for at in range(0, len(laid) - size + 1, size)]))
    found['ok'] = found['ok'] and found['leak_ok']
    times = [index / fps for index in range(0, len(shares), step)][:AUDIT_FRAMES][::2]
    found['sheets'], found['unwritten'] = [], []
    with tempfile.TemporaryDirectory(dir=folder, prefix='.audit-') as made:
        work = pathlib.Path(made)
        for name, cells in boxes(track, times, width, height).items():
            sheet = work / f'audit-{name}.jpg'
            rows = [work / f'.{name}-{index}.png' for index in range(len(cells))]
            cut = [runner(sheet_command(footage, cutout, time, crop, row, pane_width(width)), check=False).returncode == 0
                   and row.is_file() for row, (time, crop) in zip(rows, cells)]
            if cells and all(cut) and runner(stack_command(rows, sheet), check=False).returncode == 0 and sheet.is_file():
                found['sheets'].append(str(sheet.replace(folder / sheet.name)))
            else:
                found['unwritten'].append(name)
        found['hand_sheets'], whole = hand_sheets(footage, cutout, work, folder, track, width, height,
                                                  (len(shares) - 1) / fps, runner)
        if not whole:
            found['unwritten'].append('hand moments')
    found['tracked'] = track is not None
    (folder / 'audit.json').write_text(json.dumps(found, indent=1) + '\n')
    return found


def audit_lines(found):
    """The audit as the lines a person reads, ending with what still has to be looked at."""
    lines = edge_lines(found)
    if found.get('haze') is not None:
        lines = lines[:-1]
    if found.get('leak') is not None:
        lines.append(f"old background inside the cut-out: worst frame {found['leak']:.2%} of the body, "
                     f"mean {found['leak_mean']:.2%} (limit {LEAK_LIMIT:.1%})")
    lines.append('the numbers pass' if found['ok'] else
                 'the numbers fail: cut it again another way before it goes into a film')
    lines += [f'look at {sheet}' for sheet in found.get('sheets', [])]
    lines += [f"look at {row['sheet']}: every tracked hand from {row['from']:.1f} s to {row['to']:.1f} s"
              for row in found.get('hand_sheets', [])]
    if found.get('tracked') is False:
        lines.append('no track was given: the hands are shown at a few moments only; pass --track to see every moment')
    lines += [f'the {name} sheet could not be written: the audit is incomplete' for name in found.get('unwritten', [])]
    return lines


def vision_missing(system=platform.system, which=shutil.which):
    """Why the macOS person tools cannot run here, or None when they can."""
    if system() != 'Darwin':
        return 'person and track use the Vision framework of macOS; on another system cut the person out with the render engine or a provider'
    if not which('swift'):
        return 'the Swift compiler is missing: install the Xcode command line tools (xcode-select --install)'
    return None


def person_command(source, out, subject, width, height, fps, hands='fingers'):
    """Two commands for one pipe: the cut-out frames as raw BGRA, and their encoding with the alpha kept.

    The frames come out as RGB, so the encoder is told bt709: a cut-out
    laid over the footage it was cut from must not differ from it in colour.
    """
    frames = ['swift', '-O', '-suppress-warnings', str(HERE / 'video-matte.swift'), str(source), subject, hands]
    encode = ['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{width}x{height}',
              '-r', str(fps), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuva420p',
              '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
              '-an', '-c:v', 'libvpx-vp9', '-pix_fmt', 'yuva420p', '-b:v', '0', '-crf', '24',
              '-auto-alt-ref', '0', str(out)]
    return frames, encode


def haze(frames):
    """Per frame, the half-transparent pixels that touch no solid pixel, as a share of the solid ones.

    The soft rim of a clean outline always touches the body, so it is not counted. What
    is counted is transparency away from the body: the smear a matte leaves around a
    moving foot, a shadow or a reflection it half kept. A frame with no solid pixel is None.
    """
    shares = []
    for frame in frames:
        height, width = len(frame), len(frame[0])
        solid = far = 0
        for y, row in enumerate(frame):
            if max(row) <= CLEAR:
                continue
            for x, value in enumerate(row):
                if value >= SOLID:
                    solid += 1
                elif value > CLEAR and not any(
                        frame[v][u] >= SOLID
                        for v in range(max(y - 1, 0), min(y + 2, height))
                        for u in range(max(x - 1, 0), min(x + 2, width))):
                    far += 1
        shares.append(far / solid if solid else None)
    return shares


def edge_report(shares):
    """The worst haze, the worst change between two frames, the blank frames, and the verdict."""
    seen = [share for share in shares if share is not None]
    jumps = [abs(after - before) for before, after in zip(shares, shares[1:])
             if before is not None and after is not None]
    found = {'frames': len(shares), 'blank': len(shares) - len(seen),
             'haze': round(max(seen), 4) if seen else None,
             'haze_mean': round(sum(seen) / len(seen), 4) if seen else None,
             'jump': round(max(jumps), 4) if jumps else 0.0}
    found['ok'] = bool(seen) and found['blank'] == 0 and found['haze'] <= HAZE_LIMIT and found['jump'] <= JUMP_LIMIT
    return found


def edge_lines(found):
    """The report as the lines a person reads."""
    if found['haze'] is None:
        return ['no frame shows a subject: the cut-out is empty']
    lines = [f"{found['frames']} frame(s), {found['blank']} without a subject",
             f"haze away from the body: worst frame {found['haze']:.1%} of the body, mean {found['haze_mean']:.1%} (limit {HAZE_LIMIT:.0%})",
             f"change between two frames: {found['jump']:.1%} of the body (limit {JUMP_LIMIT:.0%})"]
    lines.append('the outline is steady' if found['ok'] else
                 'the cut-out flickers or carries haze: cut it again another way before it goes into a film')
    return lines


def picture(source, runner):
    """Width, height and frame rate of the first video stream, as ffprobe states them."""
    probe = runner(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                    'stream=width,height,r_frame_rate', '-of', 'csv=p=0', str(source)],
                   capture_output=True, text=True, check=True).stdout.strip().split(',')
    return int(probe[0]), int(probe[1]), probe[2]


def cut_person(source, out, subject, hands='fingers', runner=subprocess.run, popen=subprocess.Popen):
    """Run the cut-out program into ffmpeg; the exit status is the worse of the two."""
    width, height, fps = picture(source, runner)
    masks, merge = person_command(source, out, subject, width, height, fps, hands)
    making = popen(masks, stdout=subprocess.PIPE)
    merged = runner(merge, stdin=making.stdout, check=False)
    making.stdout.close()
    return making.wait() or merged.returncode


def for_scene(found, width, height):
    """The compact form a scene embeds: pixel positions per sampled frame, gaps filled with the last value.

    A joint the model lost for a frame keeps its previous place, so a drawn line does not
    jump to a corner; a joint never seen stays at the centre of the frame.
    """
    frames = found.get('frames', [])
    joints = {}
    for short, name in JOINTS.items():
        last, row = [width // 2, height // 2], []
        for frame in frames:
            point = frame.get('joints', {}).get(name)
            if point:
                last = [round(point[0] * width), round(point[1] * height)]
            row.append(last)
        joints[short] = row
    last, faces = [width // 2, height // 3, 0, 0], []
    for frame in frames:
        box = frame.get('face')
        if box:
            last = [round(box[0] * width), round(box[1] * height), round(box[2] * width), round(box[3] * height)]
        faces.append(last)
    return {'fps': found.get('fps'), 'j': joints, 'face': faces}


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
    person = commands.add_parser('person')
    person.add_argument('source')
    person.add_argument('--out', required=True)
    person.add_argument('--subject', choices=('person', 'any'), default='person',
                        help='person keeps the people in the shot; any keeps whatever stands out, for an object')
    person.add_argument('--hands', choices=('fingers', 'whole'), default='fingers',
                        help='fingers lets colour decide every pixel around a hand, which opens the gaps between '
                             'fingers; whole keeps the hand as the models drew it, for a hand that holds '
                             'something of the colour of the background')
    edges = commands.add_parser('edges')
    edges.add_argument('source')
    edges.add_argument('--json', action='store_true')
    check = commands.add_parser('audit')
    check.add_argument('footage')
    check.add_argument('cutout')
    check.add_argument('--out', required=True, help='folder for the sheets and audit.json')
    check.add_argument('--track', help='the track file of the footage: the sheets follow the head, hands and feet')
    check.add_argument('--json', action='store_true')
    track = commands.add_parser('track')
    track.add_argument('source')
    track.add_argument('--out', required=True)
    track.add_argument('--fps', type=float, default=10)
    track.add_argument('--scene', help='WIDTHxHEIGHT: also print the compact pixel form a scene embeds')
    args = parser.parse_args(argv)
    if args.command == 'track':
        if not (math.isfinite(args.fps) and args.fps > 0):
            print('--fps is a number above zero', file=sys.stderr)
            return 2
        if args.scene and not re.fullmatch(r'[1-9]\d*x[1-9]\d*', args.scene.lower()):
            print('--scene is WIDTHxHEIGHT in pixels, such as 1080x1920', file=sys.stderr)
            return 2
    if args.command in ('person', 'track'):
        missing = vision_missing()
        if missing:
            print(missing, file=sys.stderr)
            return 2
    if args.command == 'person':
        return cut_person(args.source, args.out, args.subject, args.hands, runner)
    if args.command == 'audit':
        track = json.loads(pathlib.Path(args.track).read_text()) if args.track else None
        found = audit(args.footage, args.cutout, args.out, track, runner)
        print(json.dumps(found) if args.json else '\n'.join(audit_lines(found)))
        return 0 if found['ok'] and not found['unwritten'] else 1
    if args.command == 'edges':
        probe = picture(args.source, runner)
        height = max(int(round(EDGE_WIDTH * probe[1] / probe[0] / 2)) * 2, 2)
        raw = runner(alpha_command(args.source, EDGE_WIDTH, height, 'neighbor'), capture_output=True, check=True).stdout
        found = edge_report(haze(split_frames(raw, EDGE_WIDTH, height)))
        print(json.dumps(found) if args.json else '\n'.join(edge_lines(found)))
        return 0 if found['ok'] else 1
    if args.command == 'track':
        read = runner(['swift', '-suppress-warnings', str(HERE / 'video-track.swift'), str(args.source), str(args.fps)],
                      capture_output=True, text=True, check=False)
        if read.returncode != 0 or not read.stdout:
            print('the footage could not be tracked', file=sys.stderr)
            return read.returncode or 1
        found = json.loads(read.stdout)
        pathlib.Path(args.out).write_text(json.dumps(found) + '\n')
        seen = sum(1 for frame in found['frames'] if frame.get('joints'))
        print(f"{len(found['frames'])} frame(s) sampled, a body in {seen}")
        if args.scene:
            width, height = (int(side) for side in args.scene.lower().split('x'))
            print(json.dumps(for_scene(found, width, height), separators=(',', ':')))
        return 0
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
