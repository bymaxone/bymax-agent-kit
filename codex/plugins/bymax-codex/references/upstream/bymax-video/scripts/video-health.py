#!/usr/bin/env python3
"""Read-only setup and support layer for the Bymax video plugin. No remote calls or rendering."""
import argparse
import importlib.util
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('tools', HERE / 'video-tools.py')
TOOLS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TOOLS)
PIN = '0.10.7'
PROFILES = ('recording', 'animation', 'audio', 'inspect')


def _check(code, ok, remedy):
    return dict(check=code, ok=bool(ok), action='' if ok else remedy)


def _run(args):
    try:
        proc = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=20, check=False)
        return proc.stdout.decode('utf-8', 'replace') if proc.returncode == 0 else ''
    except (OSError, subprocess.TimeoutExpired):
        return ''


def _engine(project):
    package = project / 'node_modules/hyperframes/package.json'
    try:
        metadata = json.loads(package.read_text(encoding='utf-8'))
        version = metadata.get('version') if isinstance(metadata, dict) else None
        binary = project / 'node_modules/.bin/hyperframes'
        if os.name == 'nt':
            binary = binary.with_suffix('.cmd')
        ok = version == PIN and metadata.get('name') == 'hyperframes' and binary.is_file()
    except (OSError, ValueError):
        ok = False
    return _check('engine', ok, 'Check the selected engine folder and the pinned local HyperFrames ' + PIN)


def _speech():
    models = [pathlib.Path(p) for p in TOOLS.whisper_models()]
    try:
        ok = any(p.is_file() and p.stat().st_size > 0 and '.en.' not in p.name for p in models)
    except OSError:
        ok = False
    return [_check('whisper', shutil.which('whisper-cli'), 'Install whisper.cpp with whisper-cli on PATH'),
            _check('model', ok, 'Set BYMAX_WHISPER_MODEL to a multilingual ggml file for Portuguese')]


def _stream(path, profile):
    if not path.is_file() or not os.access(path, os.R_OK):
        return [_check('input', False, 'Select an existing readable media file')]
    raw = _run(['ffprobe', '-v', 'error', '-protocol_whitelist', 'file', '-format_whitelist',
                'mov,matroska,webm,wav,mp3,flac,ogg,aac,aiff,avi,mpegts,mpeg',
                '-show_entries', 'stream=codec_type,width,height', '-of', 'json', str(path.resolve())])
    try:
        streams = json.loads(raw)['streams']
        types = {stream['codec_type'] for stream in streams}
    except (KeyError, TypeError, ValueError):
        types = set()
    if not types.intersection({'audio', 'video'}):
        return [_check('probe', False, 'Check FFprobe, container support and the original file')]
    rows = [_check('probe', True, '')]
    if profile in ('audio', 'recording'):
        rows.append(_check('audio_stream', 'audio' in types, 'Select a source with an audio track'))
    if profile in ('animation', 'recording'):
        rows.append(_check('video_stream', 'video' in types, 'Select a source with a video track'))
    return rows


def _subtitle(path):
    try:
        spec = importlib.util.spec_from_file_location('lesson', HERE / 'video-lesson.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cues = module.parse_srt(path.read_text(encoding='utf-8-sig'))
        last = 0
        for cue in cues:
            if cue['start'] < last or cue['end'] <= cue['start']:
                return False
            if not cue['lines'] or len(cue['lines']) > 2 or max(map(len, cue['lines'])) > 42:
                return False
            last = cue['end']
        return bool(cues)
    except (AttributeError, OSError, ValueError, IndexError, SystemExit):
        return False


def inspect(args):
    """Return only fixed status codes and remedies, omitting project and media data."""
    project = args.project
    system = platform.system()
    rows = [_check('project', project.is_dir() and os.access(project, os.R_OK | os.W_OK),
                   'Choose a readable, writable local project folder')]
    rows.append(_check('ffprobe', _run(['ffprobe', '-version']).startswith('ffprobe version'),
                       'Check the FFprobe installation and restart the agent'))
    if args.profile != 'inspect':
        rows.append(_check('ffmpeg', TOOLS.ffmpeg_report()['ok'],
                           'Check FFmpeg, FFprobe, codecs and filters with video-tools.py'))
    if args.profile == 'recording':
        rows.extend(_speech())
    if args.profile in ('recording', 'animation'):
        rows.append(_check('node', TOOLS.node_report()['ok'], 'Use Node 22.19 or newer'))
        rows.append(_engine(args.engine or project))
    if args.media:
        rows.extend(_stream(args.media, args.profile))
    if args.srt:
        rows.append(_check('srt', _subtitle(args.srt), 'Review UTF-8 SRT, times, overlap and 2 x 42 limits'))
    if args.min_free_mib:
        try:
            enough = shutil.disk_usage(project).free >= args.min_free_mib * 1048576
        except OSError:
            enough = False
        rows.append(_check('space', enough, 'Check project access and the requested free space'))
    return dict(mode=args.mode, system=system, profile=args.profile, checks=rows,
                passed=all(row['ok'] for row in rows), scope='Local prerequisites only. No render or upload.')


def main():
    """Run selected checks. Exit one for a failed check and two for invalid arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('setup', 'doctor'))
    parser.add_argument('--project', type=pathlib.Path, default=pathlib.Path.cwd())
    parser.add_argument('--profile', choices=PROFILES, default='recording')
    parser.add_argument('--engine', type=pathlib.Path)
    parser.add_argument('--media', type=pathlib.Path)
    parser.add_argument('--srt', type=pathlib.Path)
    parser.add_argument('--min-free-mib', type=int, default=0)
    args = parser.parse_args()
    if args.min_free_mib < 0:
        parser.error('Free space must be non-negative')
    report = inspect(args)
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
