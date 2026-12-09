#!/usr/bin/env python3
"""Report which local video tools this machine has, as JSON.

Layer: plugin helper script of /bymax-video:video (the tool access check).
It probes only what a shell can see: ffmpeg and its encoders and filters, ffprobe,
whisper-cli and a speech model, Node, a project-local HyperFrames and its browser.
Connectors (Runway, ElevenLabs, Buzzy) are not visible from a shell; the skill
checks those against the session's own tool list.

Usage: video-tools.py [--project <dir>] [--out <file>]
"""
import argparse
import glob
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

ENCODERS = ('libx264', 'libvpx-vp9', 'aac')
FILTERS = ('loudnorm', 'sidechaincompress', 'ebur128', 'geq', 'alphamerge', 'tile')
NODE_FLOOR = (22, 19)
MODEL_ENV = 'BYMAX_WHISPER_MODEL'
MODEL_GLOBS = (
    '~/.cache/whisper/ggml-*.bin',
    '~/.cache/whisper.cpp/ggml-*.bin',
    '/opt/homebrew/share/whisper-cpp/ggml-*.bin',
    '~/Library/Application Support/*/whisper-models/ggml-*.bin',
)


def run(command):
    """Run a command and return its combined output, or None when it cannot start."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout + done.stderr


def entry(ok, detail, needed_for, fix=''):
    """One row of the report: whether the tool is usable, what was seen, who needs it."""
    return {'ok': ok, 'detail': detail, 'needed_for': needed_for, 'fix': '' if ok else fix}


def missing_names(listing, names):
    """The names from `names` that do not appear as a whole word in an ffmpeg listing."""
    return [n for n in names if not re.search(r'(^|\s)' + re.escape(n) + r'(\s|$)', listing or '', re.M)]


def ffmpeg_report(runner=run, which=shutil.which):
    """ffmpeg with the encoders and filters the scripts call; ffprobe beside it."""
    needed = 'every render, the audio mix, cut-outs and the delivery check'
    fix = 'brew install ffmpeg (macOS) or apt-get install ffmpeg (Linux)'
    if not which('ffmpeg') or not which('ffprobe'):
        return entry(False, 'ffmpeg or ffprobe is not on PATH', needed, fix)
    version = (runner(['ffmpeg', '-version']) or '').splitlines()[:1]
    lacking = missing_names(runner(['ffmpeg', '-hide_banner', '-encoders']), ENCODERS)
    lacking += missing_names(runner(['ffmpeg', '-hide_banner', '-filters']), FILTERS)
    if lacking:
        return entry(False, 'this build lacks: ' + ', '.join(lacking), needed, 'install a full ffmpeg build')
    return entry(True, version[0] if version else 'ffmpeg', needed)


def whisper_models(environ=os.environ):
    """Speech model files found, the one named by BYMAX_WHISPER_MODEL first."""
    found = []
    named = environ.get(MODEL_ENV, '')
    if named and pathlib.Path(named).expanduser().is_file():
        found.append(str(pathlib.Path(named).expanduser()))
    for pattern in MODEL_GLOBS:
        found += sorted(glob.glob(os.path.expanduser(pattern)))
    return list(dict.fromkeys(found))


def whisper_report(which=shutil.which, models=whisper_models):
    """whisper-cli and at least one model, for word timings."""
    needed = 'word timings for captions and for cuts on recorded speech'
    if not which('whisper-cli'):
        return entry(False, 'whisper-cli is not on PATH', needed, 'brew install whisper-cpp')
    found = models()
    if not found:
        return entry(False, 'whisper-cli is installed, no ggml model was found', needed,
                     f'download a ggml model and export {MODEL_ENV}=<its path>')
    return {**entry(True, f'whisper-cli with {len(found)} model(s)', needed), 'models': found}


def node_report(runner=run, which=shutil.which):
    """Node at or above the floor HyperFrames needs."""
    needed = 'HyperFrames (the animation layer)'
    text = runner(['node', '--version']) if which('node') else None
    match = re.match(r'v(\d+)\.(\d+)', text or '')
    if not match:
        return entry(False, 'node is not on PATH', needed, 'install Node 22.19 or newer')
    version = (int(match.group(1)), int(match.group(2)))
    floor = '.'.join(map(str, NODE_FLOOR))
    return entry(version >= NODE_FLOOR, f'node {text.strip()}', needed, f'upgrade Node to {floor} or newer')


def hyperframes_report(project, runner=run):
    """A HyperFrames installed in the project, never a global or an npx copy."""
    needed = 'animated scenes, glass, captions, the layout check'
    binary = pathlib.Path(project) / 'node_modules/.bin/hyperframes'
    if not binary.is_file():
        return entry(False, f'no HyperFrames under {project}', needed,
                     'install a pinned release in the video project (references/hyperframes.md)')
    text = runner([str(binary), '--version']) or ''
    match = re.search(r'\d+\.\d+\.\d+', text)
    browser = pathlib.Path('~/.cache/hyperframes/chrome').expanduser().is_dir()
    detail = f'hyperframes {match.group(0) if match else "unknown version"}; render browser ' \
             + ('present' if browser else 'not downloaded yet')
    return {**entry(True, detail, needed), 'browser': browser}


def report(project):
    """The whole report, one entry per local tool."""
    return {
        'ffmpeg': ffmpeg_report(),
        'whisper': whisper_report(),
        'node': node_report(),
        'hyperframes': hyperframes_report(project),
    }


def main(argv=None):
    """Print the report, or write it to --out; exit 0 whatever is missing."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', default='.', help='the video project folder')
    parser.add_argument('--out', help='write the JSON here instead of printing it')
    args = parser.parse_args(argv)
    text = json.dumps(report(args.project), indent=2)
    if args.out:
        pathlib.Path(args.out).write_text(text + '\n')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
