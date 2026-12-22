#!/usr/bin/env python3
"""Visual review helper for video-check. Bind numbered, contiguous crops and
the reviewer's decisions to the actual cut and its list of shot occurrences.
"""
import hashlib
import json
from pathlib import Path
import subprocess


def digest(path):
    """Identify a local file without loading an entire film into memory."""
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def dimensions(video):
    """Count decoded frames, whatever the rate or the container says, and require one frame size."""
    probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                            '-show_entries', 'frame=width,height:stream=index:stream_side_data=rotation',
                            '-of', 'json', str(video)], capture_output=True, check=True)
    found = json.loads(probe.stdout)
    frames = found.get('frames')
    if not frames:
        raise ValueError('no video for visual review')
    sizes = {(frame['width'], frame['height']) for frame in frames}
    if len(sizes) > 1:
        raise ValueError('the frame size changes inside the file: re-encode it to one size before visual review')
    (w, h), count = sizes.pop(), len(frames)
    angle = next((s['rotation'] for s in found['streams'][0].get('side_data_list', []) if 'rotation' in s), 0)
    if angle % 90:
        raise ValueError('normalize rotation before visual review')
    return (h, w, count) if angle % 180 else (w, h, count)


def numbers(values, size, minimum=0):
    """Reject non-integral frame indices and pixel coordinates before building the graph."""
    if not isinstance(values, list) or len(values) != size or not all(
            type(v) is int and minimum <= v <= 2147483647 for v in values):
        raise ValueError(f'expected {size} integer values >= {minimum}')
    return values


def window(shot, size):
    """Expand the continuous subject rectangle and include adjacent frames at edits."""
    width, height, count = size
    first, last = numbers(shot.get('frames'), 2)
    x, y, w, h = numbers(shot.get('region', [0, 0, width, height]), 4)
    margin, context = numbers([shot.get('margin', 0), shot.get('context', 1)], 2)
    if not first <= last < count or not w or not h or x + w > width or y + h > height:
        raise ValueError(f'frames or region outside {width}x{height}, frames 0..{count - 1}')
    left, top = max(0, x - margin), max(0, y - margin)
    box = [left, top, min(width, x + w + margin) - left, min(height, y + h + margin) - top]
    return box, range(max(0, first - context), min(count, last + context + 1))


def sampling(shot):
    """Compare native pixels left at maximum zoom with the destination tile."""
    if 'crop' not in shot and 'display' not in shot:
        return {}
    w, h = numbers(shot.get('crop'), 2, 1)
    dw, dh = numbers(shot.get('display'), 2, 1)
    return {'scale': round(max(dw / w, dh / h), 4), 'enlarged': dw > w or dh > h}


def text(value):
    """Recognise an explicit note or label."""
    return isinstance(value, str) and bool(value.strip())


def story_windows(story, count):
    """Keep the opening, change, payoff and optional call in the exported evidence."""
    if not isinstance(story, dict) or not all(text(story.get(k)) for k in ('promise', 'anchor', 'change', 'payoff')):
        raise ValueError('story needs promise, anchor, change and payoff')
    change, payoff = numbers([story.get('change_frame'), story.get('payoff_frame')], 2)
    if max(change, payoff) >= count:
        raise ValueError('story frame outside the film')
    markers = dict(opening=0, change=change, payoff=payoff)
    steps = story.get('value_frames', [payoff])
    if not isinstance(steps, list) or not steps or numbers(steps, len(steps)) != sorted(set(steps)):
        raise ValueError('list distinct value_frames in order')
    if payoff not in steps or steps[-1] >= count:
        raise ValueError('include the payoff in value_frames within the export')
    for i, frame in enumerate(steps, 1):
        if frame not in markers.values():
            markers[f'value-{i}'] = frame
    if story.get('call_frame') is not None:
        call, = numbers([story['call_frame']], 1)
        if not max(change, steps[-1]) < call < count:
            raise ValueError('show the answer before the call')
        markers['call'] = call
    return [dict(source='story/' + label, frames=[frame, frame]) for label, frame in markers.items()]


def occurrences(plan, size, final):
    """Resolve each reuse independently, including overlapping split-screen shots."""
    if not isinstance(plan, dict) or not isinstance(plan.get('shots'), list):
        raise ValueError('provide a shots list')
    if set(plan) - {'shots', 'story'}:
        raise ValueError('only shots and story belong in the plan')
    shots = plan['shots'].copy()
    if final or 'story' in plan:
        shots += story_windows(plan.get('story'), size[2])
    if not shots:
        raise ValueError('no occurrences to inspect')
    for shot in shots:
        if not isinstance(shot, dict) or not text(shot.get('source')):
            raise ValueError('each occurrence needs a source')
        unknown = set(shot) - {'source', 'frames', 'region', 'margin', 'context', 'crop', 'display'}
        if unknown:
            raise ValueError(f'unknown shot keys: {sorted(unknown)}')
        box, frames = window(shot, size)
        yield shot, box, frames, sampling(shot)


def extract(video, folder, box, frames):
    """Frame numbers follow decoder order. Seeking by time can skip short defects.

    A join made by stream copy can change the colour tags or the pixel format midway. ffmpeg
    then rebuilds the filters and trim counts from zero again, unless told not to.
    """
    folder.mkdir()
    x, y, width, height = box
    graph = (f'trim=start_frame={frames.start}:end_frame={frames.stop},'
             f'format=rgb24,crop={width}:{height}:{x}:{y}:exact=1')
    subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-xerror', '-n', '-reinit_filter', '0', '-i', str(video),
                    '-map', '0:v:0', '-an', '-vf', graph, '-fps_mode', 'passthrough',
                    '-start_number', str(frames.start), '-compression_level', '2',
                    '%08d.png'], cwd=folder, check=True)


def evidence(video, root, plan, final, prepare):
    """Compute ordered per-frame identities and never treat partial extraction as complete."""
    identity = digest(video)
    size = dimensions(video)
    ranges = list(occurrences(plan, size, final))
    if prepare:
        root.mkdir(parents=True, exist_ok=False)
    rows = []
    for number, (shot, box, frames, scale) in enumerate(ranges, 1):
        directory = root / f'{number:03d}'
        if prepare:
            extract(video, directory, box, frames)
        images = {}
        for index in frames:
            name = f'{index:08d}.png'
            if not (directory / name).stat().st_size:
                raise ValueError(f'empty frame {directory / name}')
            images[name] = digest(directory / name)
        rows.append(dict(folder=directory.name, source=shot['source'], region=box,
                         frames=[frames.start, frames.stop - 1], images=images, **scale))
    if digest(video) != identity:
        raise ValueError('video changed during review')
    return dict(video_sha256=identity, size=list(size), plan=plan, occurrences=rows)


def review_row(row, decision):
    """Only a recorded observation can clear a crop. Enlargements need a quality assessment."""
    if not isinstance(decision, dict):
        raise ValueError('missing review decision')
    if set(decision) - {'decision', 'folder', 'notes', 'quality', 'user_approval'}:
        raise ValueError('unknown review fields')
    state = decision.get('decision')
    if state not in ('pass', 'fail', 'pending', 'accepted'):
        raise ValueError('invalid decision')
    if not text(decision.get('notes')) or (row.get('enlarged') and not text(decision.get('quality'))):
        state = 'pending' if state != 'fail' else state
    if state == 'accepted' and not text(decision.get('user_approval')):
        state = 'pending'
    return {k: v for k, v in row.items() if k != 'images'} | {**decision, 'decision': state}


def audit(want):
    """Prepare a fresh review or check existing evidence for this exact file and plan."""
    video, root = Path(want.video).resolve(), Path(want.evidence)
    plan = json.loads(Path(want.visual_plan).read_text())
    path = root / 'review.json'
    data = evidence(video, root, plan, not want.visual_only, want.prepare_visual)
    if want.prepare_visual:
        decisions = [dict(folder=row['folder'], decision='pending', notes='', quality='')
                     for row in data['occurrences']]
        path.write_text(json.dumps(dict(evidence=data, reviews=decisions), indent=2, ensure_ascii=False))
    saved = json.loads(path.read_text())
    if not isinstance(saved, dict) or saved.get('evidence') != data:
        raise ValueError('stale review: video, plan or crops changed')
    reviews = saved.get('reviews')
    if not isinstance(reviews, list) or len(reviews) != len(data['occurrences']):
        raise ValueError('incomplete review')
    rows = []
    for row, record in zip(data['occurrences'], reviews):
        if not isinstance(record, dict) or record.get('folder') != row['folder']:
            raise ValueError('review belongs to a different occurrence')
        rows.append(review_row(row, record))
    states = {row['decision'] for row in rows}
    status = 'fail' if 'fail' in states else 'pending' if 'pending' in states else 'reviewed'
    return dict(status=status, path=str(path), video_sha256=data['video_sha256'], occurrences=rows)
