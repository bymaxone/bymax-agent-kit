#!/usr/bin/env python3
"""Course production layer. Validate or render one trusted lesson to a new local delivery."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def _kit(name, *args):
    subprocess.run([sys.executable, HERE / ('video-' + name + '.py'), *map(str, args)], check=True)


def _probe(path, entry, stream):
    output = subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', stream,
                                      '-show_entries', 'stream=' + entry,
                                      '-of', 'json', path])
    return json.loads(output)['streams'][0][entry]


def _plan(path):
    plan = json.loads(path.read_text(encoding='utf-8'))
    for name in ('frames', 'width', 'height', 'fps'):
        if type(plan[name]) is not int or plan[name] <= 0:
            raise ValueError('Expected a positive integer for ' + name)
    if plan['width'] * 9 != plan['height'] * 16 or plan['height'] % 2:
        raise ValueError('Expected even 16:9 dimensions')
    for key in ('audio', 'scene', 'subtitles', 'chapters'):
        asset = Path(plan[key])
        if not asset.is_file() or not asset.stat().st_size:
            raise ValueError('Missing lesson input ' + str(asset))
    seconds = plan['frames'] / plan['fps']
    length = float(_probe(plan['audio'], 'duration', 'a:0'))
    if not math.isfinite(length) or abs(length - seconds) > .08:
        raise ValueError('Mix and frame duration differ by more than 80 ms')
    return plan, seconds


def _captions(plan, seconds):
    spec = importlib.util.spec_from_file_location('video_lesson', HERE / 'video-lesson.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    cues = helper.parse_srt(Path(plan['subtitles']).read_text(encoding='utf-8'))
    last = 0
    for cue in cues:
        if not last <= cue['start'] < cue['end'] <= seconds:
            raise ValueError('Overlapping subtitles or cue outside timeline')
        last = cue['end']
    if not cues:
        raise ValueError('Empty subtitle track')
    if 'cues' in plan:
        rows = [[round(c['start'] * 1000), round(c['end'] * 1000), '|'.join(c['lines'])]
                for c in cues]
        if rows != [[round(a * 1000), round(b * 1000), line] for a, b, line in plan['cues']]:
            raise ValueError('Canvas captions differ from SRT')


def _prepare(plan, seconds, work):
    _captions(plan, seconds)
    _kit('lesson', 'srt-check', plan['subtitles'], '--chars', 42)
    entries = []
    for line in Path(plan['chapters']).read_text(encoding='utf-8').splitlines():
        stamp, title = line.split(maxsplit=1)
        total = 0
        for part in stamp.split(':'):
            total = total * 60 + int(part)
        entries.append({'start': total, 'title': title})
    (work / 'chapters.json').write_text(json.dumps(entries))
    _kit('lesson', 'chapters', work / 'chapters.json', '--duration', seconds,
         '--meta', work / 'chapters.ffmeta', '--text', work / 'chapters.txt')
    shutil.copyfile(plan['subtitles'], work / 'lesson.srt')


def _segment(path, plan, work, start, end, check):
    runner = ['node', HERE / 'course-frames.cjs', path, 'check' if check else 'render',
              str(start), str(end)]
    target = work / f'{start}.mp4'
    log = work / f'{start}.log'
    with log.open('w') as stream:
        with subprocess.Popen(runner, stdout=subprocess.PIPE, stderr=stream) as node:
            try:
                if not check:
                    _encode(node.stdout, plan['fps'], target)
            except subprocess.CalledProcessError as error:
                raise ValueError(log.read_text() or str(error)) from error
            finally:
                node.stdout.close()
            code = node.wait()
    if code:
        raise ValueError(log.read_text())
    stats = json.loads(log.read_text().splitlines()[-1])
    if not check and int(_probe(target, 'nb_frames', 'v:0')) != end-start:
        raise ValueError('Incomplete frame sequence')
    return dict(stats, first=start)


def _encode(pipe, fps, target):
    color = 'scale=in_range=full:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709'
    command = ['ffmpeg', '-v', 'error', '-f', 'image2pipe', '-framerate', str(fps),
               '-c:v', 'mjpeg', '-i', '-', '-vf', color + ',format=yuv420p',
               '-color_primaries', 'bt709', '-colorspace', 'bt709', '-color_trc', 'bt709',
               '-c:v', 'libx264', '-threads', '5', '-preset', 'veryfast', '-crf', '16', target]
    subprocess.run(command, stdin=pipe, check=True)


def _finish(plan, seconds, work, stats):
    listing = work / 'parts.txt'
    listing.write_text(''.join("file '%s.mp4'\n" % part['first'] for part in stats))
    target = work / 'lesson.mp4'
    subprocess.run(['ffmpeg', '-v', 'error', '-f', 'concat', '-i', listing, '-i', plan['audio'],
                    '-i', work / 'chapters.ffmeta', '-map', '0:v', '-map', '1:a:0',
                    '-map_chapters', '2', '-map_metadata', '2', '-c:v', 'copy', '-c:a', 'aac',
                    '-b:a', '224k', '-ar', '48000', '-movflags', '+faststart', target], check=True)
    if int(_probe(target, 'nb_frames', 'v:0')) != plan['frames']:
        raise ValueError('Incorrect final frame count')
    _kit('check', target, '--width', plan['width'], '--height', plan['height'], '--fps', plan['fps'],
         '--lufs', plan.get('lufs', -14), '--peak', plan.get('peak', -1),
         '--min-duration', seconds-.09, '--max-duration', seconds+.09)
    for part in stats:
        (work / f"{part['first']}.mp4").unlink()
    listing.unlink()


def _process(path, work, jobs, check):
    plan, seconds = _plan(path)
    _prepare(plan, seconds, work)
    count = plan['frames']
    step = math.ceil(count / jobs)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        tasks = [pool.submit(_segment, path, plan, work, i, min(i+step, count), check)
                 for i in range(0, count, step)]
        stats = [task.result() for task in tasks]
    if sum(item['measuredTextRuns'] for item in stats) < 1:
        raise ValueError('No measured text in lesson')
    print(json.dumps(stats), flush=True)
    if not check:
        _finish(plan, seconds, work, stats)
    inputs = [path] + [Path(plan[key]) for key in ('scene', 'audio', 'subtitles', 'chapters')]
    hashes = {}
    for p in inputs:
        digest = hashlib.sha256()
        with p.open('rb') as source:
            for block in iter(lambda: source.read(1048576), b''):
                digest.update(block)
        hashes[str(p.relative_to(path.parent) if p == path else p)] = digest.hexdigest()
    report = dict(layout=stats, seconds=seconds, sha256=hashes, mode='check' if check else 'render')
    (work / 'report.json').write_text(json.dumps(report, indent=2) + '\n')


def main():
    """Promote checked output only after all workers and media gates succeed."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['check', 'render'])
    parser.add_argument('plan', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--jobs', type=int, choices=range(1, 9), default=1)
    args = parser.parse_args()
    dest = args.out.absolute()
    if dest.exists() or dest.is_symlink():
        parser.error('Choose a new output directory')
    path = args.plan.resolve(strict=True)
    dest.parent.mkdir(exist_ok=True, parents=True)
    os.chdir(path.parent)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch:
        work = Path(scratch) / 'delivery'
        work.mkdir()
        _process(path, work, args.jobs, args.mode == 'check')
        work.rename(dest)


if __name__ == '__main__':
    try:
        main()
    except (AttributeError, OSError, KeyError, IndexError, ValueError,
            subprocess.CalledProcessError) as error:
        sys.exit(str(error))
