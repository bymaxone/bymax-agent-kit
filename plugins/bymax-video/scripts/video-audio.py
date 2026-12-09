#!/usr/bin/env python3
"""Mix narration, music and sound effects into one track, and put a track on a video.

Layer: plugin helper script of /bymax-video:voice (the audio mix).
`mix` reads a plan and builds one ffmpeg filter graph: every voice clip at its
start, an EQ and a compressor on the voice bus, music trimmed to the film, ducked
under the voice by a sidechain compressor and faded out, effects at their starts,
then loudness normalisation. `mux` copies a finished track onto a rendered video
without re-encoding either, because the render engine changes the loudness of
audio it carries.

Plan: {"duration": 35.4,
       "voices": [{"file": "v0.wav", "start": 0.35}],
       "music": {"file": "music.mp3", "volume": 0.42},        (optional)
       "effects": [{"file": "pop.wav", "start": 2.7, "volume": 0.8}]}   (optional)
File paths are relative to the plan's folder.

Usage: video-audio.py mix <plan.json> --out <mix.m4a> [--lufs -14] [--peak -1.5]
       video-audio.py mux <video> <audio> --out <final.mp4>
"""
import argparse
import json
import pathlib
import subprocess
import sys

VOICE_CHAIN = ('highpass=f=80,equalizer=f=3200:t=q:w=1.2:g=2.5,'
               'acompressor=threshold=-20dB:ratio=3:attack=8:release=140:makeup=3')
MUSIC_EQ = 'equalizer=f=2600:t=q:w=1:g=-5'
DUCK = 'sidechaincompress=threshold=0.03:ratio=6:attack=15:release=320'
FADE = 1.2


def inputs(plan):
    """The files the graph reads, in input order: voices, then music, then effects."""
    files = [v['file'] for v in plan['voices']]
    if plan.get('music'):
        files.append(plan['music']['file'])
    return files + [e['file'] for e in plan.get('effects', [])]


def voice_bus(plan):
    """Graph lines that place each voice clip and return the bus split for the mix and the ducker."""
    count = len(plan['voices'])
    lines = [f'[{i}:a]adelay={int(round(v["start"] * 1000))}:all=1[v{i}]' for i, v in enumerate(plan['voices'])]
    labels = ''.join(f'[v{i}]' for i in range(count))
    lines.append(f'{labels}amix=inputs={count}:normalize=0,{VOICE_CHAIN},asplit=2[voice][key]')
    return lines


def music_bus(plan, index):
    """Graph lines that trim, quieten, fade and duck the music; empty without music."""
    music = plan.get('music')
    if not music:
        return []
    duration = plan['duration']
    return [
        f'[{index}:a]atrim=0:{duration},{MUSIC_EQ},volume={music.get("volume", 0.4)},'
        f'afade=t=out:st={max(duration - FADE, 0):.3f}:d={FADE}[bed]',
        f'[bed][key]{DUCK}[music]',
    ]


def effect_bus(plan, first):
    """Graph lines that place each sound effect at its start."""
    return [f'[{first + i}:a]adelay={int(round(e["start"] * 1000))}:all=1,volume={e.get("volume", 1)}[e{i}]'
            for i, e in enumerate(plan.get('effects', []))]


def graph(plan, lufs=-14.0, peak=-1.5):
    """The complete filter graph for a plan; its output label is [out]."""
    voices = len(plan['voices'])
    has_music = bool(plan.get('music'))
    effects = plan.get('effects', [])
    lines = voice_bus(plan) + music_bus(plan, voices) + effect_bus(plan, voices + int(has_music))
    if not has_music:
        lines.append('[key]anullsink')
    buses = ['[voice]'] + (['[music]'] if has_music else []) + [f'[e{i}]' for i in range(len(effects))]
    lines.append(f'{"".join(buses)}amix=inputs={len(buses)}:normalize=0,'
                 f'loudnorm=I={lufs}:TP={peak}:LRA=9,apad,atrim=0:{plan["duration"]}[out]')
    return ';'.join(lines)


def mix_command(plan, base, out, lufs, peak):
    """The ffmpeg command for a plan whose files live under `base`."""
    command = ['ffmpeg', '-v', 'error', '-y']
    for name in inputs(plan):
        command += ['-i', str(pathlib.Path(base) / name)]
    return command + ['-filter_complex', graph(plan, lufs, peak), '-map', '[out]',
                      '-ar', '48000', '-c:a', 'aac', '-b:a', '256k', str(out)]


def mux_command(video, audio, out):
    """The ffmpeg command that keeps the video stream and replaces the audio stream."""
    return ['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-i', str(audio), '-map', '0:v', '-map', '1:a',
            '-c', 'copy', '-shortest', '-movflags', '+faststart', str(out)]


def main(argv=None, runner=subprocess.run):
    """Run the chosen subcommand; exit with ffmpeg's status."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    mix = commands.add_parser('mix')
    mix.add_argument('plan')
    mix.add_argument('--out', required=True)
    mix.add_argument('--lufs', type=float, default=-14.0)
    mix.add_argument('--peak', type=float, default=-1.5)
    mux = commands.add_parser('mux')
    mux.add_argument('video')
    mux.add_argument('audio')
    mux.add_argument('--out', required=True)
    args = parser.parse_args(argv)
    if args.command == 'mux':
        return runner(mux_command(args.video, args.audio, args.out), check=False).returncode
    plan_path = pathlib.Path(args.plan)
    plan = json.loads(plan_path.read_text())
    if not plan.get('voices'):
        print('the plan names no voice clip', file=sys.stderr)
        return 2
    return runner(mix_command(plan, plan_path.parent, args.out, args.lufs, args.peak), check=False).returncode


if __name__ == '__main__':
    sys.exit(main())
